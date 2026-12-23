"""🔍 What an agent changed, for you to read before you accept it: the files, the differences and its last tests.

Read from the repositories where the agent works, with your own git: nothing is fetched, staged or changed, and no tokens
are used. "Not in main yet" means: from the point where the work left the main branch up to the files as they are now,
committed or not. Git does not know which agent wrote a line, so a file is marked as the agent's own only when its
transcript shows the change."""
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor

import gitinfo

REPOS, FILES, ROWS, WIDE = 4, 300, 2500, 600
EMPTY = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"        # git's empty tree: a repository without commits
_SAFE = ("--no-ext-diff", "--no-textconv", "--no-color")   # no program from the repository's settings
_SECRET = re.compile(r"^(\.env(?!\.(example|sample|template|dist)$)(\..+)?|\.netrc|\.npmrc|\.pypirc|id_(rsa|dsa|ecdsa|ed25519)|"
                     r"(.*[-_.])?(credentials?|secrets?)(\.(json|ya?ml|toml|txt|ini|env))?|.+\.(pem|key|pfx|p12|jks|keystore|ppk))$", re.I)
_seen = {}                  # (sid, folder) -> {"base", "commits"}: only what was listed can be opened
_lock = threading.Lock()


def secret(path):
    """A file whose content is not shown: it probably holds passwords or keys."""
    return bool(_SECRET.match(re.split(r"[\\/]", path)[-1]))


def _same(path):
    """One spelling for the same file."""
    wsl = gitinfo.in_wsl(path)
    return ("wsl", wsl[0].lower(), re.sub(r"/+", "/", wsl[1])) if wsl else os.path.normcase(os.path.normpath(path))


def _base(top, branch):
    """(commit the work started from, name of the main branch)"""
    git = gitinfo._git
    if not git(top, "rev-parse", "--verify", "-q", "HEAD"):
        return EMPTY, None
    remote = (git(top, "symbolic-ref", "--short", "-q", "refs/remotes/origin/HEAD") or "").strip()
    names = [remote] if remote else ["origin/main", "origin/master"]
    names += [n for n in ([remote.split("/", 1)[1]] if "/" in remote else ["main", "master"]) if n != branch]
    best = None
    for n in names:
        start = (git(top, "merge-base", "HEAD", n) or "").strip()
        count = (git(top, "rev-list", "--count", start + "..HEAD") or "").strip() if start else ""
        if count.isdigit() and (best is None or int(count) < best[0]):
            best = int(count), start, n
    return best[1:] if best else ("HEAD", None)


def _pairs(names, stats):
    """The files of a diff from `--name-status -z` and `--numstat -z`."""
    lines, x = {}, stats.split("\0")
    k = 0
    while k < len(x):
        m = re.match(r"\n?(-|\d+)\t(-|\d+)\t(.*)", x[k], re.S)
        k += 1
        if m:
            path = m[3]
            if not path and k + 1 < len(x):                # renamed: the old and the new name follow
                path, k = x[k + 1], k + 2
            lines[path] = [int(v) if v.isdigit() else None for v in (m[1], m[2])]
    out, x, k = [], names.split("\0"), 0
    while k + 1 < len(x):
        s, path, old = x[k].strip(), x[k + 1], None
        k += 2
        if s[:1] in ("R", "C") and k < len(x):
            old, path, k = path, x[k], k + 1
        add, gone = lines.get(path, (None, None))
        out.append({"path": path, "old": old, "s": s[:1], "add": add, "del": gone})
    return out


def _files(top, base):
    names = gitinfo._git(top, "diff", *_SAFE, "--name-status", "-z", "-M", base, "--")
    stats = gitinfo._git(top, "diff", *_SAFE, "--numstat", "-z", "-M", base, "--")
    if names is None or stats is None:
        return None
    new = (gitinfo._git(top, "ls-files", "--others", "--exclude-standard", "-z") or "").split("\0")
    return _pairs(names, stats) + [{"path": p, "old": None, "s": "?", "add": None, "del": None}
                                   for p in new if p and not p.endswith("/")]


def _commit_files(top, commit):
    show = ("show", *_SAFE, "--first-parent", "-m", "--format=", "-z", "-M")
    names, stats = (gitinfo._git(top, *show, how, commit, "--") for how in ("--name-status", "--numstat"))
    return None if names is None or stats is None else _pairs(names, stats)


def _mark(files, top, mine):
    for f in files:
        f["mine"] = _same(top + "\\" + f["path"].replace("/", "\\") if gitinfo.in_wsl(top) else os.path.join(top, f["path"])) in mine
        f["hidden"] = secret(f["path"])
    files.sort(key=lambda f: not f["mine"])
    return files[:FILES]


