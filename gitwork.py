"""What BuzzzHub changes in Git, only when the user asks for it: a separate copy (a worktree) for the agent of a task, a
commit, a push, a pull request, bringing a copy back and removing it.

The page sends back what it showed (the files as they were, the commit, the address). If something has changed since, nothing
is done: only what the user saw is saved or sent. Nothing is ever forced."""
import json
import os
import re
import subprocess
import threading
import unicodedata
from pathlib import Path

import gitinfo
import review

HOLD = ".claude/worktrees"          # where Claude Code keeps its own
SHOWN, LOG = 300, 50
_now, _lock = set(), threading.Lock()


def _call(program, *args, timeout=120, data=None, **more):
    """(exit code or None, output). Nothing may wait for an answer: nobody would see the question."""
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
    env.update(GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never", GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1", **more)
    give = {"stdin": subprocess.DEVNULL} if data is None else {"input": data.encode("utf-8")}
    try:
        r = subprocess.run([program, *args], capture_output=True, timeout=timeout, env=env,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), **give)
    except subprocess.TimeoutExpired:
        return None, "timeout"
    except (OSError, subprocess.SubprocessError) as e:
        return None, str(e)
    return r.returncode, _plain((r.stdout + b"\n" + r.stderr).decode("utf-8", "replace").strip())


def _run(folder, *args, timeout=120, data=None, **more):
    """(ok, output). Unlike gitinfo it may write, and the repository's own hooks run, as they do in a terminal."""
    code, out = _call("git", "-c", "core.quotepath=false", "-C", str(folder), *args, timeout=timeout, data=data, **more)
    return code == 0, out


def _plain(text):
    """Without the user name and the password that an address may hold."""
    return re.sub(r"(\w://)[^/@\s]+@", r"\1", text)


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


def _ask(folder, *args):
    return (gitinfo._git(folder, *args) or "").strip()


def _count(folder, *what):
    n = _ask(folder, "rev-list", "--count", *what)
    return int(n) if n.isdigit() else 0


def _log(folder, *what):
    rows = _ask(folder, "log", f"-{LOG}", "--format=%h%x1f%ct%x1f%s", *what).splitlines()
    return [{"id": c[0], "t": int(c[1]), "text": c[2]} for c in (r.split("\x1f", 2) for r in rows) if len(c) == 3 and c[1].isdigit()]


def _stamp(folder, path):
    """Changes when the file changes."""
    try:
        s = os.lstat(os.path.join(folder, path))
        return f"{s.st_mtime_ns:x}-{s.st_size:x}"
    except OSError:
        return ""


def _doing(folder):
    """A merge, a rebase or the like that somebody began here and has not finished."""
    at = _ask(folder, "rev-parse", "--absolute-git-dir")
    return next((w for f, w in (("MERGE_HEAD", "merge"), ("rebase-merge", "rebase"), ("rebase-apply", "rebase"),
                                ("CHERRY_PICK_HEAD", "cherry-pick"), ("REVERT_HEAD", "revert")) if at and Path(at, f).exists()), "")


def _slug(url):
    m = re.search(r"(?:^|[/@.])github\.com(?::\d+)?[:/]+([\w.-]+/[\w.-]+?)(?:\.git)?/?$", url)
    return m[1] if m else ""


