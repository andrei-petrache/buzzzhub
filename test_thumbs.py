import os
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

import thumbs


def png(w, h):
    """A picture that does not compress well, without any library."""
    rows = b"".join(b"\0" + os.urandom(w * 3) for _ in range(h))
    part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    return (b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + part(b"IDAT", zlib.compress(rows, 1)) + part(b"IEND", b""))


class Thumbs(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.dir = Path(td.name)
        p = mock.patch.object(thumbs, "DIR", self.dir / "small")
        p.start()
        self.addCleanup(p.stop)

    def file(self, name, data):
        f = self.dir / name
        f.write_bytes(data)
        return f

    @unittest.skipUnless(os.name == "nt", "made by Windows")
    def test_big_picture_gets_a_small_copy_once(self):
        f = self.file("poză mare.png", png(1200, 600))
        got = thumbs.small(f)
        self.assertNotEqual(got, f)
        self.assertEqual(got.read_bytes()[:3], b"\xff\xd8\xff")
        self.assertLess(got.stat().st_size, f.stat().st_size)
        with mock.patch.object(thumbs, "_make", side_effect=AssertionError("made again")):
            self.assertEqual(thumbs.small(f), got)
        self.assertEqual([x.suffix for x in thumbs.DIR.iterdir()], [".jpg"])

    def test_original_when_no_small_copy_is_possible(self):
        big = b"x" * (thumbs.FROM + 1)
        with mock.patch.object(thumbs, "_make") as make:
            for f in (self.file("a.png", b"x"), self.file("a.gif", big), self.file("a.html", big), self.dir / "none.png"):
                self.assertEqual(thumbs.small(f), f)
            make.assert_not_called()
        if os.name == "nt":
            bad = self.file("bad.png", big)
            with mock.patch.object(thumbs, "_make") as make:            # it could not: tried once, not at every look
                self.assertEqual((thumbs.small(bad), thumbs.small(bad)), (bad, bad))
                make.assert_called_once()


if __name__ == "__main__":
    unittest.main()
