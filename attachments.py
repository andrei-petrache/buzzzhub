"""Pictures and files you add to a message. They are kept on this computer only, in cache/attachments, and the agent
gets their paths: it opens them itself. Copies older than KEEP days are removed when a new one arrives."""
import re
import secrets
import time
from pathlib import Path

DIR = Path(__file__).resolve().parent / "cache" / "attachments"
MAX_FILE = 20 * 1024 * 1024
MAX_FILES = 10
KEEP = 30
PICTURES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}
MAX_TEXT = 50000                                     # characters in one message
LONG = 6000                                          # above this the text goes in a file: a running agent gets
                                                     # messages through a session that copies them word by word
_REF = re.compile(r"[0-9a-zA-Z-]{1,64}/[0-9a-f]{12}-[\w.\-]{1,90}")
NOTE = {"en": "[Attached files. Open them from these paths:]", "ro": "[Fișiere atașate. Deschide-le de la căile acestea:]"}


TOLD = {"en": "(This message has {n} characters. Its start is below; the whole text is in the attached file message.txt. "
              "Read that file completely before you act.)",
        "ro": "(Mesajul are {n} caractere. Mai jos e începutul; textul întreg e în fișierul atașat message.txt. "
              "Citește tot fișierul înainte să lucrezi.)"}


def _name(name):
    name = re.sub(r"[^\w.\-]+", "_", re.split(r"[\\/]", str(name or ""))[-1]).strip("._")
    stem, dot, ext = name.rpartition(".")
    return (f"{stem[:70]}.{ext[:12]}" if dot and stem else name[:80]) or "file"


def _clean(now):
    for f in DIR.glob("*/*"):
        try:
            if f.is_file() and now - f.stat().st_mtime > KEEP * 86400:
                f.unlink()
        except OSError:
            pass


def save(sid, name, data):
    """Keeps one file; the answer is its reference, never its path."""
    if not re.fullmatch(r"[0-9a-zA-Z-]{1,64}", sid) or not data or len(data) > MAX_FILE:
        return None
    _clean(time.time())
    ref = f"{sid}/{secrets.token_hex(6)}-{_name(name)}"
    f = DIR / ref
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(data)
    return ref


def path(ref):
    """The file of a reference, or None: nothing outside this folder can be named."""
    if not isinstance(ref, str) or not _REF.fullmatch(ref):
        return None
    f = (DIR / ref).resolve()
    return f if f.is_relative_to(DIR.resolve()) and f.is_file() else None


def add(sid, text, refs, lang="en"):
    """The message with the paths of its files, or None if one of them is not there."""
    long = len(text) > LONG
    if not refs and not long:
        return text
    refs = refs or []
    if not isinstance(refs, list) or len(refs) > MAX_FILES:
        return None
    files = [path(r) if str(r).startswith(sid + "/") else None for r in refs]
    if None in files:
        return None
    if long:
        files.insert(0, path(save(sid, "message.txt", text.encode("utf-8"))))
        text = TOLD.get(lang, TOLD["en"]).format(n=len(text)) + "\n\n" + text[:500].rstrip() + " …"
    return "\n".join(([text.strip(), ""] if text.strip() else []) + [NOTE.get(lang, NOTE["en"])] + [f"- {f}" for f in files])