def _remote(folder, branch, head):
    """Where the branch goes: always to the branch with the same name, whatever it was begun from."""
    names = _ask(folder, "remote").splitlines()
    name = _ask(folder, "config", f"branch.{branch}.remote")
    name = name if name in names else "origin" if "origin" in names else names[0] if names else ""
    if not name:
        return None
    urls = [_plain(u) for u in _ask(folder, "remote", "get-url", "--push", "--all", name).splitlines()]
    there = _ask(folder, "rev-parse", "--verify", "-q", f"refs/remotes/{name}/{branch}")
    new = ([f"{there}..{head}"] if there else [head, "--not", f"--remotes={name}"]) if head else ["--no-walk"]
    paths = _ask(folder, "log", "--format=", "--name-only", "--diff-filter=d", "-z", *new) if head else ""
    paths = {p.strip("\n") for p in paths.split("\0")} - {""}
    return {"name": name, "url": ", ".join(urls), "github": _slug(urls[0]) if len(urls) == 1 else "", "there": there,
            "behind": _count(folder, f"{head}..{there}") if there and head else 0, "ahead": _count(folder, *new) if head else 0,
            "commits": _log(folder, *new) if head else [], "files": len(paths), "secret": sorted(p for p in paths if review.secret(p))[:20]}


def _home(folder):
    """(folder, branch) of the repository's first folder, the one that is not a copy."""
    first = _ask(folder, "worktree", "list", "--porcelain").split("\n\n")[0].splitlines()
    got = dict(x.split(" ", 1) for x in first if " " in x)
    return os.path.normpath(got.get("worktree", "")), got.get("branch", "").removeprefix("refs/heads/")


def _is_copy(folder, home):
    try:
        return os.path.relpath(os.path.realpath(folder), os.path.realpath(home)).replace("\\", "/").lower().startswith(HOLD + "/")
    except ValueError:                                  # on another disk
        return False


def state(folder):
    """All that the page shows about one repository, or None. Only a folder that was listed (gitinfo.seen)."""
    common = gitinfo.seen.get(folder)
    if not common:
        return None
    if gitinfo.in_wsl(folder):
        return {"folder": folder, "wsl": True}
    repo = gitinfo._repo(folder, common)
    if not repo:
        return None
    head = _ask(folder, "rev-parse", "--verify", "-q", "HEAD")
    branch = _ask(folder, "symbolic-ref", "--short", "-q", "HEAD")
    since = "HEAD" if head else review.EMPTY
    files = review._files(folder, since) or []
    for f in files:
        f.update(hidden=review.secret(f["path"]), stamp=_stamp(folder, f["path"]))
    out = {"folder": folder, "name": repo["name"], "main": repo["main"], "branch": branch, "head": head, "doing": _doing(folder),
           "conflicts": repo["conflicts"], "files": files[:SHOWN], "total": len(files), "last": repo["commits"][:5],
           "who": re.sub(r"\s+\d+ [+-]\d+$", "", _ask(folder, "var", "GIT_AUTHOR_IDENT")), "remote": _remote(folder, branch, head) if branch else None}
    base = review._base(folder, branch)[1] or ""
    if out["remote"]:
        base = base.removeprefix(out["remote"]["name"] + "/")
    out["base"] = base if base != branch else ""
    if not repo["main"]:
        home, into = _home(folder)
        if home and into and into != branch and head:
            ahead = f"refs/heads/{into}..{head}"
            out["back"] = {"home": home, "into": into, "n": _count(folder, ahead), "commits": _log(folder, ahead), "copy": _is_copy(folder, home)}
    ids = {c["id"] for c in out["last"] + (out["remote"] or {}).get("commits", []) + out.get("back", {}).get("commits", [])}
    review._seen[("", folder)] = {"base": since, "commits": ids}
    return out


