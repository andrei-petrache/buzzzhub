import io
import json
import queue
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import mcp_gateway as gw
import mcp_manager as mgr

SECRET = "SECRET-PAYLOAD-123"


def request(mid, method, **params):
    return dict(jsonrpc="2.0", id=mid, method=method, params=params)


class FakeChild:
    """In-memory MCP server."""
    def __init__(self, replies):
        self.replies, self.received = replies, []
        self.lines = queue.Queue()
        self.stdout = iter(self.lines.get, None)
        self.stdin = SimpleNamespace(write=self.write, flush=lambda: None, close=lambda: self.lines.put(None))

    def write(self, raw):
        msg = json.loads(raw)
        self.received.append(msg)
        self.lines.put(json.dumps(dict(jsonrpc="2.0", id=msg["id"], **self.replies[msg["method"]])).encode())

    def wait(self, timeout=None):
        return 0


class McpTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.patch(mgr, "DB", Path(tmp.name) / "cache" / "mcp.sqlite")
        # Nothing may start a process or reach a local service.
        self.launch = self.patch(gw, "launch", mock.Mock(side_effect=AssertionError("launch")))
        self.local = self.patch(gw, "local_call", mock.Mock(side_effect=AssertionError("local_call")))

    def patch(self, target, name, value):
        patcher = mock.patch.object(target, name, value)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def serve(self, server, *steps):
        """Run one session. A callable step runs between two messages. Returns replies by id."""
        def lines():
            for step in steps:
                if callable(step):
                    step()
                else:
                    yield json.dumps(step).encode() + b"\n"
        out = io.BytesIO()
        fake = SimpleNamespace(stdin=SimpleNamespace(buffer=lines()), stdout=SimpleNamespace(buffer=out))
        with mock.patch.object(gw, "sys", fake):
            gw.serve("codex", server)
        return {r["id"]: r for r in map(json.loads, out.getvalue().splitlines())}

    def child(self, **replies):
        child = FakeChild({"initialize": {"result": {"capabilities": {"tools": {}, "prompts": {}}}},
                           **{k.replace("_", "/"): v for k, v in replies.items()}})
        self.launch.side_effect = None
        self.launch.return_value = child
        return child

    def switch(self, server, on):
        self.assertEqual(mgr.toggle(dict(client="codex", server=server, enabled=on)), {"ok": True})

    def rows(self, sql, *args):
        with closing(mgr.connect()) as db:
            return db.execute(sql, args).fetchall()

    def assertDisabled(self, reply):
        self.assertTrue(reply["result"]["isError"])
        self.assertEqual(reply["result"]["content"][0]["text"], "Tool disabled or unavailable.")

    # Filtering

    def test_permitted_keeps_only_registered_tools(self):
        tools = [{"name": "issue_read"}, {"name": "delete_repository"}, {"name": "health"}, {}]
        self.assertEqual(gw.permitted("github", tools), [{"name": "issue_read"}])

    def test_remote_list_and_capabilities_are_filtered(self):
        self.child(tools_list={"result": {"tools": [{"name": "search_code"}, {"name": "delete_repository"}]}})
        out = self.serve("github", request(1, "initialize"), request(2, "tools/list"))
        self.assertEqual(out[1]["result"]["capabilities"], {"tools": {}})
        self.assertEqual(out[2]["result"]["tools"], [{"name": "search_code"}])
        self.assertEqual(self.rows("SELECT ok,tools FROM checks"), [(1, '["search_code"]')])

    def test_local_list_matches_registry(self):
        out = self.serve("n8n-local", request(1, "initialize"), request(2, "tools/list"))
        self.assertEqual({t["name"] for t in out[2]["result"]["tools"]}, mgr.TOOLS["n8n-local"])

    def test_unregistered_tool_and_method_not_forwarded(self):
        child = self.child()
        out = self.serve("github", request(1, "initialize"),
                         request(2, "tools/call", name="delete_repository"), request(3, "resources/read"))
        self.assertDisabled(out[2])
        self.assertEqual(out[3]["error"]["code"], -32601)
        self.assertEqual([m["method"] for m in child.received], ["initialize"])
        self.assertEqual(self.rows("SELECT * FROM events"), [])

    # Disabled servers

    def test_toggle_validation_and_isolation(self):
        self.assertTrue(mgr.enabled("codex", "github"))
        for bad in ({}, dict(client="x", server="github", enabled=False),
                    dict(client="codex", server="x", enabled=False),
                    dict(client="codex", server="github", enabled=0)):
            self.assertEqual(mgr.toggle(bad), {"ok": False}, bad)
        self.switch("github", False)
        self.assertFalse(mgr.enabled("codex", "github"))
        self.assertTrue(mgr.enabled("claude", "github"))
        self.assertTrue(mgr.enabled("codex", "n8n-local"))
        self.assertFalse(mgr.enabled("x", "github"))
        self.switch("github", True)
        self.assertTrue(mgr.enabled("codex", "github"))

    def test_disabled_server_never_starts(self):
        for server, tool in (("github", "issue_read"), ("n8n-local", "health")):
            with self.subTest(server):
                self.switch(server, False)
                out = self.serve(server, request(1, "initialize"), request(2, "tools/list"),
                                 request(3, "tools/call", name=tool))
                self.assertIn("result", out[1])
                self.assertEqual(out[2]["result"], {"tools": []})
                self.assertDisabled(out[3])
        self.launch.assert_not_called()
        self.local.assert_not_called()
        self.assertEqual(self.rows("SELECT * FROM events"), [])

    def test_disabling_mid_session_blocks_next_call(self):
        child = self.child(tools_call={"result": {"content": []}})
        out = self.serve("github", request(1, "initialize"), request(2, "tools/call", name="issue_read"),
                         lambda: self.switch("github", False),
                         request(3, "tools/call", name="issue_read"), request(4, "tools/list"))
        self.assertNotIn("isError", out[2]["result"])
        self.assertDisabled(out[3])
        self.assertEqual(out[4]["result"], {"tools": []})
        self.assertEqual([m["id"] for m in child.received], [1, 2])

    # Bounded logging

    def test_remote_call_logs_metadata_only(self):
        self.child(tools_call={"result": {"content": [{"type": "text", "text": SECRET}]}})
        out = self.serve("github", request(1, "initialize"),
                         request(2, "tools/call", name="issue_read", arguments={"q": SECRET}))
        self.assertEqual(out[2]["result"]["content"][0]["text"], SECRET)
        self.assertEqual(self.rows("SELECT client,server,tool,ok,chars FROM events"),
                         [("codex", "github", "issue_read", 1, len(SECRET))])
        self.assertNotIn(SECRET.encode(), mgr.DB.read_bytes())

    def test_remote_errors_logged_as_failures(self):
        for reply in ({"error": {"code": -1, "message": SECRET}}, {"result": {"isError": True, "content": []}}):
            self.child(tools_call=reply)
            self.serve("github", request(1, "initialize"), request(2, "tools/call", name="issue_read"))
        self.assertEqual(self.rows("SELECT ok FROM events"), [(0,), (0,)])
        self.assertNotIn(SECRET.encode(), mgr.DB.read_bytes())

    def test_local_failure_hides_exception(self):
        self.local.side_effect = RuntimeError(SECRET)
        out = self.serve("n8n-local", request(1, "tools/call", name="health"))
        self.assertTrue(out[1]["result"]["isError"])
        self.assertNotIn(SECRET, json.dumps(out))
        self.assertEqual(self.rows("SELECT tool,ok FROM events"), [("health", 0)])

    def test_log_ignores_unknown_names(self):
        mgr.log("x", "github", "issue_read", True)
        mgr.log("codex", "x", "issue_read", True)
        mgr.log("codex", "github", SECRET, True)
        mgr.log("codex", "github", "check", True, tools=["issue_read", SECRET])
        self.assertEqual(self.rows("SELECT * FROM events"), [])
        self.assertEqual(self.rows("SELECT tools FROM checks"), [('["issue_read"]',)])

    def test_log_keeps_5000_newest_events(self):
        now = int(time.time())
        with closing(mgr.connect()) as db, db:
            db.executemany("INSERT INTO events VALUES(?,'codex','github','issue_read',1,?,0)",
                           ((now, i) for i in range(5000)))
        for ms in (5000, 5001, 5002):
            mgr.log("codex", "github", "issue_read", True, ms)
        self.assertEqual(self.rows("SELECT count(*),min(ms),max(ms) FROM events"), [(5000, 3, 5002)])

    def test_log_drops_events_older_than_a_week(self):
        now = int(time.time())
        with closing(mgr.connect()) as db, db:
            db.executemany("INSERT INTO events VALUES(?,'codex','github','issue_read',1,?,0)",
                           [(now - 8 * 86400, 1), (now - 6 * 86400, 2)])
        mgr.log("codex", "github", "issue_read", True, 3)
        self.assertEqual(self.rows("SELECT ms FROM events ORDER BY ms"), [(2,), (3,)])

    def test_server_that_dies_ends_the_gateway(self):
        code = f"""
import subprocess, sys
from pathlib import Path
sys.path.insert(0, {str(Path(gw.__file__).parent)!r})
import mcp_gateway as gw, mcp_manager as mgr
mgr.DB = Path({str(mgr.DB)!r})
child = "import sys; sys.stdin.readline()"
gw.launch = lambda s: subprocess.Popen([sys.executable, "-c", child], stdin=-1, stdout=-1)
gw.serve("codex", "github")
"""
        with subprocess.Popen([sys.executable, "-c", code], stdin=-1, stdout=-1, stderr=-1) as p:
            try:
                p.stdin.write(json.dumps(request(1, "initialize")).encode() + b"\n")
                p.stdin.flush()
                self.assertEqual(p.wait(20), 1)     # stdin stays open, with a request not answered
            finally:
                p.kill()

    def test_no_client_capabilities_are_promised(self):
        child = self.child()
        self.serve("github", request(1, "initialize", protocolVersion="x", capabilities={"roots": {}}))
        self.assertEqual(child.received[0]["params"], {"protocolVersion": "x", "capabilities": {}})

    def test_storage_failure_does_not_raise(self):
        with mock.patch.object(mgr, "connect", side_effect=sqlite3.OperationalError("locked")):
            mgr.log("codex", "github", "issue_read", True)
            self.assertEqual(mgr.snapshot(), [])
            self.assertFalse(mgr.enabled("codex", "github"))


if __name__ == "__main__":
    unittest.main()
