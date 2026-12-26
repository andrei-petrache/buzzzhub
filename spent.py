"""How many tokens each project used: per day, for as long as BuzzzHub has seen its agents.

Everything comes from the usage index (usage.py), so no tokens are used. The index forgets when its format changes and
Claude Code deletes old transcripts, so the days and the project of every agent are also kept here, in cache/spent.json:
only numbers, ids and project names.
"""
import json
import re
import threading
import time
from pathlib import Path

import signals
import usage

FILE = Path(__file__).resolve().parent / "cache" / "spent.json"
EVERY = 60                  # s: the page may ask more often
_lock = threading.RLock()
_kept = None                # {agent: {"p": project, "d": {day: [new tokens, tokens read from the cache, cost]}}}
_read = {"t": 0}
TITLES = {}                 # {agent: its name}, of those that can still be listed; not written down


def _load():
    global _kept
    if _kept is None:
        try:
            raw = json.loads(FILE.read_text(encoding="utf-8"))
            _kept = {k: v for k, v in raw["agents"].items() if isinstance(v.get("d"), dict)}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            _kept = {}
    return _kept


def _save():
    try:
        FILE.parent.mkdir(exist_ok=True)
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"v": 1, "agents": _kept}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tmp.replace(FILE)
    except OSError:
        pass


def days(s, seen):
    """{day: [new, cached, cost]} of one transcript, in local days, without the 10-minute slots already in `seen`."""
    out = {}
    for k, v in (s.get("slots") or {}).items():
        same = (k, v["tok"], v.get("out"), v.get("req"))
        if same in seen:
            continue
        seen.add(same)
        d = out.setdefault(time.strftime("%Y-%m-%d", time.localtime(int(k) * usage.SLOT)), [0, 0, 0.0])
        d[0] += v["tok"] - v.get("cr", 0)
        d[1] += v.get("cr", 0)
        d[2] += v["cost"]
    return out


def per_agent(files, parents, first=()):
    """{agent: ({day: [...]}, paths)}, its sub-agents included. An agent that moved to another account or folder leaves its
    transcript in the index under the old path too: of the same transcript only the longest one counts. One that goes on
    under another id begins with a copy of the old conversation: what both have stays with the older one (`first`: the
    agents already written down, in their order)."""
    best = {}
    for path, s in files.items():
        name = re.split(r"[\\/]", path)[-1]
        if name not in best or s["off"] > best[name][1]["off"]:
            best[name] = (path, s)
    rank, rows = {sid: n for n, sid in enumerate(first)}, []
    for path, s in best.values():
        sid = signals.owner(path)
        if sid:
            sid = parents.get(sid, sid)
            rows.append((rank.get(sid, len(rank)), min(map(int, s.get("slots") or {0: 0})), -s["off"], path, sid, s))
    out, seen = {}, set()
    for *_, path, sid, s in sorted(rows, key=lambda r: r[:4]):
        mine, paths = out.setdefault(sid, ({}, []))
        paths.append(path)
        for day, v in days(s, seen).items():
            d = mine.setdefault(day, [0, 0, 0.0])
            for i in range(3):
                d[i] += v[i]
    return out


def update(files, parents, known, guess, copied=()):
    """known: {agent: project} of the agents BuzzzHub can list; guess(sid, paths): the project of one that is gone."""
    with _lock:
        kept, before = _load(), json.dumps(_load(), sort_keys=True)
        for sid, (new, paths) in per_agent(files, parents, list(kept)).items():
            if not new or sid in copied:             # its copy has the whole conversation
                continue
            a = kept.setdefault(sid, {"p": None, "d": {}})
            for day, v in new.items():
                if sum(v[:2]) >= sum(a["d"].get(day, [0, 0])[:2]):
                    a["d"][day] = [v[0], v[1], round(v[2], 4)]
            a["p"] = known.get(sid) or a["p"] or guess(sid, paths)
        for sid in [*copied, *parents]:
            kept.pop(sid, None)
        if json.dumps(kept, sort_keys=True) != before:
            _save()


def rename(old, new):
    """A project got another name, or became part of another one."""
    with _lock:
        for a in _load().values():
            if a["p"] == old:
                a["p"] = new
        _save()


def due():
    with _lock:
        if time.time() - _read["t"] < EVERY:
            return False
        _read["t"] = time.time()
        return True


def _sum(d, since=""):
    out = [0, 0, 0.0]
    for day, v in d.items():
        if day >= since:
            for i in range(3):
                out[i] += v[i]
    return [out[0], out[1], round(out[2], 2)]


def report(project, names, other, titles, now=None, kept=None):
    """One project (its days and its biggest agents), or all of them side by side when project is None."""
    now = now or time.time()
    at = lambda back: time.strftime("%Y-%m-%d", time.localtime(now - back * 86400))
    with _lock:
        agents = [(sid, a["p"] if a["p"] in names else other, dict(a["d"])) for sid, a in (_load() if kept is None else kept).items()]
    by = {}
    for _, p, d in agents:
        mine = by.setdefault(p, {})
        for day, v in d.items():
            x = mine.setdefault(day, [0, 0, 0.0])
            for i in range(3):
                x[i] += v[i]
    since = {"today_sum": at(0), "week": at(6), "month": at(0)[:8] + "01", "total": ""}
    parts = lambda d: {k: _sum(d, s) for k, s in since.items()}
    out = {"ok": True, "today": at(0), "first": min((day for d in by.values() for day in d), default=None)}
    if project is None:
        rows = [dict(parts(d), name=p) for p, d in by.items()]
        return dict(out, projects=sorted(rows, key=lambda r: -sum(r["total"][:2])))
    mine = by.get(project, {})
    top = sorted(((sid, _sum(d)) for sid, p, d in agents if p == project), key=lambda x: -sum(x[1][:2]))
    return dict(out, first=min(mine, default=None), days={k: [v[0], v[1], round(v[2], 2)] for k, v in sorted(mine.items())},
                agents=[{"sid": sid, "title": titles.get(sid), "sum": v} for sid, v in top[:5]], n=len(top), **parts(mine))
