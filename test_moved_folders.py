import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server


class MovedFolders(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        for d in ("new/app/src", "special", "old2"):
            (self.root / d).mkdir(parents=True)
        self.old = str(self.root / "gone")
        self.cfg = {"moved_folders": {self.old.replace("\\", "/"): str(self.root / "new"),
                                      self.old + "/money": str(self.root / "special")}}
        p = mock.patch.object(server, "load_config", lambda: self.cfg)
        p.start()
        self.addCleanup(p.stop)

    def at(self, folder):
        return Path(server._launch_dir({"cwd_start": folder}))

    def test_folder_and_its_subfolders(self):
        self.assertEqual(self.at(self.old), self.root / "new")
        self.assertEqual(self.at(self.old + "/app/src"), self.root / "new/app/src")

    def test_the_longest_old_folder_wins(self):
        self.assertEqual(self.at(self.old + "/money"), self.root / "special")

    def test_an_existing_folder_is_never_replaced(self):
        here = str(self.root / "old2")
        self.cfg["moved_folders"][here] = str(self.root / "new")
        self.assertEqual(self.at(here), Path(here))

    def test_only_whole_names_and_only_what_exists(self):
        for f in (self.old + "-other", self.old + "/not-copied"):
            self.assertEqual(self.at(f), Path.home())
            self.assertIsNone(server._there(f))

    def test_without_the_setting(self):
        self.cfg = {}
        self.assertEqual(self.at(self.old), Path.home())
        self.assertIsNone(server._there(None, ""))


if __name__ == "__main__":
    unittest.main()
