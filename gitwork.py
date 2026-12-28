"""What BuzzzHub changes in Git, only when the user asks for it: a separate copy (a worktree) for the agent of a task."""
import os
import re
import subprocess
import unicodedata
from pathlib import Path

import gitinfo

HOLD = ".claude/worktrees"          # where Claude Code keeps its own


def _run(folder, *args, timeout=120):
    """(ok, output). Unlike gitinfo it may write, and the repository's own hooks run, as they do in a terminal."""
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        r = subprocess.run(["git", "-c", "core.quotepath=false", "-C", str(folder), *args], capture_output=True, timeout=timeout,
                           env=env, stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        return False, "timeout"
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    return r.returncode == 0, (r.stdout + b"\n" + r.stderr).decode("utf-8", "replace").strip()


def place(folder):
    """What a separate copy of this folder would begin from: {branch, changed}, or None when it cannot have one."""
    if gitinfo.in_wsl(folder):
        return None
    top = gitinfo._top(folder)
    repo = top and gitinfo._repo(*top)
    if not repo or not repo["commits"]:                 # without a commit there is nothing to begin from
        return None
    return {"branch": repo["branch"], "changed": repo["changed"], "name": repo["name"]}


def slug(title):
    plain = "".join(c for c in unicodedata.normalize("NFKD", title.lower()) if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:40].strip("-")
    return s if s and not re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", s) else ("task-" + s).strip("-")


def make(folder, title):
    """A new worktree with its own branch, begun from the last commit of this folder: (where the agent works, the
    worktree, its branch), or (None, why, "")."""
    top = None if gitinfo.in_wsl(folder) else gitinfo._top(folder)
    if not top:
        return None, "no_repo", ""
    main = Path(top[1]).parent if os.path.basename(top[1]) == ".git" else Path(top[0])
    for n in range(1, 60):
        name = slug(title) + (f"-{n}" if n > 1 else "")
        path, branch = main / HOLD / name, "task-" + name.removeprefix("task-")
        if not path.exists() and not _run(top[0], "show-ref", "--verify", "--quiet", "refs/heads/" + branch)[0]:
            break
    else:
        return None, "name", ""
    if not _run(main, "check-ignore", "-q", f"{HOLD}/{name}")[0]:     # not a new file for the others; only on this computer
        try:
            keep = Path(top[1]) / "info" / "exclude"
            keep.parent.mkdir(exist_ok=True)
            old = keep.read_text(encoding="utf-8", errors="surrogateescape") if keep.exists() else ""
            if f"/{HOLD}/" not in old.splitlines():
                with open(keep, "a", encoding="utf-8", newline="\n") as f:
                    f.write(("" if not old or old.endswith("\n") else "\n") + f"/{HOLD}/\n")
        except OSError:
            pass
    ok, out = _run(top[0], "worktree", "add", "-b", branch, str(path), "HEAD")
    if not ok:
        undo(main, path, branch)
        return None, out[-300:], ""
    inside = os.path.relpath(os.path.realpath(folder), os.path.realpath(top[0]))      # the project may be a part of the repository
    work = path / inside if inside != "." and (path / inside).is_dir() else path
    return str(work), str(path), branch


def undo(main, path, branch):
    """Takes back a copy that nobody has used yet. Git refuses if there is something in it that is not saved."""
    if Path(path).exists():
        ok, _ = _run(main, "worktree", "remove", str(path))
        if not ok:
            return False
    return _run(main, "branch", "-d", branch)[0]
