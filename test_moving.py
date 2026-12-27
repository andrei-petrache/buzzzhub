import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import moving
import server
import terminal


def line(**d):
    return json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n"   # compact, as the clients write it


def user(text, **d):
    return line(type="user", message={"content": text}, **d)


def agent(*blocks, stop="tool_use", **d):
    return line(type="assistant", message={"content": list(blocks), "stop_reason": stop}, **d)


class MovingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.main, self.other = self.root / ".claude", self.root / "other"
        self.sid = "11111111-2222-3333-4444-555555555555"
        self.file = self.main / "projects" / "C--work" / f"{self.sid}.jsonl"
        self.file.parent.mkdir(parents=True)
        self.other.mkdir()
        self.file.write_text(user("hello"), encoding="utf-8")
        self.enterContext(patch.object(moving, "MAIN", self.main))
        self.enterContext(patch.object(moving, "RELAY", self.root / "relay"))
        self.enterContext(patch.object(server, "CONFIG", self.root / "config.json"))
        self.enterContext(patch.object(server.bridge_start, "JOURNAL", self.root / "starts.jsonl"))
        (self.root / "config.json").write_text("{}")

    def test_transfer_moves_the_whole_conversation(self):
        (self.file.with_suffix("") / "subagents").mkdir(parents=True)
        (self.main / "file-history" / self.sid).mkdir(parents=True)
        moving.transfer(self.file, self.other)
        self.assertFalse(self.file.exists())
        self.assertTrue((self.other / "projects" / "C--work" / self.file.name).is_file())
        self.assertTrue((self.other / "projects" / "C--work" / self.sid / "subagents").is_dir())
        self.assertTrue((self.other / "file-history" / self.sid).is_dir())

    def test_transfer_never_overwrites(self):
        there = self.other / "projects" / "C--work" / self.file.name
        there.parent.mkdir(parents=True)
        there.write_text("other")
        with self.assertRaises(FileExistsError):
            moving.transfer(self.file, self.other)
        self.assertEqual(there.read_text(), "other")
        self.assertTrue(self.file.exists())

    def test_protections_go_along_without_secrets(self):
        (self.main / "settings.json").write_text(json.dumps({
            "permissions": {"defaultMode": "auto"}, "hooks": {"PreToolUse": [1]}, "apiKeyHelper": "SECRET",
            "env": {"CLAUDE_CODE_AUTO_COMPACT_WINDOW": "300000", "TOKEN": "SECRET"}}))
        (self.main / "projects" / "C--work" / "memory").mkdir()
        s = moving.inherited(r"C:\work")
        self.assertEqual(s["hooks"], {"PreToolUse": [1]})
        self.assertEqual(s["autoMemoryDirectory"], (self.main / "projects" / "C--work" / "memory").as_posix())
        self.assertNotIn("SECRET", json.dumps(s))

    def test_environment_only_for_moved_agents(self):
        self.assertEqual(moving.extra_env({"id": "a", "home": None}, {}), {})
        e = moving.extra_env({"id": "a", "home": "H"}, {"moved": {"a": "X"}})
        self.assertEqual(e, {"CLAUDE_CONFIG_DIR": "H", "CLAUDE_CODE_DISABLE_ACCOUNT_DIALOG": "1"})
        self.assertIsNone(server._env({"id": "a", "home": None}))

    def test_summary_of_a_claude_conversation(self):
        edit = {"type": "tool_use", "name": "Edit", "input": {"file_path": "C:/work/a.py"}}
        temp = {"type": "tool_use", "name": "Write", "input": {"file_path": r"C:\Users\x\AppData\Local\Temp\t.py"}}
        self.file.write_text(
            user("EARLIER", isCompactSummary=True) + user("first") + agent({"type": "text", "text": "working"})
            + agent(edit, temp) + agent({"type": "text", "text": "done one"}) + user("hidden", isMeta=True)
            + user("<system>no</system>") + user("second") + agent({"type": "text", "text": "done two"}, stop="end_turn"), encoding="utf-8")
        d = moving.read_claude(self.file, server.user_text)
        self.assertEqual(d, dict(steps=[], summary="EARLIER", asks=["first", "second"], replies=["done one", "done two"],
                                 files=["C:/work/a.py"]))
        f, text = moving.handoff(dict(id=self.sid, title="T", cwd="C:/work"), self.file, server.user_text, "ro")
        self.assertIn(str(f), text)
        self.assertIn("done two", f.read_text(encoding="utf-8"))

    def test_summary_of_a_codex_conversation(self):
        item = lambda **it: line(type="event_msg", payload={"type": "item_completed", "item": it})
        say = lambda t, s: item(type=t, content=[{"type": "text", "text": s}])
        self.file.write_text(say("UserMessage", "do it") + item(type="FileChange", changes={"b.py": {}})
                             + say("AgentMessage", "ready"), encoding="utf-8")
        self.assertEqual(moving.read_codex(self.file), dict(steps=["Edit: b.py"], summary="", asks=["do it"],
                                                               replies=["ready"], files=["b.py"]))
        with open(self.file, "a", encoding="utf-8") as fh:
            fh.write(line(type="event_msg", payload={"type": "task_complete"}))
        self.assertEqual(moving.read_codex(self.file)["steps"], [])

    def test_long_summary_keeps_its_end(self):
        s = moving._middle("a" * 5000 + "NEXT STEP", 1000)
        self.assertTrue(s.endswith("NEXT STEP"))
        self.assertLess(len(s), 1100)

    def _move(self, way="full", account="B", kind="signed", window=True, trusted=True, began=(True, "bg", {}), **agent_):
        a = dict(id=self.sid, title="T", engine="claude", wsl=False, home=None, app="cli", running=False, mode=None,
                 status="sleeping", project="@other", cwd=str(self.root), cwd_start=str(self.root), model=None, effort=None)
        a.update(agent_)
        rows = [dict(name="A", engine="claude", home=self.main), dict(name="B", engine="claude", home=self.other),
                dict(name="P", engine="claude", home=self.root / "p", paused=True),
                dict(name="C", engine="codex", home=server.codex.HOME.resolve())]
        with (patch.object(server, "_latest", {self.sid: a}), patch.object(server.routing, "profiles", return_value=rows),
              patch.object(server.accounts, "lookup", return_value={"kind": kind}),
              patch.object(server, "_transcript", return_value=self.file), patch.object(server, "_wait_gone", return_value=True),
              patch.object(server, "_close_old_windows"), patch.object(server, "_forget_stopped_job"),
              patch.object(server, "_trusted", return_value=trusted), patch.object(server, "log_message"),
              patch.object(server, "start_background", return_value=began) as self.bg,
              patch.object(server, "put_to_sleep", return_value=(True, "slept", {})) as self.sleep,
              patch.object(server, "new_agent", return_value=(True, "agent_term", {"id": "new-id"})) as self.new,
              patch.object(server, "open_in_terminal", return_value=(True, "opened", {"term": "T"})) as self.opened):
            return server.move(self.sid, account, way, window=window)[:2]

    def test_unfinished_turn(self):
        tool = {"type": "tool_use", "name": "Bash", "input": {"description": "Run the tests"}}
        result = user([{"type": "tool_result", "content": "ok"}])
        limit = agent({"type": "text", "text": "You've hit your limit"}, stop="stop_sequence", isApiErrorMessage=True)
        done = agent({"type": "text", "text": "ready"}, stop="end_turn")
        for text, want in ((user("go"), True), (user("go") + agent(tool) + result, True),
                           (user("go") + agent(tool) + result + limit, True), (user("go") + done, False),
                           (user("go") + done + user("<local-command-stdout>x</local-command-stdout>"), False),
                           (user("go") + agent(tool) + user([{"type": "text", "text": "[Request interrupted by user]"}]), False)):
            self.file.write_text(text, encoding="utf-8")
            self.assertEqual(moving.unfinished(self.file), want, text)
        self.file.write_text(user("go") + agent(tool) + result + limit, encoding="utf-8")
        d = moving.read_claude(self.file, server.user_text)
        self.assertEqual((d["steps"], d["replies"]), (["Bash: Run the tests"], []))

    def test_finished_agent_waits_after_the_move(self):
        self.file.write_text(user("go") + agent({"type": "text", "text": "ready"}, stop="end_turn"), encoding="utf-8")
        self.assertEqual(self._move(), (True, "mv_done"))
        self.assertEqual(self.opened.call_args[0][1], "")

    def test_move_full(self):
        self.assertEqual(self._move(running=True, mode="background"), (True, "mv_done_on"))
        self.assertEqual(self.opened.call_args[0][1], moving.TEXT["en"]["on"])
        self.sleep.assert_called_once()
        self.assertEqual(self.opened.call_args[0][3]["home"], str(self.other))
        self.assertEqual(server.load_config()["moved"], {self.sid: "B"})

    def test_from_the_phone_nothing_moves_when_the_folder_is_not_trusted(self):
        for way in ("full", "summary"):
            self.assertEqual(self._move(way, window=False, trusted=False, running=True), (False, "mv_untrusted"))
            self.sleep.assert_not_called()
            self.new.assert_not_called()
        self.assertTrue(self.file.exists())
        self.assertNotIn("moved", server.load_config())

    def test_from_the_phone_it_goes_on_in_the_background(self):
        self.assertEqual(self._move(window=False, running=True, mode="terminal", began=(True, "bg", {"id": "copy"})), (True, "mv_done_bg"))
        self.opened.assert_not_called()
        self.assertEqual((self.bg.call_args[0][0]["home"], self.bg.call_args[0][1]), (str(self.other), moving.TEXT["en"]["on"]))
        self.assertEqual(server.load_config()["moved"], {self.sid: "B", "copy": "B"})

    def test_from_the_phone_one_that_did_not_start(self):
        self.assertEqual(self._move(window=False, began=(False, "not_started", {"out": "x"})), (True, "mv_done_off"))

    def _from_home(self, **k):
        """An agent that began in the home folder and works in a project; the home folder is never trusted."""
        home = self.root / "me"
        self.work = home / "shop"
        self.work.mkdir(parents=True, exist_ok=True)
        with patch.object(Path, "home", staticmethod(lambda: home)):
            r = self._move(window=False, **dict(dict(cwd=str(self.work), cwd_start=str(home)), **k))
            self.at = server._launch_dir({"id": self.sid, "cwd": str(home), "cwd_start": str(home)})
        return r

    def test_from_the_phone_one_started_in_the_home_folder_goes_on_in_its_project(self):
        self.assertEqual(self._from_home(trusted=False, running=True), (False, "mv_untrusted"))
        self.assertNotIn("start_in", server.load_config())
        self.assertEqual(self._from_home(running=True), (True, "mv_done_bg"))
        self.assertEqual((server.load_config()["start_in"], self.at), ({self.sid: str(self.work)}, str(self.work)))
        self.assertIn(str(self.work), self.bg.call_args[0][1])

    def test_from_the_phone_one_that_works_in_the_home_folder_stays(self):
        self.assertEqual(self._from_home(trusted=False, running=True, cwd=str(self.root / "me")), (False, "mv_home"))
        self.sleep.assert_not_called()

    def test_it_keeps_its_memory_and_work_folder(self):
        (self.main / "projects" / moving.slug(self.root) / "memory").mkdir(parents=True)
        a = {"id": self.sid, "project": "@other", "home": None, "cwd": str(self.root), "cwd_start": str(self.root)}
        for cfg, want in (({}, (None, None)), ({"start_in": {self.sid: str(self.root)}},
                          ((self.main / "projects" / moving.slug(self.root) / "memory").as_posix(), [str(self.root)]))):
            with patch.object(server.asks, "settings", return_value={}), patch.object(moving, "MAIN", self.main), \
                    patch.object(moving, "scratch", side_effect=lambda n, s: s) as out:
                server._project_settings(a, cfg)
            s = out.call_args[0][1]
            self.assertEqual((s.get("autoMemoryDirectory"), (s.get("permissions") or {}).get("additionalDirectories")), want)

    def test_from_the_phone_a_finished_agent_waits(self):
        self.file.write_text(user("go") + agent({"type": "text", "text": "ready"}, stop="end_turn"), encoding="utf-8")
        self.assertEqual(self._move(window=False), (True, "mv_done_wait"))
        self.bg.assert_not_called()
        self.opened.assert_not_called()

    def test_from_the_phone_a_summary_starts_in_the_background_with_the_same_rights(self):
        bs = server.bridge_start
        bs._write("started", id=self.sid, engine="claude", mode="plan")
        for account in ("C", "B"):
            self.assertEqual(self._move("summary", account=account, window=False), (True, "mv_handed"))
            self.assertTrue(self.new.call_args[0][0]["background"])
            self.assertIs(self.new.call_args[1]["window"], False)
            if account == "C":
                self.assertEqual(self.new.call_args[1]["sandbox"], "read-only")
                self.assertEqual(bs.sandbox_of("new-id"), "read-only")        # Codex in the background: known at once

    def test_summary_keeps_the_mode_of_an_agent_started_by_an_agent(self):
        bs = server.bridge_start
        self.assertEqual(self._move("summary"), (True, "mv_handed"))
        self.assertNotIn("--permission-mode", self.new.call_args[0][3])     # the user's own agent
        self.assertIsNone(bs.mode_of("new-id"))
        bs._write("started", id=self.sid, engine="claude", mode="plan")
        self.assertEqual(self._move("summary"), (True, "mv_handed"))
        self.assertEqual(self.new.call_args[0][3][-2:], ["--permission-mode", "plan"])
        self.assertEqual(bs.mode_of("new-id"), "plan")
        self.assertEqual(self._move("summary", account="C"), (True, "mv_handed"))
        self.assertEqual(self.new.call_args[1]["sandbox"], "read-only")
        self.new.call_args[1]["found"]("codex-id")
        self.assertEqual(bs.sandbox_of("codex-id"), "read-only")
        # it is the user's now: not one of the open sessions, and not for stop_agent
        self.assertEqual(bs.open_count(bs.journal(), {"new-id": {"running": True}, "codex-id": {"running": True}}, True,
                                       bs.time.time() + bs.GRACE + 1), 0)
        self.assertFalse(bs.stop({"id": "new-id"}, None)["ok"])

    def test_codex_window_sandbox(self):
        with (patch.object(server.codex, "exe", return_value="codex"), patch.object(server.codex, "models", return_value=[]),
              patch.object(server.codex, "window_flags", return_value=[]), patch.object(server, "_codex_watch_new") as watch,
              patch.object(server, "_banner", return_value=[]),
              patch.object(terminal, "open_window", return_value=(True, "t")) as window):
            for found, want in ((None, False), (print, True)):
                server.codex_new({}, "N", str(self.root), "go", server.OTHER, "en", sandbox="read-only", found=found)
                self.assertEqual('sandbox_mode="read-only"' in window.call_args[0][3], want)
                self.assertIs(watch.call_args[0][4], found)

    def test_move_refuses(self):
        self.assertEqual(self._move(account="A"), (False, "mv_same"))
        self.assertEqual(self._move(account="P"), (False, "mv_no_account"))
        self.assertEqual(self._move(account="?"), (False, "mv_no_account"))
        self.assertEqual(self._move(kind="off"), (False, "mv_signed_out"))
        self.assertEqual(self._move(app="claude-desktop"), (False, "mv_summary_only"))
        self.assertEqual(self._move("summary", app="claude-desktop", status="working"), (False, "mv_working"))
        self.assertTrue(self.file.exists())

    def test_move_with_summary_keeps_the_conversation(self):
        self.assertEqual(self._move("summary", running=True), (True, "mv_handed"))
        self.assertTrue(self.file.exists())
        self.assertEqual(self.new.call_args[0][2], str(self.other))
        self.sleep.assert_called_once()

    def test_move_with_summary_keeps_one_agent(self):
        self.assertEqual(self._move("summary"), (True, "mv_handed"))
        self.assertEqual(self.new.call_args[0][0]["name"], "T")           # the new agent keeps the name
        h = server.load_config()["handed"][self.sid]
        self.assertEqual(h["to"], "B")

    def _agent(self, sid, mtime, title="T"):
        return dict(id=sid, title=title, project="@other", engine="claude", mtime=mtime)

    def test_moved_agent_is_hidden_until_used_or_shown(self):
        now, new = __import__("time").time(), "99999999-2222-3333-4444-555555555555"
        cfg = {"handed": {self.sid: {"to": "B", "t": now - 600}}}
        server.save_config(cfg)
        shown, moved = server._hide_moved([self._agent(self.sid, now - 650), self._agent(new, now)], server.load_config())
        self.assertEqual([a["id"] for a in shown], [new])
        self.assertEqual([(m["id"], m["to"]) for m in moved], [(self.sid, "B")])
        # written to after the move: it was used again, so it shows, and keeps its mark
        shown, moved = server._hide_moved([self._agent(self.sid, now - 60)], server.load_config())
        self.assertEqual(([a["id"] for a in shown], moved), ([self.sid], []))
        self.assertTrue(server.load_config()["handed"][self.sid]["shown"])
        # the user shows it
        server.save_config(cfg)
        self.assertEqual(server.show_moved(self.sid)[:2], (True, "moved_shown"))
        self.assertEqual(server._hide_moved([self._agent(self.sid, now - 650)], server.load_config())[1], [])
        self.assertEqual(server.show_moved(new)[:2], (False, "not_found"))

    def test_old_marks_are_dropped(self):
        server.save_config({"handed": {self.sid: {"to": "B", "t": 1}}})
        self.assertEqual(server._hide_moved([], server.load_config()), ([], []))
        self.assertEqual(server.load_config()["handed"], {})

    def test_the_new_agent_is_the_one_found_by_name(self):
        old = dict(self._agent(self.sid, 1), handed={"to": "B", "t": 1, "shown": True})
        new = self._agent("99999999-2222-3333-4444-555555555555", 2)
        self.assertEqual(server.find_agents([old, new], "T"), [new])
        self.assertEqual(server.find_agents([old], "T"), [old])

    def test_no_second_agent_while_the_first_still_runs(self):
        with patch.object(server, "_stop_for_move", return_value=(False, "still_running", {})):
            self.assertEqual(self._move("summary", running=True), (False, "still_running"))
            self.assertEqual(self._move("full", running=True), (False, "still_running"))
        self.new.assert_not_called()
        self.opened.assert_not_called()
        self.assertTrue(self.file.exists())

    def test_window_variables_stay_with_the_command(self):
        with patch.object(terminal, "SCRIPTS", self.root / "s"):
            sh = terminal._bash_script("a" * 8, "t", [], ["claude"], "C:/x", "bye", {"K": "v w"}).read_text(encoding="utf-8")
            cmd = terminal._cmd_script("a" * 8, "t", [], ["claude"], "C:/x", "bye", {"K": "v"}).read_text(encoding="utf-8")
        self.assertIn("env 'K=v w' claude", sh)
        self.assertLess(cmd.index("setlocal"), cmd.index('set "K=v"'))
        self.assertLess(cmd.index("\nclaude"), cmd.index("endlocal"))


if __name__ == "__main__":
    unittest.main()
