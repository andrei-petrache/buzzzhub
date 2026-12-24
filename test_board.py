import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import board


class BoardTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = mock.patch.object(board, "FILE", Path(tmp.name) / "tasks.json")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_validation_boundaries(self):
        for key, n in (("title", 140), ("body", 20000), ("project", 150), ("agent", 100)):
            self.assertTrue(board.update({"title": "t", key: "x" * n})["ok"], key)
            bad = board.update({"title": "t", key: "x" * (n + 1)})
            self.assertEqual(bad, dict(ok=False, error="invalid"), key)
        for bad in ({}, {"title": ""}, {"title": "   "}, {"title": 5}, {"title": "t", "body": None},
                    {"title": "t", "state": "blocked"}, {"title": "t", "priority": "low"}):
            self.assertEqual(board.update(bad), dict(ok=False, error="invalid"), bad)
        self.assertEqual(len(board.read()), 4)
        self.assertEqual(board.update({"title": "  padded  "})["task"]["title"], "padded")

    def test_unicode(self):
        title = "Задача ✓ 日本語 🚀 naïve"
        self.assertTrue(board.update({"title": title, "body": "e\u0301"})["ok"])
        self.assertIn(title, board.FILE.read_text(encoding="utf-8"))
        self.assertEqual(board.read()[0]["title"], title)
        self.assertTrue(board.update({"title": "🚀" * 140})["ok"])
        self.assertEqual(board.update({"title": "🚀" * 141})["error"], "invalid")

    def test_simultaneous_stale_revision(self):
        task = board.update({"title": "t"})["task"]
        barrier, results = threading.Barrier(8), []
        def edit(i):
            barrier.wait()
            results.append(board.update(dict(id=task["id"], revision=1, title=f"w{i}")))
        threads = [threading.Thread(target=edit, args=(i,)) for i in range(8)]
        for t in threads: t.start()
        for t in threads: t.join()
        self.assertEqual(sum(r["ok"] for r in results), 1)
        self.assertEqual([r["error"] for r in results if not r["ok"]], ["conflict"] * 7)
        self.assertEqual(board.read()[0]["revision"], 2)
        self.assertEqual(board.update(dict(id="missing", revision=1, title="x"))["error"], "conflict")

    def test_failed_replace_preserves_data(self):
        task = board.update({"title": "t", "body": "keep"})["task"]
        before = board.FILE.read_bytes()
        with mock.patch.object(board.Path, "replace", side_effect=OSError("disk full")):
            self.assertEqual(board.update(dict(id=task["id"], revision=1, title="lost")),
                             dict(ok=False, error="storage"))
            self.assertEqual(board.update({"title": "new"})["error"], "storage")
        self.assertEqual(board.FILE.read_bytes(), before)
        self.assertEqual([(t["title"], t["revision"]) for t in board.read()], [("t", 1)])
        self.assertTrue(board.update(dict(id=task["id"], revision=1, title="ok"))["ok"])

    def test_corrupt_storage_not_overwritten(self):
        board.FILE.write_text("{broken", encoding="utf-8")
        self.assertEqual(board.update({"title": "t"}), dict(ok=False, error="storage"))
        self.assertEqual(board.FILE.read_text(encoding="utf-8"), "{broken")


if __name__ == "__main__":
    unittest.main()