def hub(folder):
    """What GitHub says, with the user's own `gh`: who can see the repository, and the open pull request of this branch."""
    s = state(folder)
    slug = ((s or {}).get("remote") or {}).get("github")
    if not slug:
        return {"ok": True, "github": ""}
    code, out = _call("gh", "repo", "view", slug, "--json", "visibility,defaultBranchRef", timeout=20)
    if code != 0:
        return {"ok": True, "github": slug, "gh": "missing" if code is None and out != "timeout" else "failed", "err": out[-200:]}
    try:
        about = json.loads(out)
        found = json.loads(_call("gh", "pr", "list", "--repo", slug, "--head", s["branch"], "--state", "open", "--json", "number,url,title,isDraft",
                                 timeout=20)[1] or "[]")
    except ValueError:
        return {"ok": True, "github": slug, "gh": "failed", "err": ""}
    pr = next((p for p in found if re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+/pull/\d+", p.get("url", ""))), None)
    return {"ok": True, "github": slug, "gh": "ok", "seen": str(about.get("visibility") or "").lower(),
            "base": (about.get("defaultBranchRef") or {}).get("name") or "", "pr": pr}


def _failed(out):
    if re.search(r"non-fast-forward|fetch first|stale info", out):
        return False, "git_behind", {}
    if re.search(r"Authentication failed|could not read (Username|Password)|Permission denied|terminal prompts disabled|returned error: 40[13]|gh auth login|Cannot prompt", out):
        return False, "git_auth", {}
    return False, "git_failed", {"err": out[-600:] or "?"}


def _names(paths):
    return {"data": "\0".join(paths), "GIT_LITERAL_PATHSPECS": "1"}


_FROM = ("--pathspec-from-file=-", "--pathspec-file-nul")


def _commit(s, d):
    text, want = str(d.get("text") or "").strip(), d.get("files")
    if not text:
        return False, "git_no_text", {}
    if not isinstance(want, dict) or not want:
        return False, "git_no_files", {}
    if not s["who"]:
        return False, "git_who", {}
    now = {f["path"]: f for f in s["files"]}
    if any(p not in now or now[p]["stamp"] != x for p, x in want.items()):
        return False, "git_changed", {}
    if any(now[p]["s"] == "U" for p in want):
        return False, "git_doing", {"what": "merge"}
    new = [p for p in want if now[p]["s"] == "?"]
    if new:                                             # git has to know a new file before it can commit it alone
        ok, out = _run(s["folder"], "add", "-N", *_FROM, **_names(new))
        if not ok:
            return _failed(out)
    paths = [x for p in want for x in (p, now[p]["old"]) if x]
    ok, out = _run(s["folder"], "commit", "--only", "-m", text, *_FROM, timeout=300, **_names(paths))
    if not ok:
        if new:
            _run(s["folder"], "rm", "--cached", "-q", "-f", *_FROM, **_names(new))
        return _failed(out)
    return True, "git_committed", {"n": len(want), "id": _ask(s["folder"], "rev-parse", "--short", "HEAD")}


def _push(s, d):
    r = s["remote"]
    if not r:
        return False, "git_no_remote", {}
    if d.get("url") != r["url"] or d.get("there", "") != r["there"]:
        return False, "git_changed", {}
    # exactly the commit that was shown, to the branch with the same name; no tags, no submodules, never forced
    ok, out = _run(s["folder"], "push", "--no-follow-tags", "--recurse-submodules=no", r["name"], f"{s['head']}:refs/heads/{s['branch']}", timeout=300)
    if not ok:
        return _failed(out)
    if not _ask(s["folder"], "config", f"branch.{s['branch']}.merge"):
        _run(s["folder"], "branch", f"--set-upstream-to={r['name']}/{s['branch']}", s["branch"])
    return True, "git_pushed", {"n": r["ahead"], "branch": s["branch"]}


def _pull(s, d):
    r = s["remote"]
    if not r:
        return False, "git_no_remote", {}
    ok, out = _run(s["folder"], "fetch", "--no-recurse-submodules", r["name"], timeout=180)
    if not ok:
        return _failed(out)
    r = _remote(s["folder"], s["branch"], s["head"])
    if not r["behind"]:
        return True, "git_no_news", {}
    if r["ahead"]:
        return False, "git_diverged", {"n": r["behind"]}
    ok, out = _run(s["folder"], "merge", "--ff-only", r["there"])
    return (True, "git_pulled", {"n": r["behind"]}) if ok else _failed(out)


def _pr(s, d):
    r, title, base = s["remote"], str(d.get("title") or "").strip(), str(d.get("base") or "")
    if not r or not r["github"]:
        return False, "git_no_github", {}
    if r["there"] != s["head"]:
        return False, "git_push_first", {}
    if not title:
        return False, "git_no_text", {}
    if base == s["branch"] or not _ask(s["folder"], "rev-parse", "--verify", "-q", f"refs/remotes/{r['name']}/{base}"):
        return False, "git_no_base", {}
    code, out = _call("gh", "pr", "create", "--repo", r["github"], "--head", s["branch"], "--base", base, "--title=" + title, "--body-file", "-",
                      *(["--draft"] if d.get("draft") else []), timeout=60, data=str(d.get("text") or ""))
    if code is None and out != "timeout":
        return False, "git_no_gh", {}
    url = re.search(r"https://github\.com/[\w.-]+/[\w.-]+/pull/\d+", out)
    return (True, "git_pr", {"url": url[0]}) if code == 0 and url else _failed(out)


def _merge(s, d):
    b = s.get("back")
    if not b or not b["n"]:
        return False, "git_changed", {}
    home, into = b["home"], b["into"]
    if d.get("into") != into:
        return False, "git_changed", {}
    if _doing(home):
        return False, "git_doing", {"what": _doing(home)}
    code, out = _call("git", "-C", home, "merge-tree", "--write-tree", "--name-only", "--no-messages", "HEAD", s["head"])     # tried without touching a file
    if code == 1:
        return False, "git_conflict", {"files": ", ".join(out.splitlines()[1:6])}
    ok, out = _run(home, "merge", "--no-edit", "-m", f"Merge branch '{s['branch']}'", s["head"], timeout=300)
    if not ok:
        if _doing(home) == "merge":
            _run(home, "merge", "--abort")
        return _failed(out)
    return True, "git_merged", {"n": b["n"], "into": into}


def left(folder):
    """What Git ignores in a copy and would go with it: (names, whether something there leads outside the copy)."""
    names = [x for x in (gitinfo._git(folder, "ls-files", "--others", "--ignored", "--exclude-standard", "--directory", "-z") or "").split("\0") if x]
    leads = any(os.path.islink(p) or getattr(os.path, "isjunction", lambda _: False)(p) for p in (os.path.join(folder, n.rstrip("/")) for n in names))
    return names, leads


def _remove(s, d):
    b = s.get("back")
    if not b or not b["copy"]:
        return False, "git_changed", {}
    if s["total"]:
        return False, "git_unsaved", {"n": s["total"]}
    if left(s["folder"])[1]:                            # Windows could follow the link and empty the folder at its other end
        return False, "git_link", {}
    ok, out = _run(b["home"], "worktree", "remove", s["folder"])
    if not ok:
        return _failed(out)
    gitinfo.seen.pop(s["folder"], None)
    gone = _run(b["home"], "branch", "-d", s["branch"])[0]       # git keeps a branch whose commits are nowhere else
    return True, "git_removed" if gone else "git_removed_kept", {"branch": s["branch"]}


OPS = {"git_commit": _commit, "git_push": _push, "git_pull": _pull, "git_pr": _pr, "git_merge": _merge, "git_remove": _remove}


def act(d):
    """One change that the user confirmed: (ok, code, params)."""
    folder = str(d.get("folder") or "")
    common = gitinfo.seen.get(folder)
    if not common or gitinfo.in_wsl(folder):
        return False, "git_changed", {}
    with _lock:
        if common in _now:
            return False, "git_busy", {}
        _now.add(common)
    try:
        s = state(folder)
        if not s or not s["branch"] or s["head"] != d.get("head") or s["branch"] != d.get("branch"):
            return False, "git_changed", {}
        if s["doing"]:
            return False, "git_doing", {"what": s["doing"]}
        return OPS[d["op"]](s, d)
    finally:
        with _lock:
            _now.discard(common)
        with gitinfo._lock:
            gitinfo._cache.clear()
