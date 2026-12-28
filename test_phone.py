import http.client
import json
import re
import os
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from urllib.parse import quote
import attachments
import phone
import server

HOST = "pc.tail1234.ts.net"
VIA = {"Host": HOST, "X-Forwarded-For": "100.64.0.2", "X-Forwarded-Proto": "https"}
PAGE = dict(VIA, **{"Origin": "https://" + HOST, "Content-Type": "application/json"})


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = mock.patch.object(phone, "STATE", Path(tmp.name) / "phone.json")
        p.start()
        self.addCleanup(p.stop)
        phone._code.update(hash="", until=0, tries=0)


class Pairing(Base):
    def test_code_works_once(self):
        code = phone.new_code()
        key, err = phone.pair(code[:4] + " " + code[4:], "Tel")
        self.assertIsNone(err)
        self.assertEqual(phone.pair(code, "Tel"), (None, "expired"))
        self.assertNotIn(key, phone.STATE.read_text(encoding="utf-8"))
        self.assertNotIn("hash", phone.snapshot()["devices"][0])

    def test_code_expires_and_counts_tries(self):
        code = phone.new_code(now=1000)
        self.assertEqual(phone.pair(code, "x", now=1000 + phone.CODE_LIFE + 1)[1], "expired")
        code = phone.new_code()
        bad = "0" * 8 if code != "0" * 8 else "1" * 8
        for _ in range(phone.TRIES):
            self.assertEqual(phone.pair(bad, "x")[1], "wrong")
        self.assertEqual(phone.pair(code, "x")[1], "expired")
        self.assertEqual(phone.pair(None, "x")[1], "expired")

    def test_no_code_was_made(self):
        self.assertEqual(phone.pair("", "x"), (None, "expired"))

    def test_device_expires_and_can_be_removed(self):
        key, _ = phone.pair(phone.new_code(), "Tel")
        h = {"Cookie": f"{phone.COOKIE}={key}"}
        self.assertTrue(phone.device(h))
        self.assertIsNone(phone.device({"Cookie": f"{phone.COOKIE}=x"}))
        self.assertIsNone(phone.device({}))
        self.assertIsNone(phone.device(h, now=time.time() + phone.KEEP + 9))
        phone.manage({"op": "phone_remove", "id": phone.snapshot()["devices"][0]["id"]})
        self.assertIsNone(phone.device(h))

    def test_only_a_tailscale_name(self):
        for bad in ("", "example.org", "ts.net", "a.ts.net.evil.org", "a b.x.ts.net", "https://", 5):
            self.assertFalse(phone.manage({"op": "phone_set", "on": True, "host": bad})["ok"], bad)
        self.assertTrue(phone.manage({"op": "phone_set", "on": True, "host": "https://PC.tail1234.ts.net/"})["ok"])
        self.assertEqual(phone.snapshot()["host"], HOST)


