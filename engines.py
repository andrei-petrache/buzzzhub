"""Other agent programs next to Claude Code and Codex: OpenCode (any model, local ones too), Gemini CLI, Qwen Code and
GitHub Copilot CLI.

Their own conversations are read where they keep them, never written. Each program runs with its own sign-in and its own
settings; BuzzzHub knows no key. A message always goes to the program through its standard input, never on the command
line: on Windows these programs start through .cmd files, where a text could be read as a command.
"""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import codex
import repeats
import timeline
import usage
from usage import _ts

NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
RELAY = Path(__file__).resolve().parent / "relay"
NPM = "npm install -g "
ENGINES = {
    "opencode": {"name": "OpenCode", "cmd": "opencode", "install": NPM + "opencode-ai", "url": "https://opencode.ai"},
    "gemini": {"name": "Gemini CLI", "cmd": "gemini", "install": NPM + "@google/gemini-cli",
               "url": "https://github.com/google-gemini/gemini-cli"},
    "qwen": {"name": "Qwen Code", "cmd": "qwen", "install": NPM + "@qwen-code/qwen-code",
             "url": "https://github.com/QwenLM/qwen-code"},
    "copilot": {"name": "GitHub Copilot", "cmd": "copilot", "install": NPM + "@github/copilot",
                "url": "https://github.com/features/copilot/cli"},
}
_MODEL = re.compile(r"[A-Za-z0-9][\w./:@+-]{0,99}")
_ID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_NATIVE = re.compile(r"ses_[A-Za-z0-9]{4,60}")
_SPACE = uuid.UUID("8f1d5b0a-6c0e-4c55-9a53-0c3f1b7e2d10")      # OpenCode's ids are no uuids: one is made from each


def name(engine):
    return ENGINES[engine]["name"]


def model_ok(m):
    return m if isinstance(m, str) and _MODEL.fullmatch(m) else None


