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
        for folder, sender, want in (("D:/work", "Boss", "Desk"), ("C:/shop", "Boss", None), ("D:/work", "nobody", None)):
            cfg = json.loads(json.dumps(CFG))
            with (mock.patch.object(server.bridge_start, "start", return_value={"ok": True, "id": "new", "title": "T"}),
                  mock.patch.object(server, "load_config", lambda: cfg), mock.patch.object(server, "save_config"),
                  mock.patch.object(server, "_mark_last_message"), mock.patch.object(server, "_latest", {"boss": boss}),
                  mock.patch.object(server, "find_agents", lambda agents, name: [a for a in agents if a["title"] == name])):
                server._bridge_start({"project": folder, "from": sender})
            self.assertEqual(cfg["assignments"].get("new"), want, (folder, sender))


if __name__ == "__main__":
    unittest.main()
