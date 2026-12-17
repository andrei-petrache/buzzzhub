import json
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path

import repeats
import usage
import watch


class RepeatTests(unittest.TestCase):
    def setUp(self):
        self.now = time.time()
        self.s = {}

    def line(self, at, **d):
        d["timestamp"] = datetime.fromtimestamp(self.now + at, timezone.utc).isoformat().replace("+00:00", "Z")
        return json.dumps(d, separators=(",", ":")).encode()

    def step(self, at, text, calls=1, mid=None, tool="Bash", given="run 1", error=True):
        ids = [f"{mid or at}-{i}" for i in range(calls)]
        use = [dict(type="tool_use", id=i, name=tool, input={"command": given}) for i in ids]
        got = [dict(type="tool_result", tool_use_id=i, is_error=error, content=[dict(type="text", text=text)]) for i in ids]
        repeats.claude(self.line(at, type="assistant", message=dict(id=f"m{mid or at}", content=use)), self.s, self.now)
        repeats.claude(self.line(at, type="user", message=dict(content=got)), self.s, self.now)

    def worst(self, at=0):
        return repeats.worst([self.s], self.now + at)

    def test_same_error_in_three_steps(self):
        for at in (-300, -200):
            self.step(at, f"tail: cannot open 'C:/work/build.log' ({-at}) No such file or directory")
        self.assertIsNone(self.worst())
        self.step(-10, "tail: cannot open 'C:/work/build.log' (7) No such file or directory")
        w = self.worst()
        self.assertEqual((w["n"], w["tool"]), (3, "Bash"))
        self.assertNotIn("build.log", json.dumps(self.s))              # only fingerprints are kept
        self.assertIsNone(self.worst(repeats.WINDOW))

    def test_what_does_not_count(self):
        self.step(-9, "File has not been read yet. Read it first before writing to it.", calls=5, tool="Edit")
        self.assertIsNone(self.worst())                                # one step with five parallel calls
        for i in range(4):
            self.step(-50 + i, "The user doesn't want to proceed with this tool use. The tool use was rejected")
            self.step(-40 + i, "Exit code 1", given=f"grep word{'x' * i} file")      # four different searches
            self.step(-30 + i, "The tests passed and everything is fine, nothing to do", error=False)
            self.step(-2000 + i, "An old error, long before the window of fifteen minutes")
        self.assertIsNone(self.worst())
        for i in range(3):
            self.step(-20 + i, "Exit code 1", given="npm test")
        self.assertEqual(self.worst()["n"], 3)

    def test_codex(self):
        def item(at, status="failed", **d):
            repeats.codex(self.line(at, type="event_msg", payload=dict(type="item_completed", item=dict(d, status=status))),
                          self.s, self.now)
        for i in range(3):
            repeats.codex(self.line(-9, type="token_usage_record"), self.s, self.now)
            item(-9 + i, type="McpToolCall", tool="send", arguments="{}",
                 result={"content": [{"type": "text", "text": "Agent not found. Call list_agents and pick the right one."}]})
            item(-9 + i, "completed", type="CommandExecution", command=["a"], aggregated_output="failed")
        self.assertEqual((self.worst()["n"], self.worst()["tool"]), (3, "send"))
        self.assertEqual(len(self.s["errors"]), 3)

    def test_from_the_files(self):
        def use(i):
            return self.line(-9, type="assistant", message=dict(id=f"m{i}", content=[
                dict(type="tool_use", id=f"t{i}", name="Read", input={"file_path": "a"})]))

        def failed(i):
            return self.line(-9, type="user", message=dict(content=[
                dict(type="tool_result", tool_use_id=f"t{i}", is_error=True, content="File does not exist. Look in another folder.")]))
        with tempfile.TemporaryDirectory() as tmp:
            own, sub = usage._new_state(), usage._new_state()
            f = Path(tmp) / "agent.jsonl"
            for i in range(3):                                          # the file grows between two readings
                with open(f, "ab") as out:
                    out.write(use(i) + b"\n" + failed(i) + b"\n")
                usage._scan(f, f.stat(), sub)
                sub = json.loads(json.dumps(sub))                       # as saved in the cache
            self.assertEqual(usage.minute(own, [("agent", sub)], self.now)["loop"]["n"], 3)
            f = Path(tmp) / "rollout.jsonl"
            f.write_bytes(b"".join(self.line(-9, type="token_usage_record") + b"\n" + self.line(
                -9, type="event_msg", payload=dict(type="item_completed", item=dict(
                    type="CommandExecution", status="failed", command=["npm", "test"], aggregated_output=""))) + b"\n"
                for _ in range(3)))
            cx = usage._scan_codex(f, f.stat(), usage._new_state())
            self.assertEqual(usage.minute(cx, [], self.now)["loop"]["tool"], "terminal")

    def test_broken_lines(self):
        for raw in (b'{"timestamp":"x","tool_use"', self.line(-1, message=dict(content=[None, dict(type="tool_use")])),
                    self.line(-1, message=None, x="tool_use"), self.line(-1, payload=dict(item=None), type="item_completed failed")):
            repeats.claude(raw, self.s, self.now)
            repeats.codex(raw, self.s, self.now)
        self.assertIsNone(self.worst())

    def test_alert_levels(self):
        def found(n, key="k"):
            m = dict(burn=0, loop=dict(n=n, key=key, tool="Bash", at=self.now))
            return watch.find([{"agents": [dict(id="a", title="Constructor", usage=dict(minute=m))]}], [], 50_000, self.now)
        self.assertEqual([a["critical"] for a in found(3) + found(6)], [False, True])
        self.assertNotEqual(found(3)[0]["key"], found(3, "other")[0]["key"])
        self.assertGreater(found(3)[0]["until"], self.now + repeats.WINDOW)       # reported once, not every check
        self.assertIn("Aceeași eroare de 3 ori (Bash)", watch.text(found(3)[0], "ro")[1])


if __name__ == "__main__":
    unittest.main()