# ---------------------------------------------------------------- where each program keeps its conversations
def _home(engine):
    env = os.environ.get
    if engine == "opencode":
        return Path(env("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "opencode"
    if engine == "gemini":
        return Path(env("GEMINI_CLI_HOME") or Path.home()) / ".gemini"
    if engine == "copilot":
        return Path(env("COPILOT_HOME") or Path.home() / ".copilot")
    return Path.home() / ".qwen"


# ---------------------------------------------------------------- one form for every conversation
# the tools of each program, with the name Claude uses for the same work: the timeline and the rooms know those
_TOOL = {"bash": "Bash", "shell": "Bash", "run_shell_command": "Bash", "powershell": "PowerShell",
         "read": "Read", "read_file": "Read", "read_many_files": "Read", "view": "Read",
         "write": "Write", "write_file": "Write", "create": "Write",
         "edit": "Edit", "replace": "Edit", "multiedit": "Edit", "patch": "Edit", "apply_patch": "Edit",
         "str_replace_editor": "Edit",
         "grep": "Grep", "search_file_content": "Grep", "grep_search": "Grep", "rg": "Grep",
         "glob": "Glob", "list": "Glob", "list_directory": "Glob",
         "webfetch": "WebFetch", "web_fetch": "WebFetch", "websearch": "WebSearch", "web_search": "WebSearch",
         "google_web_search": "WebSearch", "task": "Agent", "agent": "Agent"}
_PATHS = ("file_path", "filePath", "absolute_path", "path", "filename")


def _input(tool, inp):
    """The arguments of a call, with the names timeline._call looks for."""
    if isinstance(inp, str):
        try:
            inp = json.loads(inp)
        except ValueError:
            inp = {"command": inp}
    inp = dict(inp) if isinstance(inp, dict) else {}
    if tool in ("Read", "Write", "Edit"):
        p = next((inp[k] for k in _PATHS if isinstance(inp.get(k), str)), None)
        if p:
            inp["file_path"] = p
    if tool in ("Grep", "Glob") and not inp.get("pattern"):
        inp["pattern"] = str(inp.get("query") or inp.get("path") or "")
    if tool in ("Bash", "PowerShell") and isinstance(inp.get("command"), list):
        inp["command"] = " ".join(map(str, inp["command"]))
    return inp


class Talk:
    """What was said and done in one conversation, in order."""

    def __init__(self, cwd=None, title=None, branch=None):
        self.cwd, self.title, self.branch = cwd, title, branch
        self.model, self.events, self.uses, self.calls = None, [], [], {}
        self.busy, self.turn_t, self.last_t, self.created = False, 0, 0, 0

    def _at(self, t):
        self.last_t = max(self.last_t, t)

    def user(self, t, text):
        e = timeline._user(t, text) if t and str(text or "").strip() else None
        if e:
            self._at(t)
            self.events.append(e)
            self.busy, self.turn_t = True, t
            self.calls.clear()

    def say(self, t, text):
        if t and str(text or "").strip():
            self._at(t)
            self.events.append(timeline._said(t, "text", text, more=1500))

    def call(self, t, cid, tool, inp):
        kind = _TOOL.get(str(tool or "?").lower(), str(tool or "?"))
        e = timeline._call(t, kind, _input(kind, inp))
        e["raw"] = hashlib.sha256(json.dumps(inp, sort_keys=True, default=str).encode()).hexdigest()[:10]
        e["path"] = e["detail"] if e["kind"] == "edit" else ""
        self._at(t)
        self.busy = True
        self.events.append(e)
        self.calls[cid] = e
        return e

    def result(self, t, cid, ok, error="", refused=False):
        e = self.calls.pop(cid, None)
        if e:
            t = t or e["t"]
            self._at(t)
            e["ok"], e["ms"] = bool(ok), max(0, int((t - e["t"]) * 1000))
            if not ok:
                e["error"] = timeline._short(error, 400)
                if refused:
                    e["refused"] = True

    def use(self, t, model, fresh, out, cached=0, written=0, think=0, cost=0):
        self.model = model or self.model
        one = {"in": max(0, int(fresh or 0)), "out": int(out or 0), "cr": int(cached or 0), "cw5": int(written or 0),
               "cw1h": 0, "think": int(think or 0), "req": 1}
        one["cost"] = float(cost or 0) or usage.cost(model, one)
        self.uses.append((t, str(model or "?"), one))

    def end(self):
        """The turn is over: the last answer is a finished one."""
        self.busy = False
        self.calls.clear()
        if self.events and self.events[-1]["kind"] == "text":
            self.events[-1]["kind"] = "done"


def _iso(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if t else None


def _agent(talk):
    """What the list of agents needs, in the same form as codex.parse()."""
    asks = [e for e in talk.events if e["kind"] == "you" or e.get("mine")]
    said = next((e for e in reversed(talk.events) if e["kind"] in ("text", "done")), None)
    text = lambda e: e.get("full") or e["text"]
    feed = []
    for e in talk.events[-40:]:
        kind = "you" if e["kind"] == "you" else "text" if e["kind"] in ("text", "done") else "tool" if e["tool"] else None
        if kind:
            feed.append({"ts": _iso(e["t"]), "kind": kind, "text": codex.short(e["text"], 220), "tool": e["tool"]})
    return {"title": talk.title, "first": codex.short(text(asks[0]), 34) if asks else None,
            "cwd": talk.cwd, "cwd_start": talk.cwd, "cwds": [(talk.cwd, 1)] if talk.cwd else [],
            "branch": talk.branch, "model": talk.model, "effort": None, "reply_t": talk.uses[-1][0] if talk.uses else 0,
            "prompts": [text(e)[:600] for e in asks[:3]],
            "last_prompt": codex.short(text(asks[-1]), 1500) if asks else None,
            "last_text": text(said)[:1500] if said else None, "last_t": talk.last_t,
            "busy": talk.busy, "open_call": bool(talk.calls) and talk.busy, "asks": None, "feed": feed[-14:],
            "files": [(re.sub(r"[\\/][^\\/]*$", "", f), 1) for f in _changed(talk)]}


def _changed(talk):
    """{file: time} of the changes that were really made, full paths."""
    out = {}
    for e in talk.events:
        if e.get("path") and e["ok"] is not False:
            p = Path(e["path"])
            out[str(p if p.is_absolute() or not talk.cwd else Path(talk.cwd) / p)] = e["t"]
    return out


def _state(talk):
    """The same counters usage.py keeps for a Claude transcript."""
    s = usage._new_state()
    for t, model, one in talk.uses:
        usage._account(s, model, one, t)
    for f, t in _changed(talk).items():
        usage._edited(s, [f], t)
    now = time.time()
    for i, e in enumerate(talk.events):
        if e["ok"] is False and not e.get("refused") and now - e["t"] < repeats.WINDOW:
            repeats._add(s, e["t"], i, e["tool"] or "?", e.get("raw", ""), e.get("error") or "")
    return s


# ---------------------------------------------------------------- reading
def _lines(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            try:
                d = json.loads(ln)
            except ValueError:
                continue                              # a line still being written
            if isinstance(d, dict):
                yield d


def _parts(content, key="text"):
    """The text of a message kept as a string or as a list of parts."""
    if isinstance(content, str):
        return content
    return "\n".join(p[key] for p in content if isinstance(p, dict) and isinstance(p.get(key), str) and not p.get("thought")) \
        if isinstance(content, list) else ""


def _read_gemini(path, cwd):
    talk, rows = Talk(cwd), {}
    if str(path).endswith(".json"):                   # versions before 2026: one document
        d = json.loads(Path(path).read_text(encoding="utf-8", errors="replace"))
        rows = {m.get("id") or i: m for i, m in enumerate(d.get("messages") or []) if isinstance(m, dict)}
    else:
        for d in _lines(path):
            if d.get("$rewindTo"):
                ids = list(rows)
                for k in ids[ids.index(d["$rewindTo"]):] if d["$rewindTo"] in rows else []:
                    del rows[k]
            elif isinstance(d.get("$set"), dict) and isinstance(d["$set"].get("messages"), list):
                rows = {m.get("id") or i: m for i, m in enumerate(d["$set"]["messages"]) if isinstance(m, dict)}
            elif d.get("id") and d.get("type"):
                rows[d["id"]] = d                     # written again with every change: the last one counts
    for m in rows.values():
        t, text = _ts(m.get("timestamp")), _parts(m.get("content"))
        if m.get("type") == "user":
            if not text.lstrip().startswith("<session_context>"):
                talk.user(t, text)
        elif m.get("type") == "gemini":
            talk.say(t, text)
            u = m.get("tokens") or {}
            if u:
                talk.use(t, m.get("model"), (u.get("input") or 0) - (u.get("cached") or 0),
                         (u.get("output") or 0) + (u.get("thoughts") or 0), u.get("cached"), think=u.get("thoughts"))
            calls = [c for c in m.get("toolCalls") or [] if isinstance(c, dict)]
            for c in calls:
                talk.call(t, c.get("id"), c.get("name"), c.get("args"))
                st = c.get("status")
                if st in ("success", "error", "cancelled"):
                    r = c.get("resultDisplay") or json.dumps(c.get("result"), ensure_ascii=False)
                    talk.result(_ts(c.get("timestamp")) or t, c.get("id"), st == "success", r if st != "success" else "",
                                st == "cancelled")
            if text.strip() and not calls:
                talk.end()
        elif m.get("type") == "error":
            talk.end()
    return talk


def _read_qwen(path, _cwd):
    talk = Talk()
    for d in _lines(path):
        t, typ = _ts(d.get("timestamp")), d.get("type")
        parts = (d.get("message") or {}).get("parts") if isinstance(d.get("message"), dict) else None
        talk.cwd = talk.cwd or d.get("cwd")
        talk.branch = d.get("gitBranch") or talk.branch
        if typ == "user" and d.get("provenance") in (None, "real_user"):
            talk.user(t, _parts(parts))
        elif typ == "assistant":
            text = _parts(parts)
            talk.say(t, text)
            u = d.get("usageMetadata") or {}
            if u:
                cached = u.get("cachedContentTokenCount") or 0
                talk.use(t, d.get("model"), (u.get("promptTokenCount") or 0) - cached,
                         (u.get("candidatesTokenCount") or 0), cached, think=u.get("thoughtsTokenCount"))
            calls = [p["functionCall"] for p in parts or [] if isinstance(p, dict) and isinstance(p.get("functionCall"), dict)]
            for c in calls:
                talk.call(t, c.get("id"), c.get("name"), c.get("args"))
            if text.strip() and not calls:
                talk.end()
        elif typ == "tool_result":
            r = d.get("toolCallResult") or {}
            for p in parts or []:
                f = p.get("functionResponse") if isinstance(p, dict) else None
                if isinstance(f, dict):
                    st = r.get("status") or "success"
                    talk.result(t, f.get("id"), st == "success", json.dumps(f.get("response"), ensure_ascii=False),
                                st == "cancelled")
    return talk


def _read_copilot(path, _cwd):
    talk = Talk()
    for d in _lines(path):
        t, typ, x = _ts(d.get("timestamp")), d.get("type"), d.get("data")
        if not isinstance(x, dict):
            continue
        if typ in ("session.start", "session.resume", "session.context_changed"):
            c = x.get("context") if isinstance(x.get("context"), dict) else x
            talk.cwd = c.get("cwd") or talk.cwd
            talk.branch = c.get("branch") or talk.branch
            talk.model = x.get("selectedModel") or talk.model
        elif typ == "session.model_change":
            talk.model = x.get("newModel") or talk.model
        elif typ == "user.message":
            talk.user(t, x.get("content"))
        elif typ == "assistant.message":
            talk.say(t, x.get("content"))
            talk.model = x.get("model") or talk.model
            if str(x.get("content") or "").strip() and not x.get("toolRequests"):
                talk.end()
        elif typ == "tool.execution_start":
            talk.call(t, x.get("toolCallId"), x.get("toolName"), x.get("arguments"))
        elif typ == "tool.execution_complete":
            r = x.get("result") or x.get("error") or {}
            talk.result(t, x.get("toolCallId"), x.get("success") is not False,
                        str(r.get("content") or r.get("message") or "") if isinstance(r, dict) else str(r))
        elif typ == "session.usage_record":
            u = x.get("usage") or {}
            cached, written = u.get("cacheReadTokens") or 0, u.get("cacheWriteTokens") or 0
            talk.use(t, u.get("model") or x.get("model") or talk.model, (u.get("inputTokens") or 0) - cached - written,
                     u.get("outputTokens"), cached, written)
        elif typ in ("abort", "session.shutdown", "session.error"):
            talk.end()
    return talk


def _opencode_db():
    """OpenCode's own database, for reading only, or None."""
    f = _home("opencode") / "opencode.db"
    if not f.is_file():
        return None
    db = sqlite3.connect(f.resolve().as_uri() + "?mode=ro", uri=True, timeout=3)
    db.row_factory = sqlite3.Row
    return db


def _read_opencode(native, _cwd):
    db = _opencode_db()
    if not db:
        return Talk()
    try:
        s = db.execute("select directory, title, time_created from session where id=?", (native,)).fetchone()
        rows = db.execute("select id, data from message where session_id=? order by time_created, id", (native,)).fetchall()
        parts = {}
        for r in db.execute("select message_id, data from part where session_id=? order by id", (native,)):
            parts.setdefault(r["message_id"], []).append(r["data"])
    finally:
        db.close()
    title = s["title"] if s else ""
    talk = Talk(s["directory"] if s else None, None if re.match(r"(New|Child) session - ", title or "") else title)
    ms = lambda v: (v or 0) / 1000
    for r in rows:
        m = json.loads(r["data"])
        t, mine = ms((m.get("time") or {}).get("created")), [json.loads(p) for p in parts.get(r["id"], [])]
        if m.get("role") == "user":
            text = "\n".join(p.get("text") or "" for p in mine if p.get("type") == "text" and not p.get("synthetic"))
            talk.user(t, _unquoted(text))
            continue
        for p in mine:
            if p.get("type") == "text":
                talk.say(ms((p.get("time") or {}).get("start")) or t, p.get("text"))
            elif p.get("type") == "tool":
                st = p.get("state") or {}
                at = st.get("time") or {}
                talk.call(ms(at.get("start")) or t, p.get("callID"), p.get("tool"), st.get("input"))
                if st.get("status") in ("completed", "error"):
                    why = str(st.get("error") or "")
                    talk.result(ms(at.get("end")), p.get("callID"), st["status"] == "completed", why,
                                "rejected permission" in why.lower())
        u, done = m.get("tokens") or {}, ms((m.get("time") or {}).get("completed"))
        if u and done:
            c = u.get("cache") or {}
            talk.use(done, "/".join(filter(None, (m.get("providerID"), m.get("modelID")))), u.get("input"), (u.get("output") or 0) + (u.get("reasoning") or 0),
                     c.get("read"), c.get("write"), u.get("reasoning"), m.get("cost"))
        no = any("rejected permission" in str((p.get("state") or {}).get("error")).lower() for p in mine)     # it stops there
        if m.get("error") or done and (no or m.get("finish") not in ("tool-calls", None)):
            talk._at(done or t)
            talk.end()
    return talk


def _unquoted(text):
    """`opencode run "a message"` keeps the message between quotes of its own."""
    s = text.strip()
    if len(s) > 1 and s[0] == s[-1] == '"':
        try:
            v = json.loads(s)
            return v if isinstance(v, str) else text
        except ValueError:
            if '"' not in s[1:-1]:
                return s[1:-1]
    return text


READ = {"gemini": _read_gemini, "qwen": _read_qwen, "copilot": _read_copilot, "opencode": _read_opencode}


# ---------------------------------------------------------------- the list of conversations
def _ref(engine, sid, src, mtime, sig, cwd=None, parent=None):
    return {"engine": engine, "sid": sid, "src": src, "mtime": mtime, "sig": sig, "cwd": cwd, "parent": parent}


def _files(engine, paths, sid_of, cwd_of=lambda f: None):
    for f in paths:
        try:
            st, sid = f.stat(), sid_of(f)
        except OSError:
            continue
        if st.st_size and sid and _ID.fullmatch(sid):
            yield _ref(engine, sid, f, st.st_mtime, (st.st_mtime, st.st_size), cwd_of(f))


_head = {}


def _gemini_id(f):
    """The id in the first line; a sub-agent's file ("kind" is not "main") is left out."""
    if f not in _head:
        with open(f, encoding="utf-8", errors="replace") as fh:
            try:
                d = json.loads(fh.read() if f.suffix == ".json" else fh.readline())
            except ValueError:
                return None
        _head[f] = d.get("sessionId") if isinstance(d, dict) and d.get("kind", "main") == "main" else None
    return _head[f]


def _list_gemini():
    root = _home("gemini")
    try:
        known = json.loads((root / "projects.json").read_text(encoding="utf-8")).get("projects") or {}
    except (OSError, ValueError, AttributeError):
        known = {}
    folder = {slug: p for p, slug in known.items() if isinstance(slug, str)}
    best = {}                                            # it can leave an almost empty second file with the same id
    for f in root.glob("tmp/*/chats/session-*.json*"):
        try:
            sid, size = _gemini_id(f), f.stat().st_size
        except OSError:
            continue
        if sid and size > best.get(sid, (-1,))[0]:
            best[sid] = (size, f)
    return _files("gemini", [f for _, f in best.values()], _gemini_id, lambda f: _real_case(folder.get(f.parent.parent.name)))


_case = {}


def _real_case(p):
    """Gemini keeps folders in small letters on Windows; the name as it is on the disk."""
    if p and os.name == "nt" and p not in _case:
        try:
            _case[p] = str(Path(p).resolve())
        except OSError:
            _case[p] = p
    return _case.get(p, p)


def _list_qwen():
    return _files("qwen", _home("qwen").glob("projects/*/chats/*.jsonl"), lambda f: f.stem)


def _list_copilot():
    return _files("copilot", _home("copilot").glob("session-state/*/events.jsonl"), lambda f: f.parent.name)


_oc = {"sig": None, "rows": []}


def _list_opencode():
    f = _home("opencode") / "opencode.db"
    sig = []
    for x in (f, f.with_name("opencode.db-wal")):
        try:
            st = x.stat()
            sig.append((str(x), st.st_mtime, st.st_size))
        except OSError:
            sig.append(None)
    if not sig[0]:
        return []
    if _oc["sig"] != sig:
        db = _opencode_db()
        try:
            last = lambda table: f"coalesce((select max(time_updated) from {table} where session_id=s.id), 0)"
            rows = db.execute(                         # the messages are only looked at in what was used lately
                f"select id, parent_id, directory, case when time_updated < ? then time_updated else "
                f"max(time_updated, {last('message')}, {last('part')}) end u from session s",
                ((time.time() - 2 * 86400) * 1000,)).fetchall()
        finally:
            db.close()
        _oc.update(sig=sig, rows=[_ref("opencode", sid_of(r["id"]), r["id"], r["u"] / 1000, r["u"], r["directory"],
                                       sid_of(r["parent_id"]) if r["parent_id"] else None) for r in rows])
    return _oc["rows"]


def sid_of(native):
    return str(uuid.uuid5(_SPACE, native))


LIST = {"gemini": _list_gemini, "qwen": _list_qwen, "copilot": _list_copilot, "opencode": _list_opencode}
_refs = {"t": 0, "v": {}}
_lock = threading.Lock()


def refs(fresh=False):
    """{session id: where it is} of every conversation of these programs."""
    with _lock:
        if fresh or time.time() - _refs["t"] > 2:
            out = {}
            for engine, find in LIST.items():
                try:
                    for r in find():
                        if r["sid"] not in out or r["mtime"] > out[r["sid"]]["mtime"]:
                            out[r["sid"]] = r
                except (OSError, sqlite3.Error, ValueError):     # one program's files must not hide the others
                    out.update({k: r for k, r in _refs["v"].items() if r["engine"] == engine})
            _refs.update(t=time.time(), v=out)
        return _refs["v"]


_talks = {}                                             # sid -> (signature, Talk, what the list needs)


def _load(r):
    got = _talks.get(r["sid"])
    if got and got[0] == r["sig"]:
        return got
    try:
        talk = READ[r["engine"]](r["src"], r["cwd"])
    except (OSError, sqlite3.Error, ValueError, TypeError, AttributeError, KeyError):
        if got:
            return got
        talk = Talk(r["cwd"])
    talk.cwd = str(Path(talk.cwd or r["cwd"])) if talk.cwd or r["cwd"] else None
    got = _talks[r["sid"]] = (r["sig"], talk, _agent(talk))
    usage.INDEX.put(f"{r['engine']}/{r['sid']}", _state(talk))
    return got


def parse(r):
    p = _load(r)[2]
    if p["busy"] and not running(r["sid"]) and r["mtime"] <= _ended.get(r["sid"], 0) + 2:
        return dict(p, busy=False, open_call=False)     # its run is over, whatever the file says
    return p


def usage_of(r, kids=(), rng=None):
    _load(r)
    own = usage.INDEX.files.get(f"{r['engine']}/{r['sid']}")
    subs = [(k["sid"], usage.INDEX.files[f"{k['engine']}/{k['sid']}"]) for k in kids if _load(k)]
    return usage.INDEX.summary(own, subs, rng) if own else None


def threads(since):
    """[(ref, [refs of its sub-agents])] of the conversations with something in them, used since then."""
    all_ = refs()
    kids = {}
    for r in all_.values():
        if r["parent"]:
            kids.setdefault(r["parent"], []).append(r)
    return [(r, kids.get(r["sid"], [])) for r in all_.values()
            if not r["parent"] and max([r["mtime"]] + [k["mtime"] for k in kids.get(r["sid"], [])]) >= since
            and _load(r)[1].events]


def subagents(kids, now):
    out = []
    for r in sorted(kids, key=lambda k: -k["mtime"])[:14]:
        p = parse(r)
        done = not p["busy"] or now - r["mtime"] > codex.BUSY_STALE
        ev = next((e for e in reversed(p["feed"]) if e["kind"] in ("tool", "text")), None)
        out.append({"id": r["sid"], "description": p["title"] or p["first"] or "sub-agent", "type": None, "done": done,
                    "mtime": r["mtime"], "age": now - r["mtime"],
                    "now": {"tool": ev["tool"], "text": ev["text"][:80]} if ev and not done else None})
    return out


def _events(sid):
    r = refs().get(sid)
    return (r, _load(r)[1].events) if r else (None, None)


_INSIDE = ("full", "raw", "path", "mine", "who")


def read_timeline(sid):
    r, ev = _events(sid)
    if not r:
        return None
    ev = timeline._tidy([dict(e) for e in ev])
    return {"events": [{k: v for k, v in e.items() if k not in _INSIDE} for e in ev[-timeline.SHOWN:]],
            "cut": len(ev) > timeline.SHOWN}


def chat(sid, sig="", more=False):
    r, ev = _events(sid)
    if not r:
        return None
    now = f"{r['sig']}-{int(more)}"
    if now == sig:
        return {"same": True}
    items = timeline._chat(timeline._tidy([dict(e) for e in ev]))
    n = timeline.CHAT_MORE if more else timeline.CHAT_SHOWN
    return {"sig": now, "items": items[-n:], "cut": len(items) > n}


def said(r):
    """[(time, text, is it yours)] for the search."""
    return [(e["t"], e["full"], int(e["kind"] == "you" or bool(e.get("mine")))) for e in _load(r)[1].events if e.get("full")]


def handoff(sid):
    """What moving.handoff() writes down for the agent that takes over."""
    r, ev = _events(sid)
    if not r:
        return None
    talk = _load(r)[1]
    text = lambda e: e.get("full") or e["text"]
    last = max((i for i, e in enumerate(ev) if e["kind"] == "you" or e.get("mine")), default=0)
    return dict(steps=[f"{e['tool']}: {e['detail'] or e['text']}"[:300] for e in ev[last:] if e["tool"]][-25:] if talk.busy else [],
                summary="", asks=[text(e) for e in ev if e["kind"] == "you" or e.get("mine")][-12:],
                replies=[text(e) for e in ev if e["kind"] in ("text", "done")][-4:], files=list(_changed(talk))[-60:])


# ---------------------------------------------------------------- the programs
_exe = {}


def exe(engine):
    """The program's path, or None. VS Code ships a "copilot" that only offers to install the real one."""
    got = _exe.get(engine)
    if not got or time.time() - got[0] > 60:
        v = shutil.which(ENGINES[engine]["cmd"])
        got = _exe[engine] = (time.time(), None if v and "copilot-shim" in v.replace("\\", "/").lower() else v)
    return got[1]


def _short_run(engine, args, timeout=40):
    try:
        r = subprocess.run([exe(engine)] + args, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL,
                           creationflags=NO_WIN)
    except (OSError, subprocess.SubprocessError, TypeError):
        return ""
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""


def _parse_models(engine, out):
    if engine == "gemini":                             # "id (Name)", then indented lines about it
        return [m[1] for m in re.finditer(r"^\s*[-*•]?\s*([a-z][\w.-]*-[\w.-]+)\s+\(", out, re.M)]
    return [ln.strip() for ln in out.splitlines() if "/" in ln and _MODEL.fullmatch(ln.strip())]


_about = {}


def about(engine):
    """Version and models, asked once an hour."""
    path, got = exe(engine), _about.get(engine)
    if not path:
        return {"version": None, "models": []}
    if not got or got["path"] != path or time.time() - got["t"] > 3600:
        v = re.search(r"\d+\.\d+[\w.+-]*", _short_run(engine, ["--version"]))
        ask = {"opencode": ["models"], "gemini": ["--list-models"]}.get(engine)
        got = _about[engine] = {"path": path, "t": time.time(), "version": v[0].rstrip(".") if v else None,
                                "models": _parse_models(engine, _short_run(engine, ask))[:300] if ask else []}
    return got


def used_models(engine):
    """Models met in this program's conversations, newest first, written as its own command wants them."""
    out = {}
    for sid, (_, talk, _p) in list(_talks.items()):
        r = _refs["v"].get(sid)
        if r and r["engine"] == engine and talk.model:
            out[talk.model] = max(out.get(talk.model, 0), r["mtime"])
    return sorted(out, key=lambda m: -out[m])


def listing(full=False):
    """The programs for the page. full: with version and models (this starts them, once an hour)."""
    ids = list(ENGINES)
    more = {}
    if full:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(len(ids)) as pool:
            more = dict(zip(ids, pool.map(about, ids)))
    count = {}
    for r in refs().values():
        if not r["parent"]:
            count[r["engine"]] = count.get(r["engine"], 0) + 1
    out = []
    for k in ids:
        x = {"id": k, "name": name(k), "found": bool(exe(k)), "sessions": count.get(k, 0)}
        if full:
            x.update(install=ENGINES[k]["install"], url=ENGINES[k]["url"], version=more[k]["version"],
                     models=list(dict.fromkeys(used_models(k) + more[k]["models"])))
        out.append(x)
    return out


def _guarded(cwd, rule="deny"):
    """OpenCode allows every command by itself. In the background nobody sees them, so there they are refused, or asked
    for in BuzzzHub (rule), unless the user has written permissions of their own."""
    conf = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "opencode"
    for d in (conf, Path(cwd)):
        for f in ("opencode.json", "opencode.jsonc"):
            try:
                if '"permission"' in (d / f).read_text(encoding="utf-8", errors="replace"):
                    return {}
            except OSError:
                continue
    return {"OPENCODE_PERMISSION": json.dumps({"bash": rule, "external_directory": rule})}


def command(engine, native=None, new=None, model=None, look=False, cwd="."):
    """(arguments, extra environment) of a run without a window; the text comes through standard input.
    native: go on with this conversation. new: the id of a new one. look: read only, for a review."""
    m = ["--model", model] if model_ok(model) else []
    if engine == "opencode":
        if look:
            env = {"OPENCODE_PERMISSION": '{"edit":"deny","bash":"deny","webfetch":"deny","task":"deny","external_directory":"deny"}'}
        else:
            env = _guarded(cwd)
        return ["run", "--format", "json"] + m + (["-s", native] if native else []), env
    if engine == "copilot":
        args = ["--output-format", "json", "--no-ask-user", "--no-auto-update"]
        args += ["--deny-tool=write", "--deny-tool=shell"] if look else ["--allow-tool=write"]
        return args + ([f"--resume={native}"] if native else [f"--session-id={new}"]) + m, {}
    mode = "plan" if look else "auto_edit" if engine == "gemini" else "auto-edit"
    return ["-o", "stream-json", "--approval-mode", mode] + m + (["--resume", native] if native else ["--session-id", new]), {}


def acp(engine, text, cwd, native=None, model=None, commands="ask", src=None):
    """(arguments, extra environment, job) of a run whose permission requests come to BuzzzHub: see acp_run.py."""
    import sys
    model = model_ok(model)
    args = {"opencode": ["acp"], "copilot": ["--acp", "--no-auto-update", "--allow-tool=write"]}.get(engine, ["--acp"])
    if model and engine != "opencode":
        args = args + ["--model", model]
    py = Path(sys.executable)
    if py.name.lower() == "pythonw.exe":                 # the desktop app: this one needs a standard input and output
        py = py.with_name("python.exe")
    job = {"args": [exe(engine)] + args, "cwd": str(cwd), "text": text, "native": native, "commands": commands,
           "space": str(_SPACE) if engine == "opencode" else None,
           "model": model if engine == "opencode" else None, "mode": {"gemini": "autoEdit", "qwen": "default"}.get(engine),
           "inside": engine == "qwen",                   # its own auto-edit writes anywhere on the disk
           "keep": str(src) if engine == "gemini" and src and str(src).endswith(".jsonl") else None}
    return [str(py), "-I", str(Path(__file__).resolve().parent / "acp_run.py")], \
        _guarded(cwd, "ask") if engine == "opencode" else {}, job


def window(engine, native=None, new=None, model=None, text=""):
    """The command for a terminal window, where the program asks for its own approvals. text only through bash."""
    m = ["--model", model] if model_ok(model) else []
    cmd = [ENGINES[engine]["cmd"]] + m
    if engine == "opencode":
        return cmd + (["--session", native] if native else []) + ([f"--prompt={text}"] if text else [])
    if engine == "copilot":
        cmd += [f"--resume={native}"] if native else [f"--session-id={new}"]
    else:
        cmd += ["--resume", native] if native else ["--session-id", new]
    return cmd + (["-i", text] if text else [])


def native_id(r):
    """The id the program itself uses, checked before it goes on a command line."""
    n = r["src"] if r["engine"] == "opencode" else r["sid"]
    return n if (_NATIVE if r["engine"] == "opencode" else _ID).fullmatch(n) else None


# ---------------------------------------------------------------- runs without a window
BG = {}                                                 # sid -> Popen
FAILED = {}                                             # sid -> why its last run ended badly
_ended = {}                                             # sid -> when its last run ended: its file may stop in mid-turn


def running(sid):
    pr = BG.get(sid)
    return bool(pr) and pr.poll() is None


def _alive(pid):
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except PermissionError:
            return True
        except OSError:
            return False
    import ctypes
    k = ctypes.WinDLL("kernel32")
    h = k.OpenProcess(0x00100000, False, pid)            # SYNCHRONIZE
    if not h:
        return False
    try:
        return k.WaitForSingleObject(h, 0) == 0x102      # WAIT_TIMEOUT: still there
    finally:
        k.CloseHandle(h)


def in_window(r):
    """Copilot leaves a lock with its process number while a conversation is open somewhere. The others tell nothing."""
    if r["engine"] != "copilot":
        return False
    pids = [m[1] for f in r["src"].parent.glob("inuse.*.lock") if (m := re.fullmatch(r"inuse\.(\d+)\.lock", f.name))]
    return any(_alive(int(p)) for p in pids)


def _why(out, code):
    """One line about a failed run, from what the program wrote."""
    best = ""
    for ln in out.strip().splitlines():
        ln = re.sub(r"\x1b\[[0-9;]*m", "", ln).strip()
        try:
            d = json.loads(ln) if ln.startswith("{") else None
        except ValueError:
            d = None
        if isinstance(d, dict):
            e = d.get("error") or (d.get("data") if d.get("type") in ("error", "session.error") else None)
            while isinstance(e, dict):
                e = e.get("message") or e.get("data") or e.get("name")
            best = str(e) if e else best
        elif ln and not re.match(r"(at |node:|Node\.js v|\^|\}|\{)", ln):
            best = ln if not best or re.search(r"error|fail|not |invalid", ln, re.I) else best
    return codex.short(best, 220) or f"exit {code}"


def start(engine, text, cwd, native=None, new=None, model=None, look=False, tag=None, commands="deny", src=None):
    """Starts the program without a window and gives it the text. Returns (Popen, file with what it writes)."""
    # Gemini's own --resume can leave an empty file behind that costs the conversation later: see Keep in acp_run.py
    if not look and (commands != "deny" or engine == "gemini" and native):
        full, more, job = acp(engine, text, cwd, native, model, commands, src)
        text = json.dumps(job)
    else:
        args, more = command(engine, native, new, model, look, cwd)
        full = [exe(engine)] + args
    RELAY.mkdir(exist_ok=True)
    env = dict(os.environ, **more, PWD=str(cwd))         # OpenCode works in the folder PWD names, not in its real one
    log = RELAY / f"{engine}-{tag or (native or new or uuid.uuid4().hex)[-12:]}.log"
    with open(log, "wb") as fh:
        pr = subprocess.Popen(full, cwd=cwd, stdin=subprocess.PIPE, stdout=fh, stderr=subprocess.STDOUT,
                              env=env, creationflags=NO_WIN, start_new_session=os.name != "nt")

    def feed():
        try:
            pr.stdin.write(text.encode("utf-8"))
            pr.stdin.close()
        except OSError:
            pass
    threading.Thread(target=feed, daemon=True).start()
    return pr, log


def _log(log):
    try:
        return log.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _follow(sid, pr, log):
    """A run that ends badly later on is told in the agent's panel, not lost."""
    def run():
        code = pr.wait()
        _ended[sid] = time.time()
        if code and BG.get(sid) is pr:
            FAILED[sid] = _why(_log(log), code)
    FAILED.pop(sid, None)
    BG[sid] = pr
    threading.Thread(target=run, daemon=True).start()


def _failed(engine, code, out, sid, text, cwd):
    if code == 55 and engine == "gemini" or "not running in a trusted" in out.lower():
        return "eng_untrusted", {"name": name(engine), "dir": cwd, "file": codex.save_unsent(sid, text)}
    return "eng_failed", {"name": name(engine), "err": _why(out, code), "file": codex.save_unsent(sid, text)}


def resume(r, text, cwd, model=None, commands="deny"):
    """A message to a conversation nobody has open. Returns (ok, code, params)."""
    sid, native = r["sid"], native_id(r)
    if not native:
        return False, "not_found", {}
    if r["engine"] == "opencode" and commands != "deny":     # over its protocol it would go back to its default model
        model = model or parse(r).get("model")
    pr, log = start(r["engine"], text, cwd, native=native, model=model, commands=commands, src=r["src"])
    before, end = r["sig"], time.time() + 8              # a start that is going to fail fails within seconds
    while time.time() < end and pr.poll() is None:
        time.sleep(0.3)
        if (refs(True).get(sid) or r)["sig"] != before:
            break
    if pr.poll():
        return (False, *_failed(r["engine"], pr.poll(), _log(log), sid, text, cwd))
    _follow(sid, pr, log)
    return True, "eng_started_msg", {"name": name(r["engine"])}


def _first_id(log):
    m = re.search(r'"sessionID":\s*"([\w-]+)"', _log(log))
    return m[1] if m and (_NATIVE.fullmatch(m[1]) or _ID.fullmatch(m[1])) else None


def begin(engine, text, cwd, model=None, look=False, commands="deny"):
    """A new conversation in the background. Returns (session id or None, code, params)."""
    if look:
        commands = "deny"
    new = None if engine == "opencode" or commands != "deny" else str(uuid.uuid4())      # else the program chooses it
    pr, log = start(engine, text, cwd, new=new, model=model, look=look, commands=commands)
    end, sid = time.time() + 40, None
    while time.time() < end:
        native = new or _first_id(log)
        if native:
            sid = sid_of(native) if engine == "opencode" else native
            if sid in refs(True):
                break
        if pr.poll() is not None:
            break
        time.sleep(0.4)
    if pr.poll():
        return (None, *_failed(engine, pr.poll(), _log(log), sid or "new-chat", text, cwd))
    if not sid:
        _kill(pr)
        return None, "eng_failed", {"name": name(engine), "err": "no answer", "file": codex.save_unsent("new-chat", text)}
    _follow(sid, pr, log)
    return sid, "agent_bg", {}


def _kill(pr):
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pr.pid), "/T", "/F"], capture_output=True, timeout=20, creationflags=NO_WIN)
        else:
            import signal
            os.killpg(pr.pid, signal.SIGTERM)
    except (OSError, subprocess.SubprocessError):
        pass


def stop(sid):
    pr = BG.get(sid)
    if not pr or pr.poll() is not None:
        return False
    BG.pop(sid, None)                                   # stopped on purpose: not a failure
    _kill(pr)
    return True


def ask(engine, text, cwd, model=None, timeout=1800):
    """One read-only question, for a review. Returns (answer or None, why not, the id of the conversation it made)."""
    new = None if engine == "opencode" else str(uuid.uuid4())
    pr, log = start(engine, text, cwd, new=new, model=model, look=True, tag="review-" + uuid.uuid4().hex[:8])
    try:
        code = pr.wait(timeout)
    except subprocess.TimeoutExpired:
        _kill(pr)
        code = "timeout"
    out = _log(log)
    native = new or _first_id(log)
    sid = (new or sid_of(native)) if native else None
    log.unlink(missing_ok=True)
    if code:
        return None, ("not_trusted" if code == 55 and engine == "gemini" else _why(out, code)), sid
    r = refs(True).get(sid)
    last = next((e for e in reversed(_load(r)[1].events) if e["kind"] in ("text", "done")), None) if r else None
    return (last.get("full") or last["text"], "", sid) if last else (None, "no answer", sid)
