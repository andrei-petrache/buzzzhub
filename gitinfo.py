"""The git state of a project's folders, only read: branch, changed files, last commits. Nothing is fetched or changed."""
import os
import posixpath
import re
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

KEEP = 15                   # s: the same answer is given again
FOLDERS, REPOS = 24, 8      # looked at for one project
_cache = {}
_lock = threading.Lock()


def in_wsl(folder):
    """(distribution, Linux path) of a folder inside WSL, or None."""
    m = re.match(r"\\\\(?:wsl\.localhost|wsl\$)\\([^\\]+)(.*)", str(folder).replace("/", "\\"), re.I)
    return (m[1], m[2].replace("\\", "/") or "/") if m else None


def _running():
    """The WSL distributions that run now: looking into a stopped one would start it."""
    try:
        r = subprocess.run(["wsl.exe", "--list", "--running", "--quiet"], capture_output=True, timeout=8,
                           stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return set()
    return set(r.stdout.decode("utf-16-le", "replace").replace("\ufeff", "").lower().split())


def _git(folder, *args):
    """git's answer, or None. No locks taken (an agent may be committing) and no program started by the repo's settings.
    A repository inside WSL is read by the git installed there: from Windows it is slow and looks changed."""
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    try:
        wsl = in_wsl(folder)
        start = ["wsl.exe", "-d", wsl[0], "--exec", "env", "GIT_OPTIONAL_LOCKS=0", "GIT_TERMINAL_PROMPT=0"] if wsl else []
        r = subprocess.run([*start, "git", "-c", "core.fsmonitor=false", "-c", "core.quotepath=false", "-C",
                            wsl[1] if wsl else str(folder), *args],
                           capture_output=True, timeout=8, env=env, stdin=subprocess.DEVNULL,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def _top(folder):
    wsl = in_wsl(folder)
    if not wsl and (str(folder).startswith("\\\\") or not Path(folder).is_dir()):
        return None
    out = (_git(folder, "rev-parse", "--show-toplevel", "--git-common-dir") or "").splitlines()
    if len(out) < 2:
        return None
    if wsl:                                             # kept as Windows paths, like the folders of the agents
        base = "\\\\wsl.localhost\\" + wsl[0]
        common = out[1] if out[1].startswith("/") else posixpath.join(wsl[1], out[1])
        return tuple(base + posixpath.normpath(x).replace("/", "\\") for x in (out[0], common))
    common = Path(out[1])
    return os.path.normpath(out[0]), os.path.normcase(os.path.normpath(common if common.is_absolute() else Path(folder) / common))


def _repo(top, common):
    st = _git(top, "status", "--porcelain=v1", "-b", "-z")
    if st is None:
        return None
    parts = st.split("\0")
    head, files, skip = parts[0][3:], [], False
    for x in parts[1:]:
        if skip or not x:
            skip = False                                # the old name of a renamed file
            continue
        files.append([x[:2].strip(), x[3:]])
        skip = x[0] in "RC"
    ahead, behind = (re.search(w + r" (\d+)", head) for w in ("ahead", "behind"))
    log = _git(top, "log", "-6", "--format=%h%x1f%ct%x1f%s") or ""
    name = Path(common).parent.name if os.path.basename(common) == ".git" else Path(top).name
    return {"name": Path(top).name if os.path.normcase(str(Path(common).parent)) == os.path.normcase(top) else name,
            "folder": top, "common": common, "main": os.path.normcase(str(Path(common).parent)) == os.path.normcase(top),
            "branch": re.sub(r"^No commits yet on ", "", head.split("...")[0].split(" [")[0]),
            "upstream": "..." in head, "ahead": int(ahead[1]) if ahead else 0, "behind": int(behind[1]) if behind else 0,
            "changed": len(files), "conflicts": sum(1 for s, _ in files if "U" in s or s in ("AA", "DD")), "files": files[:40],
            "commits": [dict(zip(("id", "t", "text"), (c[0], int(c[1]), c[2]))) for c in
                        (ln.split("\x1f", 2) for ln in log.splitlines()) if len(c) == 3 and c[1].isdigit()]}


def project(agents):
    """The repositories (and worktrees) where these agents work, the most recently used first."""
    folders = {}
    for a in sorted(agents, key=lambda a: a["age"]):
        cwd = str(a.get("cwd") or "")
        if a.get("wsl"):                                # a session that runs inside WSL writes Linux paths
            cwd = "\\\\wsl.localhost\\" + a["distro"] + cwd.replace("/", "\\") if a.get("distro") and cwd.startswith("/") else ""
        if cwd:
            folders.setdefault(cwd, []).append(a["title"])
    folders = dict(list(folders.items())[:FOLDERS])
    key = tuple(folders)
    with _lock:                                         # two windows asking at once: git runs only once
        hit = _cache.get(key)
        if hit and time.time() - hit[0] < KEEP:
            return hit[1]
        if any(in_wsl(f) for f in folders):
            on = _running()
            folders = {f: n for f, n in folders.items() if not in_wsl(f) or in_wsl(f)[0].lower() in on}
        tops = {}
        with ThreadPoolExecutor(6) as pool:
            for (folder, names), top in zip(folders.items(), pool.map(_top, folders)):
                if top:
                    tops.setdefault(top, []).extend(names)
            chosen = list(tops)[:REPOS]
            repos = [dict(r, agents=tops[k][:12]) for k, r in zip(chosen, pool.map(lambda k: _repo(*k), chosen)) if r]
        _cache.clear() if len(_cache) > 50 else None
        _cache[key] = (time.time(), repos)
        return repos
