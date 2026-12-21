"""Which project a session belongs to."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server
import usage

CFG = {"shared_folders": ["D:/work"], "assignments": {"pinned": "Wine"}, "projects": [
    {"name": "Shop", "titles": ["review"], "keywords": ["shop"], "paths": ["shop"]},
    {"name": "Wine", "titles": [], "keywords": ["cellar"], "paths": ["d:/work", "wine-site"]},
    {"name": "Desk", "titles": [], "keywords": ["desk"], "paths": ["desk-app"]}]}


class Projects(unittest.TestCase):
    def find(self, title="", cwd="D:\\work", files=(), prompts=(), sid="s"):
        return server.find_project(sid, dict(title=title, cwds=[(cwd, 5)], files=list(files), prompts=list(prompts)), CFG)

    def test_a_shared_folder_proves_nothing(self):
        self.assertEqual(self.find("cheapest router online"), server.OTHER)
        self.assertEqual(self.find(cwd="D:\\work\\n8n"), server.OTHER)
        self.assertEqual(self.find(cwd="D:\\work\\wine-site"), "Wine")
        self.assertEqual(self.find(cwd="C:\\Users\\me\\wine-site"), "Wine")

    def test_order(self):
        self.assertEqual(self.find("desk", cwd="C:/shop", sid="pinned"), "Wine")
        self.assertEqual(self.find("desk design", cwd="C:/shop"), "Desk")
        self.assertEqual(self.find("review", cwd="C:/desk-app"), "Desk")
        self.assertEqual(self.find("review"), "Shop")
        self.assertEqual(self.find(files=[("C:/desk-app/src", 3)], prompts=["open the shop"]), "Desk")
        self.assertEqual(self.find(prompts=["open the shop"]), "Shop")

    def test_files_need_a_clear_majority(self):
        self.assertEqual(self.find(files=[("C:/desk-app", 2)]), server.OTHER)
        self.assertEqual(self.find(files=[("C:/desk-app", 3), ("C:/shop", 3)]), server.OTHER)
        self.assertEqual(self.find(files=[("C:/desk-app/a", 2), ("C:/desk-app/b", 2), ("C:/shop", 3), ("D:/work", 90)]), "Desk")

    def test_folders_are_counted_in_the_whole_file(self):
        def reply(*paths):
            return json.dumps({"type": "assistant", "message": {"id": "m1", "usage": {"output_tokens": 1}, "content": [
                {"type": "tool_use", "name": "Edit", "input": {"file_path": p}} for p in paths]}}) + "\n"
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(usage, "CACHE_FILE", Path(tmp) / "none.json"):
            f = Path(tmp) / "s.jsonl"
            f.write_text(reply("C:\\desk-app\\a.py", "name-only") + reply("C:\\desk-app\\b.py", "C:/shop/x"), encoding="utf-8")
            index = usage.Index()
            self.assertEqual(index.dirs(f), [("C:\\desk-app", 2), ("C:/shop", 1)])
            with open(f, "a", encoding="utf-8") as fh:
                fh.write(reply("C:/shop/y", "C:/shop/z"))
            self.assertEqual(index.dirs(f)[0], ("C:/shop", 3))

    def test_started_by_an_agent(self):
        boss = {"id": "boss", "title": "Boss", "project": "Desk"}
        for folder, sender, want in (("D:/work", "Boss", "Desk"), ("C:/shop", "Boss", "Shop"), ("D:/work", "nobody", "@other")):
            got = []
            with (mock.patch.object(server.bridge_start, "start", lambda d, *a: got.append(d["hub_project"]) or {"ok": True, "id": "new"}),
                  mock.patch.object(server, "load_config", lambda: CFG),
                  mock.patch.object(server, "_mark_last_message"), mock.patch.object(server, "_latest", {"boss": boss}),
                  mock.patch.object(server, "find_agents", lambda agents, name: [a for a in agents if a["title"] == name])):
                server._bridge_start({"project": folder, "from": sender})
            self.assertEqual(got, [want], (folder, sender))

    def test_card(self):
        cfg = json.loads(json.dumps(CFG))
        cfg["projects"][2].update(description="desk planner", brief='Code in C:\\desk-app.\nLead: "Desk lead", 100%.')
        card = server.project_card("Desk", cfg)
        self.assertIn("“Desk” (desk planner)", card)
        self.assertIn("desk-app", card)
        self.assertIn("Lead: Desk lead , 100 .", card)
        self.assertFalse(set(card) & set('"%\n\r'))
        self.assertEqual(server.project_card(server.OTHER, cfg), "")
        p = server._project_fields({"name": "Desk", "brief": " x " * 2000}, cfg["projects"][2])
        self.assertEqual(len(p["brief"]), server.BRIEF_MAX)
        self.assertEqual(server._project_fields({"name": "Desk"}, cfg["projects"][2])["brief"], cfg["projects"][2]["brief"])

    def test_new_agents_get_the_card(self):
        cfg = json.loads(json.dumps(CFG))
        cfg["projects"][2]["brief"] = "Lead: Boss."
        runs = []
        class Done:
            returncode, stdout, stderr = 0, b"", b""
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(server, "load_config", lambda: cfg), mock.patch.object(server, "save_config"), \
                mock.patch.object(server, "log_message"), mock.patch.object(server, "CLAUDE", "claude"), \
                mock.patch.object(server.subprocess, "run", lambda cmd, **k: runs.append(cmd) or Done()), \
                mock.patch.object(server, "codex_new", lambda d, name, folder, text, *a, **k: runs.append(text) or (True, "", {})):
            for pr in ("Desk", "", "nope"):
                server.new_agent({"name": "n", "folder": tmp, "text": "do it", "background": True, "project": pr})
            server.new_agent({"name": "n", "folder": tmp, "text": "do it", "background": True, "project": "Desk", "engine": "codex"})
        card = server.project_card("Desk", cfg)
        self.assertEqual(runs[0][runs[0].index("--append-system-prompt") + 1], card)
        self.assertIn("Lead: Boss.", card)
        self.assertNotIn("--append-system-prompt", runs[1])
        self.assertNotIn("--append-system-prompt", runs[2])
        self.assertEqual(runs[3], card + "\n\ndo it")


if __name__ == "__main__":
    unittest.main()