def _repo(sid, top, common, mine):
    st = gitinfo._repo(top, common)
    if not st:
        return None
    base, name = _base(top, st["branch"])
    files = _files(top, base)
    if files is None:
        return None
    log = "" if base == EMPTY else gitinfo._git(top, "log", "-30", "--format=%h%x1f%ct%x1f%s", base + "..HEAD") or ""
    commits = [dict(zip(("id", "t", "text"), (c[0], int(c[1]), c[2]))) for c in
               (ln.split("\x1f", 2) for ln in log.splitlines()) if len(c) == 3 and c[1].isdigit()]
    with _lock:
        if len(_seen) > 200:
            _seen.clear()
        _seen[(sid, top)] = {"base": base, "commits": {c["id"] for c in commits + st["commits"]}}
    return {"name": st["name"], "folder": top, "main": st["main"], "branch": st["branch"], "base": name, "total": len(files),
            "open": st["changed"], "files": _mark(files, top, mine), "commits": commits or st["commits"], "landed": not commits}


def look(sid, agent, edits):
    """The repositories with this agent's work, the last one it changed first. edits: {file: time}"""
    paths = sorted(edits, key=lambda f: -edits[f])
    mine = {_same(p) for p in paths}
    folders = list(dict.fromkeys(re.sub(r"[\\/][^\\/]*$", "", p) for p in paths))[:16]
    cwd = gitinfo.folder(agent, agent.get("cwd"))
    folders = gitinfo.reachable(folders + ([cwd] if cwd and cwd not in folders else []))
    with ThreadPoolExecutor(6) as pool:
        tops = list(dict.fromkeys(t for t in pool.map(gitinfo._top, folders) if t))[:REPOS]
        repos = [r for r in pool.map(lambda t: _repo(sid, *t, mine), tops) if r]
    return sorted(repos, key=lambda r: not any(f["mine"] for f in r["files"]))      # stable: the last changed stays first


def commit(sid, folder, cid, edits):
    known = _seen.get((sid, folder))
    if not known or cid not in known["commits"]:
        return None
    files = _commit_files(folder, cid)
    return None if files is None else _mark(files, folder, {_same(p) for p in edits})


def rows(patch):
    """A patch as [[kind, old line, new line, text]]: kind "@" (a new place in the file), " ", "+" or "-"."""
    out, old, new, inside = [], 0, 0, False
    for ln in patch.split("\n"):
        m = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@ ?(.*)", ln)
        if m:
            old, new, inside = int(m[1]), int(m[2]), True
            out.append(["@", old, new, m[3][:WIDE]])
        elif inside and ln[:1] in ("+", "-", " "):
            k, text = ln[0], ln[1:].rstrip("\r")
            out.append([k, None if k == "+" else old, None if k == "-" else new, text[:WIDE] + ("…" if len(text) > WIDE else "")])
            old, new = old + (k != "+"), new + (k != "-")
        if len(out) > ROWS:
            return out[:ROWS], True
    return out, False


def diff(sid, folder, path, cid=""):
    """The changed lines of one listed file, or None."""
    known = _seen.get((sid, folder))
    if not known or cid and cid not in known["commits"]:
        return None
    files = (_commit_files(folder, cid) if cid else _files(folder, known["base"])) or []
    f = next((x for x in files if x["path"] == path), None)
    if not f:
        return None
    if secret(path) or f["old"] and secret(f["old"]):
        return {"hidden": True, "rows": [], "cut": False}
    names = [":(literal)" + p for p in (f["old"], path) if p]
    if f["s"] == "?":
        patch = gitinfo._git(folder, "diff", *_SAFE, "--no-index", "--", "/dev/null", path, ok=(0, 1))
    elif cid:
        patch = gitinfo._git(folder, "show", *_SAFE, "--first-parent", "-m", "--format=", "-M", cid, "--", *names)
    else:
        patch = gitinfo._git(folder, "diff", *_SAFE, "-M", known["base"], "--", *names)
    if patch is None:
        return None
    got, cut = rows(patch)
    return {"rows": got, "cut": cut, "binary": not got and "\nBinary files " in "\n" + patch}


def tests(events):
    """The last test command and whether files were changed after it."""
    last = next((e for e in reversed(events) if e["kind"] == "test"), None)
    if not last:
        return None
    return {"t": last["t"], "text": last["text"], "ok": last["ok"], "error": last.get("error") or "",
            "changed_after": any(e["kind"] == "edit" and e["ok"] is not False and e["t"] > last["t"] for e in events)}