class Requests(Base):
    def setUp(self):
        super().setUp()
        srv = ThreadingHTTPServer(("127.0.0.1", 0), server.H)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.port = srv.server_port
        p = mock.patch.object(server, "PORT", self.port)
        p.start()
        self.addCleanup(p.stop)

    def ask(self, method, path, headers, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(c.close)
        c.request(method, path, None if body is None else json.dumps(body), headers)
        r = c.getresponse()
        r.text = r.read().decode("utf-8", "replace")
        return r

    def paired(self):
        phone.manage({"op": "phone_set", "on": True, "host": HOST})
        r = self.ask("POST", "/api/pair", PAGE, {"code": phone.new_code(), "name": "Tel"})
        got = r.getheader("Set-Cookie")
        for flag in ("HttpOnly", "Secure", "SameSite=Lax"):
            self.assertIn(flag, got)
        return got.split(";")[0]

    def test_off_by_default(self):
        self.assertEqual(self.ask("GET", "/", VIA).status, 403)

    def test_only_the_configured_name_through_the_proxy(self):
        cookie = self.paired()
        for h in (dict(VIA, Host="other.tail1234.ts.net"), {"Host": HOST},
                  dict(VIA, Host="127.0.0.1"), dict(VIA, Host=f"localhost:{self.port}"),
                  {"Host": "127.0.0.1", "Tailscale-User-Login": "x"},
                  dict(VIA, **{"Tailscale-Funnel-Request": "?1"})):
            self.assertEqual(self.ask("GET", "/", dict(h, Cookie=cookie)).status, 403, h)
        phone.manage({"op": "phone_set", "on": False})
        self.assertEqual(self.ask("GET", "/", dict(VIA, Cookie=cookie)).status, 403)

    def test_unpaired_sees_only_the_pairing_page(self):
        phone.manage({"op": "phone_set", "on": True, "host": HOST})
        r = self.ask("GET", "/", VIA)
        self.assertEqual((r.status, r.text), (200, phone.LOGIN))
        for p in ("/studio.js", "/index.html", "/api/state?days=3"):
            self.assertEqual(self.ask("GET", p, VIA).status, 401, p)
        for p in sorted(phone.PATHS | {"/api/manage", "/api/bridge", "/api/open"}):
            self.assertEqual(self.ask("POST", p, PAGE, {}).status, 401, p)

    def test_paired_phone_reads_the_state(self):
        cookie = self.paired()
        self.assertIn("studio.js", self.ask("GET", "/", dict(VIA, Cookie=cookie)).text)
        with mock.patch.object(server, "state", return_value={}), mock.patch.object(server.accounts, "attach"):
            r = json.loads(self.ask("GET", "/api/state", dict(VIA, Cookie=cookie)).text)
        self.assertTrue(r["remote"])
        self.assertNotIn("phone", r)

    def test_the_phone_asks_only_whether_the_page_changed(self):
        h = dict(VIA, Cookie=self.paired())
        r = self.ask("GET", "/", h)
        tag, build = r.getheader("ETag"), r.getheader("X-BuzzzHub-Build")
        self.assertIn(f'<meta name="build" content="{build}">', r.text)
        self.assertEqual(r.getheader("Cache-Control"), "private, no-cache")
        again = self.ask("GET", "/", dict(h, **{"If-None-Match": tag}))
        self.assertEqual((again.status, again.text, again.getheader("ETag")), (304, "", tag))
        parts = re.findall(r'(?:src|href)="([\w-]+\.(?:js|css)[^"]*)"', r.text)
        self.assertEqual(sorted(p.split("?")[0] for p in parts), sorted(server.PARTS))
        self.assertIn("immutable", self.ask("GET", "/" + parts[0], h).getheader("Cache-Control"))
        for p in ("/studio.js", "/studio.js?v=0123456789ab", "/sw.js"):                    # not this version: never kept
            self.assertEqual(self.ask("GET", p, h).getheader("Cache-Control"), "no-store", p)
        with mock.patch.object(server, "state", return_value={}), mock.patch.object(server.accounts, "attach"):
            self.assertEqual(json.loads(self.ask("GET", "/api/state", h).text)["build"], build)
        # a phone that is no longer paired never gets "nothing changed", but the pairing page, which is not kept
        out = self.ask("GET", "/", dict(VIA, **{"If-None-Match": tag}))
        self.assertEqual((out.status, out.text, out.getheader("Cache-Control")), (200, phone.LOGIN, "no-store"))
        self.assertIsNone(out.getheader("X-BuzzzHub-Build"))
        self.assertEqual(self.ask("GET", "/" + parts[0], VIA).status, 401)

    def test_what_a_phone_may_not_do(self):
        h = dict(PAGE, Cookie=self.paired())
        for p in ("/api/open", "/api/bridge", "/api/project", "/api/psettings"):
            self.assertEqual(json.loads(self.ask("POST", p, h, {"id": "0" * 36}).text)["msg"], "phone_no", p)
        for op in ("phone_code", "phone_set", "phone_remove", "profile_login", "profile_launch", "mcp_toggle",
                   "bridge_start", "alerts", "agent_delete", "trash_purge", "proj_delete", "proj_edit", "proj_merge", "engine_commands", "subscription", "", None, [], {}):
            self.assertEqual(json.loads(self.ask("POST", "/api/manage", h, {"op": op}).text)["msg"], "phone_no", op)

    def test_a_move_from_the_phone_opens_no_window(self):
        h = dict(PAGE, Cookie=self.paired())
        with mock.patch.object(server, "move", return_value=(True, "mv_done_bg", {})) as move:
            self.assertTrue(json.loads(self.ask("POST", "/api/move", h, {"id": "a" * 36, "to": "B", "way": "full"}).text)["ok"])
        self.assertEqual((move.call_args[0][:3], move.call_args[1]), (("a" * 36, "B", "full"), {"window": False, "accept": ""}))

    def test_reviews_from_the_phone(self):
        h, sid = dict(PAGE, Cookie=self.paired()), "a" * 36
        with mock.patch.object(server, "review_agent", return_value=(True, "review_started", {})) as go, \
                mock.patch.object(server, "review_to_agent", return_value=(True, "relayed", {})) as send:
            for op in ("review", "review_send", "review_close"):
                self.assertTrue(json.loads(self.ask("POST", "/api/manage", h, {"op": op, "id": sid}).text)["ok"], op)
            self.assertEqual(go.call_args[0][3], phone.snapshot()["devices"][0]["id"])
            send.assert_called_once()

    def test_another_site_cannot_use_the_phone(self):
        h = dict(PAGE, Cookie=self.paired())
        for bad in ("https://evil.org", "null", f"http://127.0.0.1:{self.port}"):
            self.assertEqual(self.ask("POST", "/api/send", dict(h, Origin=bad), {}).status, 403, bad)
        self.assertEqual(self.ask("POST", "/api/send", {k: v for k, v in h.items() if k != "Origin"}, {}).status, 403)
        self.assertEqual(self.ask("POST", "/api/send", dict(h, **{"Content-Type": "text/plain"}), {}).status, 403)

    def test_phone_sends_and_never_opens_a_window(self):
        h = dict(PAGE, Cookie=self.paired())
        with mock.patch.object(server, "send", return_value=(True, "relayed", {})) as send:
            self.assertTrue(json.loads(self.ask("POST", "/api/send", h, {"id": "a" * 36, "text": "hi"}).text)["ok"])
            send.assert_called_once()
        with mock.patch.object(server, "agent_new", return_value=(True, "", {})) as new:
            self.ask("POST", "/api/manage", h, {"op": "agent_new", "background": False})
        self.assertIs(new.call_args.kwargs["window"], False)
        self.assertIs(new.call_args.args[0]["background"], True)

    def test_phone_makes_a_project(self):
        h, cfg = dict(PAGE, Cookie=self.paired()), {"projects": []}
        d = {"op": "proj_create", "name": "Shop", "emoji": "🛒", "color": "#112233", "description": "d", "keywords": "a, b", "paths": "c", "brief": "x"}
        with mock.patch.object(server, "load_config", return_value=cfg), mock.patch.object(server, "save_config") as save:
            self.assertTrue(json.loads(self.ask("POST", "/api/manage", h, d).text)["ok"])
            self.assertEqual(json.loads(self.ask("POST", "/api/manage", h, d).text)["msg"], "proj_exists")
        save.assert_called_once()
        self.assertEqual(cfg["projects"], [{"titles": [], "keywords": [], "paths": [], "name": "Shop", "emoji": "🛒",
                                            "color": "#112233", "description": "d"}])

    def test_phone_attaches_files(self):
        sid, data = "a" * 36, b"\x89PNG\r\n" + bytes(range(256)) * 400          # more than an ordinary request may hold
        h = dict(PAGE, Cookie=self.paired(), **{"Content-Type": "application/octet-stream"})
        url = f"/api/upload?sid={sid}&name=" + quote("..\\..\\Poza mea <1>.png")

        def up(url, headers, body=data):
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
            self.addCleanup(c.close)
            c.request("POST", url, body, headers)
            r = c.getresponse()
            return r.status, r.read()
        with tempfile.TemporaryDirectory() as td, mock.patch.object(attachments, "DIR", Path(td)), \
                mock.patch.dict(server._latest, {sid: {"id": sid}}):
            self.assertEqual(up(url, {k: v for k, v in h.items() if k != "Cookie"}, b"x")[0], 401)
            self.assertEqual(up(url, dict(h, Origin="https://evil.org"), b"x")[0], 403)
            self.assertEqual(up(url, dict(h, **{"Content-Type": "text/plain"}), b"x")[0], 403)
            self.assertEqual(up(url, {"Origin": "https://evil.org", "Content-Type": "application/octet-stream"}, b"x")[0], 403)
            self.assertFalse(json.loads(up("/api/upload?sid=other&name=a", h)[1])["ok"])
            self.assertEqual(list(Path(td).rglob("*")), [])
            ref = json.loads(up(url, h)[1])["ref"]
            self.assertRegex(ref, r"^a{36}/[0-9a-f]{12}-Poza_mea_1_.png$")
            self.assertEqual((Path(td) / ref).read_bytes(), data)
            r = self.ask("GET", "/api/attachment?f=" + quote(ref), dict(VIA, Cookie=h["Cookie"]))
            self.assertEqual((r.status, r.getheader("Content-Type")), (200, "image/png"))
            self.assertEqual(self.ask("GET", "/api/attachment?f=" + quote(ref), VIA).status, 401)
            t, mine = Path(td) / "t.jsonl", Path(td) / "ș.png"
            mine.write_bytes(data)
            (Path(td) / "x.html").write_text("<script>1</script>")
            use = {"type": "tool_use", "id": "toolu_01", "name": "SendUserFile", "input": {"files": [str(mine), "x.html"]}}
            t.write_text("\n".join(json.dumps(x) for x in (
                {"type": "assistant", "cwd": td, "message": {"content": [use]}},
                {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "toolu_01"}]}})), encoding="utf-8")
            with mock.patch.object(server, "_transcript", return_value=t), \
                    mock.patch.dict(server._latest, {sid: {"id": sid, "engine": "claude"}}):
                sent, ok = f"/api/sent?sid={sid}&id=toolu_01&n=", dict(VIA, Cookie=h["Cookie"])
                self.assertEqual(self.ask("GET", sent + "0", VIA).status, 401)
                r = self.ask("GET", sent + "0", ok)
                self.assertEqual((r.status, r.getheader("Content-Type"), r.getheader("Content-Length")), (200, "image/png", str(len(data))))
                little = Path(td) / "little.jpg"
                little.write_bytes(b"little")
                with mock.patch.object(server.thumbs, "small", return_value=little) as small:
                    r = self.ask("GET", sent + "0&small=1", ok)
                    self.assertEqual((r.status, r.getheader("Content-Type"), r.getheader("Content-Length")), (200, "image/jpeg", "6"))
                    small.assert_called_once()
                    self.assertEqual(self.ask("GET", sent + "0&small=1", VIA).status, 401)
                    self.assertEqual(self.ask("GET", sent + "9&small=1", ok).status, 404)
                r = self.ask("GET", sent + "1", ok)
                self.assertEqual((r.getheader("Content-Type"), r.getheader("X-Content-Type-Options")), ("application/octet-stream", "nosniff"))
                self.assertTrue(r.getheader("Content-Disposition").startswith("attachment"))
                for bad in (sent + "2", sent + "-1", sent + "x", sent, f"/api/sent?sid={sid}&id=toolu_02&n=0",
                            "/api/sent?sid=other&id=toolu_01&n=0", "/api/sent?f=" + quote(str(mine))):
                    self.assertEqual(self.ask("GET", bad, ok).status, 404, bad)
            for bad in ("../../config.json", f"{sid}/../../x", sid + "/0123456789ab-none.png", ""):
                self.assertEqual(self.ask("GET", "/api/attachment?f=" + quote(bad), dict(VIA, Cookie=h["Cookie"])).status, 404, bad)
            js = dict(PAGE, Cookie=h["Cookie"])
            with mock.patch.object(server, "send", return_value=(True, "relayed", {})) as send:
                self.ask("POST", "/api/send", js, {"id": sid, "text": "look", "files": [ref]})
                self.assertEqual(send.call_args.args[1], f"look\n\n{attachments.NOTE['en']}\n- {attachments.path(ref)}")
                send.reset_mock()
                long = "ș" * 5990 + " the end of it"
                self.assertTrue(json.loads(self.ask("POST", "/api/send", js, {"id": sid, "text": long, "files": [ref]}).text)["ok"])
                got = send.call_args.args[1]
                self.assertLess(len(got), 1500)
                self.assertEqual(Path(got.split("\n- ")[1]).read_text(encoding="utf-8"), long)
                self.assertTrue(got.endswith(str(attachments.path(ref))))
                self.assertTrue(json.loads(self.ask("POST", "/api/send", js, {"id": sid, "text": "ș" * 50000}).text)["ok"])
                send.reset_mock()
                self.assertEqual(json.loads(self.ask("POST", "/api/send", js, {"id": sid, "text": "x" * 50001}).text)["msg"], "text_long")
                self.assertEqual(json.loads(self.ask("POST", "/api/send", js, {"id": "b" * 36, "text": "x" * 7000}).text)["msg"], "not_found")
                for files in (["b/" + ref.split("/")[1]], ["C:/Windows/win.ini"], "x", [5], [ref] * 11):
                    self.assertFalse(json.loads(self.ask("POST", "/api/send", js, {"id": sid, "files": files}).text)["ok"], files)
                send.assert_not_called()
            old = Path(td) / ref
            os.utime(old, (1, 1))
            up(url, h)
            self.assertFalse(old.exists())

    def test_model_change_gives_no_window_back(self):
        sid = "a" * 36
        agent = {"id": sid, "wsl": False, "running": True, "mode": "terminal"}
        with mock.patch.dict(server._latest, {sid: agent}), mock.patch.object(server, "load_config", return_value={}), \
                mock.patch.object(server, "save_config"), mock.patch.object(server, "running_sessions", return_value={}), \
                mock.patch.object(server, "put_to_sleep", return_value=(True, "", {})), \
                mock.patch.object(server, "_trusted", return_value=True), mock.patch.object(server, "start_background", return_value=(True, "", {})) as start, \
                mock.patch.object(server, "open_in_terminal", side_effect=AssertionError("window")):
            r = self.ask("POST", "/api/model", dict(PAGE, Cookie=self.paired()), {"id": sid, "effort": "high"})
        self.assertEqual(json.loads(r.text)["msg"], "model_restarted")
        start.assert_called_once()

    def test_settings_need_the_page_on_this_computer(self):
        h = {"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"}
        self.assertEqual(self.ask("POST", "/api/manage", h, {"op": "phone_code"}).status, 403)
        h["Origin"] = f"http://127.0.0.1:{self.port}"
        phone.manage({"op": "phone_set", "on": True, "host": HOST})
        self.assertRegex(json.loads(self.ask("POST", "/api/manage", h, {"op": "phone_code"}).text)["code"], r"^\d{8}$")


if __name__ == "__main__":
    unittest.main()
