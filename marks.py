"""Pinned and archived agents. Archived only means out of the way: nothing is stopped, moved or deleted, and the agent
comes back by itself when it works again, needs you or has said something new."""
import json
import threading
import time
import zlib
from pathlib import Path

FILE = Path(__file__).with_name("marks.local.json")
LOCK = threading.Lock()
KEEP = 3000


def _read():
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
        return {k: {s: v for s, v in d[k].items() if isinstance(v, list) and len(v) == 2} if isinstance(d.get(k), dict) else {} for k in ("pin", "away")}
    except (OSError, ValueError, AttributeError):
        return {"pin": {}, "away": {}}


def _save(d):
    try:
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(d), encoding="utf-8")
        tmp.replace(FILE)
        return True
    except OSError:
        return False


def _said(a):
    return zlib.crc32((a.get("last_text") or "").encode("utf-8", "replace"))


def _busy(a):
    return bool(a["status"] == "working" or a.get("asks") or a.get("ask"))


def change(d, ids, what, by, now=None):
    """Marks these agents in d: (how many, how many were left because they work or wait for you)."""
    n = left = 0
    for s in ids:
        if s not in by:
            continue
        if what == "away" and _busy(by[s]):
            left += 1
            continue
        if what in ("pin", "away"):
            d[what][s] = [now or time.time(), _said(by[s])]
            if what == "away":
                d["pin"].pop(s, None)
            else:
                d["away"].pop(s, None)
        else:
            d["pin" if what == "unpin" else "away"].pop(s, None)
        n += 1
    return n, left


def show(d, agents, copied=None):
    """Puts the marks on the agents of the page. True if d changed: an agent goes on under a new id, or it came back."""
    by, changed = {a["id"]: a for a in agents}, False
    for k in ("pin", "away"):
        for s, v in list(d[k].items()):
            to = s
            for _ in range(20):
                if to in by or to not in (copied or {}):
                    break
                to = copied[to]
            if to != s:
                d[k].pop(s)
                d[k].setdefault(to, v)
                changed = True
            a = by.get(to)
            if k == "away" and a and (_busy(a) or (a.get("mtime", 0) > v[0] + 1 and _said(a) != v[1])):
                d[k].pop(to, None)
                changed = True
    for a in agents:
        a["pin"], a["away"] = a["id"] in d["pin"], a["id"] in d["away"]
    return changed


def follow(agents, copied=None):
    with LOCK:
        d = _read()
        if show(d, agents, copied):
            _save(d)


def act(req, by):
    """The agent_mark action: (ok, code, params), or None for a request that makes no sense."""
    ids, what = req.get("ids"), req.get("mark")
    if what not in ("pin", "unpin", "away", "back") or not isinstance(ids, list) or not all(isinstance(s, str) for s in ids[:500]):
        return None
    with LOCK:
        d = _read()
        n, left = change(d, ids[:500], what, by)
        for k in d:                                     # the oldest go first
            d[k] = dict(sorted(d[k].items(), key=lambda x: x[1][0])[-KEEP:])
        if n and not _save(d):
            return False, "mark_failed", {}
    return (False, "mark_busy", {"n": left}) if left and not n else (True, "mark_" + what + ("_some" if left else ""), {"n": n, "left": left})
