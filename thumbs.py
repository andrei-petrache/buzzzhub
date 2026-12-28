"""A small copy of a big picture, for the conversation on the phone; a tap still opens the original.

Made on this computer by Windows itself, once, and kept in cache/small. Where that is not possible (another system, a
format it does not read) the page simply gets the original."""
import hashlib
import os
import subprocess
import threading
import time
import uuid
from pathlib import Path

DIR = Path(__file__).resolve().parent / "cache" / "small"
SIDE, FROM, KEEP = 800, 100 * 1024, 30 * 86400           # the longest side; files under FROM bytes are small enough
KINDS = (".png", ".jpg", ".jpeg")                        # a gif may move
_few = threading.Semaphore(4)                            # a message can bring ten pictures at once

_PS = r"""$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$p=[Drawing.Image]::FromFile($env:BUZZ_IN)
if($p.PropertyIdList -contains 274){
  $turn=@{2='RotateNoneFlipX';3='Rotate180FlipNone';4='Rotate180FlipX';5='Rotate90FlipX';6='Rotate90FlipNone';7='Rotate270FlipX';8='Rotate270FlipNone'}[[int]$p.GetPropertyItem(274).Value[0]]
  if($turn){ $p.RotateFlip($turn) }
}
$k=[Math]::Min(1.0,[int]$env:BUZZ_SIDE/[Math]::Max($p.Width,$p.Height))
$b=New-Object Drawing.Bitmap ([Math]::Max(1,[int]($p.Width*$k))),([Math]::Max(1,[int]($p.Height*$k))),([Drawing.Imaging.PixelFormat]::Format24bppRgb)
$g=[Drawing.Graphics]::FromImage($b); $g.Clear([Drawing.Color]::White); $g.InterpolationMode='HighQualityBicubic'; $g.PixelOffsetMode='HighQuality'
$g.DrawImage($p,0,0,$b.Width,$b.Height)
$q=New-Object Drawing.Imaging.EncoderParameters 1; $q.Param[0]=New-Object Drawing.Imaging.EncoderParameter ([Drawing.Imaging.Encoder]::Quality),([long]82)
$b.Save($env:BUZZ_OUT,([Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq 'image/jpeg' }),$q)
"""


def _make(src, out):
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _PS], capture_output=True, timeout=20,
                   stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                   env=dict(os.environ, BUZZ_IN=str(src), BUZZ_OUT=str(out), BUZZ_SIDE=str(SIDE)))


def _clean():
    for f in DIR.iterdir():
        try:
            if time.time() - f.stat().st_mtime > KEEP:
                f.unlink()
        except OSError:
            pass


def small(f):
    """The small copy of picture f, or f itself. An empty copy means: tried, use the original."""
    f = Path(f)
    part = DIR / f"{uuid.uuid4().hex}.part"
    try:
        st = f.stat()
        if os.name != "nt" or f.suffix.lower() not in KINDS or st.st_size < FROM:
            return f
        out = DIR / (hashlib.sha256(f"{f}\n{st.st_mtime_ns}\n{st.st_size}\n{SIDE}".encode("utf-8")).hexdigest()[:24] + ".jpg")
        with _few:
            if not out.is_file():
                DIR.mkdir(parents=True, exist_ok=True)
                _clean()
                _make(f, part)
                if not part.is_file() or part.stat().st_size >= st.st_size:
                    part.write_bytes(b"")
                os.replace(part, out)
        return out if out.stat().st_size else f
    except (OSError, subprocess.SubprocessError):
        return f
    finally:
        try:
            part.unlink(missing_ok=True)
        except OSError:
            pass
