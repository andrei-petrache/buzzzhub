"""Search in every conversation: what you wrote and what the agents answered, not the output of their tools.

The words are kept in cache/search.db, only on this computer, and brought up to date at each search: only the new end of
each transcript is read. The first search reads everything once, in the background."""
import json
import re
import sqlite3
import threading
import time
from pathlib import Path

import codex
import engines
import timeline
from usage import _ts

FILE = Path(__file__).resolve().parent / "cache" / "search.db"
SHOWN = 60
CHUNK = 32 * 1024 * 1024
_lock = threading.Lock()
_state = {"busy": False, "done": 0, "all": 0}


def _db():
    FILE.parent.mkdir(exist_ok=True)
    db = sqlite3.connect(FILE, timeout=20)
    db.execute("create table if not exists files(path text primary key, sid text, pos integer)")
    db.execute("create virtual table if not exists said using fts5(text, sid unindexed, t unindexed, me unindexed, "
               "tokenize=\"unicode61 remove_diacritics 2\")")
    return db


def _claude(ln):
    """(time, text, is it yours) of the messages in one line of a transcript."""
    if b'"type":"assistant"' in ln:
        if b'"type":"text"' not in ln:
            return
    elif b'"queued_command"' not in ln and (b'"type":"user"' not in ln or b'"tool_result"' in ln):
        return
    d = json.loads(ln)
    typ, t = d.get("type"), _ts(d.get("timestamp"))
    if not t or d.get("isSidechain") or d.get("isCompactSummary"):
        return
    if typ == "assistant":
        c = (d.get("message") or {}).get("content")
        s = "\n".join(x["text"] for x in c if isinstance(x, dict) and x.get("type") == "text" and x.get("text")) if isinstance(c, list) else ""
        if s.strip():
            yield t, s, 0
        return
    if typ == "attachment":
        q = d.get("attachment") or {}
        c = q.get("prompt") if q.get("type") == "queued_command" else None
    elif typ == "user" and (not d.get("isMeta") or b"<cross-session-message" in ln):
        c = (d.get("message") or {}).get("content")
    else:
        return
    e = timeline._user(t, c)
    if e and e.get("full"):
        yield t, e["full"], int(e["kind"] == "you" or bool(e.get("mine")))


def _codex(ln):
    if b'"item_completed"' not in ln or b'Message"' not in ln:
        return
    d = json.loads(ln)
    it, t = (d.get("payload") or {}).get("item") or {}, _ts(d.get("timestamp"))
    s = codex._content_text(it.get("content")) if it.get("type") in ("UserMessage", "AgentMessage") else ""
    if t and s:
        yield t, s, int(it["type"] == "UserMessage")


def _read(db, path, sid, read, pos):
    size = path.stat().st_size
    if size < pos:                                      # written again from the start
        db.execute("delete from said where sid=?", (sid,))
        pos = 0
    with open(path, "rb") as f:
        while pos < size:
            f.seek(pos)
            data, n = f.read(CHUNK), CHUNK
            while b"\n" not in data and len(data) == n: # one very long line, a picture for example
                more = f.read(CHUNK)
                data, n = data + more, n + CHUNK
            end = data.rfind(b"\n") + 1
            if not end:
                break                                   # its last line is still being written
            rows = []
            for ln in data[:end].split(b"\n"):
                try:
                    rows += [(s, sid, t, me) for t, s, me in read(ln)]
                except (ValueError, TypeError, AttributeError):
                    continue
            db.executemany("insert into said(text, sid, t, me) values(?,?,?,?)", rows)
            pos += end
            db.execute("insert or replace into files values(?,?,?)", (str(path), sid, pos))
            db.commit()


OTHER = "program:"


def _programs(db, known):
    """The conversations of the other programs are not kept in files that only grow: a changed one is read again whole."""
    now = {OTHER + sid: r for sid, r in engines.refs(True).items()}
    for key, (sid, _) in known.items():
        if key.startswith(OTHER) and key not in now:
            db.execute("delete from files where path=?", (key,))
            db.execute("delete from said where sid=?", (sid,))
    for key, r in now.items():
        mark = int(r["mtime"] * 1000)
        if (known.get(key) or (0, 0))[1] != mark:
            db.execute("delete from said where sid=?", (r["sid"],))
            db.executemany("insert into said(text, sid, t, me) values(?,?,?,?)",
                           [(s, r["sid"], t, me) for t, s, me in engines.said(r)])
            db.execute("insert or replace into files values(?,?,?)", (key, r["sid"], mark))
    db.commit()


def update(roots):
    """Reads what is new. One at a time; another call meanwhile returns at once."""
    if not _lock.acquire(blocking=False):
        return
    try:
        files = {str(f): (f, f.stem, _claude) for r in roots for f in r.glob("*/*.jsonl")}
        for f in codex.all_files():
            files[str(f)] = (f, f.stem[-36:], _codex)
        db = _db()
        try:
            known = {p: (sid, pos) for p, sid, pos in db.execute("select path, sid, pos from files")}
            _programs(db, known)
            for p, (sid, _) in known.items():
                if p.startswith(OTHER):
                    continue
                if p not in files:                      # deleted, or moved with its agent
                    db.execute("delete from files where path=?", (p,))
                    db.execute("delete from said where sid=?", (sid,))
                    for q, (s2, _) in known.items():    # the same conversation, still in another account: read again
                        if s2 == sid and q != p:
                            db.execute("delete from files where path=?", (q,))
            db.commit()
            known = {p: pos for p, pos in db.execute("select path, pos from files")}
            todo = []
            for p, (f, sid, read) in files.items():
                try:
                    if f.stat().st_size != known.get(p, 0):
                        todo.append((f, sid, read, known.get(p, 0)))
                except OSError:
                    continue
            _state.update(done=0, all=len(todo))
            for f, sid, read, pos in todo:
                try:
                    _read(db, f, sid, read, pos)
                except OSError:
                    pass
                _state["done"] += 1
        finally:
            db.close()
    finally:
        _state["busy"] = False
        _lock.release()


def find(text, roots, wait=1.5):
    """The newest messages with all these words (their beginnings are enough, accents do not matter)."""
    words = re.findall(r"\w+", str(text)[:200])[:8]
    if not words or max(map(len, words)) < 2:
        return {"ok": True, "hits": []}
    if not _state["busy"]:
        _state["busy"] = True
        t = threading.Thread(target=update, args=(roots,), daemon=True)
        t.start()
        t.join(wait)
    db = _db()
    try:
        rows = db.execute("select sid, t, me, snippet(said, 0, char(1), char(2), '…', 18) from said where said match ? "
                          "order by t desc limit ?", (" ".join(f'"{w}"*' for w in words), SHOWN * 2)).fetchall()
    except sqlite3.Error:
        return {"ok": False}
    finally:
        db.close()
    hits, seen = [], set()
    for sid, t, me, s in rows:
        if (sid, round(t), s) not in seen:              # one conversation kept in two accounts
            seen.add((sid, round(t), s))
            hits.append({"sid": sid, "t": t, "me": bool(me), "text": s})
    return {"ok": True, "hits": hits[:SHOWN], **({"reading": [_state["done"], _state["all"]]} if _state["busy"] else {})}
