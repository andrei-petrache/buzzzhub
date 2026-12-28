"""📁 The files of the folders where an agent works, only to look at: the list, one text, one picture.

Nothing is written. Only a folder found for that agent can be listed, only a listed file can be opened, and never one that
leads outside its folder. A file that by its name holds passwords or keys is listed, but its content is not shown."""
import os
import threading
from pathlib import Path

import attachments
import gitinfo
import review

FILES, TEXT = 8000, 400_000
SKIP = {".git", "node_modules", "__pycache__", ".venv", "venv", ".next", ".cache", "dist", "build", "target"}
_seen = {}                  # (sid, folder) -> its files: only what was listed can be opened
_lock = threading.Lock()


def _private(folder):
    """A whole disk, the user's own folder or one above it: not a project, and full of private things."""
    p = os.path.normcase(os.path.realpath(folder))
    home = os.path.normcase(os.path.realpath(Path.home()))
    return p == os.path.dirname(p) or home == p or home.startswith(p.rstrip("\\/") + os.sep)


def roots(sid, agent, repos):
    """The folders of an agent: its repositories first, else the folder where it runs."""
    out = [{"folder": r["folder"], "name": r["name"], "branch": r["branch"], "main": r["main"]} for r in repos if not _private(r["folder"])]
    cwd = gitinfo.folder(agent, agent.get("cwd"))
    if not out and cwd and not cwd.startswith("\\\\") and os.path.isdir(cwd) and not _private(cwd):
        out = [{"folder": os.path.normpath(cwd), "name": Path(cwd).name, "branch": "", "main": True}]
    with _lock:
        if len(_seen) > 60:
            _seen.clear()
        for r in out:
            _seen.setdefault((sid, r["folder"]), None)
    return out


def _walk(folder):
    out = []
    for here, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d.lower() not in SKIP)
        rel = os.path.relpath(here, folder).replace("\\", "/")
        out += [f if rel == "." else rel + "/" + f for f in files]
        if len(out) > FILES:
            break
    return out


def files(sid, folder):
    """The files of one folder (with git: without the ignored ones), or None for a folder that was not offered."""
    if (sid, folder) not in _seen:
        return None
    got = gitinfo._git(folder, "ls-files", "-co", "--exclude-standard", "-z")
    names = sorted({f for f in got.split("\0") if f and not f.endswith("/")} if got is not None else _walk(folder), key=str.lower)
    names, cut = names[:FILES], len(names) > FILES
    with _lock:
        _seen[(sid, folder)] = frozenset(names)
    return {"files": names, "cut": cut}


def place(sid, folder, path):
    """The real place of a listed file that may be shown, or None."""
    if path not in (_seen.get((sid, folder)) or ()) or review.secret(path):
        return None
    top, full = os.path.realpath(folder), os.path.realpath(os.path.join(folder, path))
    if not os.path.normcase(full).startswith(os.path.normcase(top.rstrip("\\/")) + os.sep) or review.secret(full):
        return None                                     # a link that leads outside, or to a hidden file
    return full if os.path.isfile(full) else None


def look(sid, folder, path):
    """One file for the page: {"text"} or why there is none."""
    if path in (_seen.get((sid, folder)) or ()) and review.secret(path):
        return {"hidden": True}
    full = place(sid, folder, path)
    if not full:
        return None
    try:
        size = os.path.getsize(full)
        if Path(full).suffix.lower() in attachments.PICTURES:
            return {"picture": True, "size": size}
        with open(full, "rb") as f:
            data = f.read(TEXT + 1)
    except OSError:
        return None
    if b"\0" in data[:8000]:
        return {"binary": True, "size": size}
    return {"text": data[:TEXT].decode("utf-8-sig", "replace").replace("\r\n", "\n"), "cut": len(data) > TEXT, "size": size}
