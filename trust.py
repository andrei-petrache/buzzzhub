"""Claude Code asks once, for each account, whether a folder is trusted, and starts nothing in the background before
that. It asks in a window on the computer. This lets the user answer from the phone too: the answer goes in the
account's own .claude.json, the way Claude Code's documentation describes (hasTrustDialogAccepted).

Only for a tap of the user on a paired phone (see server.py): never for an agent, a schedule or a page here.
"""
import json
import os
import shutil
import time
from pathlib import Path

WAIT = 5                                             # s: how long to wait for Claude to finish its own write
STALE = 10                                           # s: a lock older than this was left behind


def _file(home):
    return (Path(home or Path.home()) / ".claude.json").resolve()


def _same(path):
    return str(path).replace("\\", "/").rstrip("/").casefold()


def key(folder):
    """The folder Claude keeps the answer for: the repository (for a worktree: the main one), else the folder itself."""
    folder = Path(folder)
    for c in (folder, *folder.parents):
        git = c / ".git"
        if git.is_dir():
            return c
        if git.is_file():
            try:
                to = Path(git.read_text(encoding="utf-8").partition("gitdir:")[2].strip())
            except (OSError, ValueError):
                return c
            at = to if to.is_absolute() else c / to  # <main>/.git/worktrees/<name>
            if at.parent.name == "worktrees" and at.parent.parent.name == ".git" and at.is_dir():
                return at.parent.parent.parent.resolve()
            return c
    return folder


def too_wide(folder):
    """The home folder, and what holds it: Claude never keeps trust for it, and it would cover everything."""
    k, home = _same(key(folder)), _same(Path.home())
    return (home + "/").startswith(k + "/") or Path(folder).parent == Path(folder)


def known(home=None):
    """The folders trusted on this account. Raises OSError or ValueError when the file cannot be read."""
    projects = json.loads(_file(home).read_text(encoding="utf-8")).get("projects") or {}
    return {_same(k) for k, v in projects.items() if v.get("hasTrustDialogAccepted")}


def accept(folder, home=None):
    """True when the answer is saved. The rest of the file stays as it is."""
    f, k = _file(home), key(folder)
    if too_wide(folder) or not k.is_dir():
        return False
    lock, end = Path(str(f) + ".lock"), time.time() + WAIT       # the same lock Claude takes for its own writes
    while True:
        try:
            lock.mkdir()
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > STALE:
                    lock.rmdir()
                    continue
            except OSError:
                pass
        except OSError:
            return False
        if time.time() > end:
            return False
        time.sleep(0.05)
    tmp = f.with_name(f".claude.json.buzzzhub-{os.getpid()}.tmp")
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        projects = d.setdefault("projects", {})
        for name in [n for n in projects if _same(n) == _same(k)] or [k.as_posix()]:
            projects.setdefault(name, {})["hasTrustDialogAccepted"] = True
        text = json.dumps(d, ensure_ascii=False, indent=2)
        tmp.touch(mode=0o600)
        tmp.write_text(text, encoding="utf-8")
        shutil.copymode(f, tmp)
        for n in range(20):
            try:
                tmp.replace(f)
                break
            except PermissionError:                  # Windows: another program has the file open right now
                if n == 19:
                    return False
                time.sleep(0.05)
        return _same(k) in known(home)
    except (OSError, ValueError, AttributeError, TypeError):
        return False
    finally:
        tmp.unlink(missing_ok=True)
        try:
            lock.rmdir()
        except OSError:
            pass
