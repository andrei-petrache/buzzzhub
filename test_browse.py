"""The files of an agent's folder: only what is listed, never outside, never a file with passwords."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import browse


class Browse(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.td.cleanup)
        self.top = Path(self.td.name).resolve()
        self.dir = self.top / "shop"
        (self.dir / "web").mkdir(parents=True)
        (self.dir / "pay.py").write_bytes("def pay():\r\n    pass  # ăîș\r\n".encode())
        (self.dir / "web" / "a.js").write_text("1")
        (self.dir / ".env").write_text("KEY=hidden-value")
        (self.dir / "logo.png").write_bytes(b"\x89PNG\0\0")
        (self.dir / "data.bin").write_bytes(b"a\0b")
        (self.top / "outside.txt").write_text("outside")
        self.addCleanup(browse._seen.clear)

    def open(self):
        got = browse.roots("s", {"cwd": str(self.dir)}, [])
        self.assertEqual([r["name"] for r in got], ["shop"])
        return got[0]["folder"]

    def test_list_and_read(self):
        root = self.open()
        self.assertEqual(browse.files("s", root), {"files": [".env", "data.bin", "logo.png", "pay.py", "web/a.js"], "cut": False})
        self.assertEqual(browse.look("s", root, "pay.py")["text"], "def pay():\n    pass  # ăîș\n")
        self.assertTrue(browse.look("s", root, "logo.png")["picture"])
        self.assertTrue(browse.look("s", root, "data.bin")["binary"])
        self.assertEqual(browse.look("s", root, ".env"), {"hidden": True})
        self.assertIsNone(browse.place("s", root, ".env"))

    def test_only_what_was_offered(self):
        root = self.open()
        self.assertIsNone(browse.look("s", root, "pay.py"))                  # not listed yet
        browse.files("s", root)
        for path in ("../outside.txt", str(self.top / "outside.txt"), "web/../../outside.txt", "missing.py", ""):
            self.assertIsNone(browse.look("s", root, path), path)
        self.assertIsNone(browse.files("s", str(self.top)))
        self.assertIsNone(browse.files("another", root))

    def test_link_that_leads_outside(self):
        try:
            os.symlink(self.top / "outside.txt", self.dir / "link.txt")
        except OSError:
            self.skipTest("links need more rights here")
        root = self.open()
        self.assertIn("link.txt", browse.files("s", root)["files"])
        self.assertIsNone(browse.look("s", root, "link.txt"))

    def test_private_folders(self):
        with patch.object(Path, "home", return_value=self.dir):
            for folder in (self.dir, self.top, Path(self.dir.anchor)):
                self.assertEqual(browse.roots("s", {"cwd": str(folder)}, []), [], folder)
            self.assertEqual(len(browse.roots("s", {"cwd": str(self.dir / "web")}, [])), 1)

    def test_git_leaves_out_ignored_files(self):
        if subprocess.run(["git", "init", "-q", str(self.dir)], capture_output=True).returncode:
            self.skipTest("no git")
        (self.dir / ".gitignore").write_text("web/\n")
        root = self.open()
        self.assertEqual(browse.files("s", root)["files"], [".env", ".gitignore", "data.bin", "logo.png", "pay.py"])


if __name__ == "__main__":
    unittest.main()
