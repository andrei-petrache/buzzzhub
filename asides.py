"""💬 Side questions: ask an agent about its work without disturbing it and without adding to its conversation.

Like /btw in Claude Code and /side in Codex. Those programs keep such a talk only on their own screen, so here BuzzzHub
asks through a copy of the conversation that is never saved (claude --fork-session --no-session-persistence, codex exec
fork --ephemeral) and keeps the question and the answer itself, in cache/asides/. The copy may not change anything: every
tool of Claude is refused by a hook, Codex runs read-only. The agent goes on working and never sees any of it.
"""
import json
import re
import subprocess
import threading
import time
import uuid
from pathlib import Path

import codex

DIR = Path(__file__).resolve().parent / "cache" / "asides"
KEEP = 30                   # per agent
MAX = 4000                  # characters of a question
WAIT = 600                  # s
TALK = 3 * 3600             # s: a question this soon after another one may lean on it ("and why?")
NO_TOOLS = {"matcher": "*", "hooks": [{"type": "command", "command": "exit 2"}]}
_lock = threading.RLock()
_all = {}                   # agent -> [{"id", "q", "a", "t", "state": running|done|failed, "end", "new", "read"}]
PROMPT = """[A side question from the user. It is not part of your task: do not continue the work, do not use any tools and do not \
change anything. Answer it once, briefly, from what is already in this conversation, in the language of the question. If the \
answer is not there, say so.]
{before}
{q}"""


def _file(sid):
    return DIR / f"{sid}.json"


def rows(sid):
    """The side questions of an agent, the oldest first."""
    with _lock:
        if sid not in _all:
            try:
                got = json.loads(_file(sid).read_text(encoding="utf-8"))
                got = [r for r in got if isinstance(r, dict) and r.get("id") and "q" in r]
            except (OSError, ValueError, TypeError):
                got = []
            for r in got:
                if r.get("state") == "running":      # BuzzzHub was closed meanwhile
                    r.update(state="failed", a="")
            _all[sid] = got
        return [dict(r) for r in _all[sid]]


def _write(sid):
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        tmp = _file(sid).with_suffix(".tmp")
        tmp.write_text(json.dumps(_all[sid], ensure_ascii=False), encoding="utf-8")
        tmp.replace(_file(sid))
    except OSError:
        pass


def shown(sid):
    """For the list of agents: how many there are, and whether one is being answered. None: none."""
    if sid not in _all and not _file(sid).exists():
        return None
    r = rows(sid)
    return {"n": len(r), "busy": r[-1]["state"] == "running"} if r else None


def forget(sid, one=None):
    with _lock:
        rows(sid)
        _all[sid] = [r for r in _all[sid] if r["state"] == "running" or one and r["id"] != one]
        _write(sid)


def prompt(q, before, now):
    near = [r for r in before if r["state"] == "done" and now - r["t"] < TALK][-4:]
    said = "".join(f"\nQ: {r['q'][:1500]}\nA: {r['a'][:3000]}\n" for r in near)
    return PROMPT.format(before="\nThe side questions before this one:\n" + said if said else "", q=q)


def start(sid, q, run):
    """run(text) -> (answer or None, why not, {"new", "read"} tokens or {}). Returns (ok, code, params)."""
    q = q.strip()
    if not q:
        return False, "btw_empty", {}
    if len(q) > MAX:
        return False, "text_long", {"n": len(q), "max": MAX}
    with _lock:
        old = rows(sid)
        if any(r["state"] == "running" for r in old):
            return False, "btw_busy", {}
        rec = {"id": uuid.uuid4().hex[:12], "q": q, "a": "", "t": time.time(), "state": "running"}
        _all[sid] = (_all[sid] + [rec])[-KEEP:]
        _write(sid)

    def work():
        try:
            text, why, tok = run(prompt(q, old, rec["t"]))
        except subprocess.TimeoutExpired:
            text, why, tok = None, "timeout", {}
        except Exception as e:                       # noqa: BLE001  whatever happened, the question must not stay open
            text, why, tok = None, str(e), {}
        with _lock:
            rec.update({"state": "done", "a": text[:20000]} if text else {"state": "failed", "a": codex.short(why, 400)}, end=time.time(), **tok)
            _write(sid)
    threading.Thread(target=work, daemon=True).start()
    return True, "", {"id": rec["id"]}


def _call(cmd, text, cwd, env):
    return subprocess.run(cmd, input=text.encode("utf-8"), capture_output=True, timeout=WAIT, cwd=cwd, env=env, creationflags=codex.NO_WIN)


def claude(exe, sid, flags, cwd, env):
    """The same model, effort and tools as the agent, so that its conversation is read from the cache."""
    def run(text):
        r = _call([exe, "-p", "--resume", sid, "--fork-session", "--no-session-persistence", "--output-format", "json",
                   "--permission-mode", "dontAsk"] + flags, text, cwd, env)
        raw = r.stdout.decode("utf-8", "replace").strip()
        try:
            d = json.loads(raw)
            u = d.get("usage") or {}
        except (ValueError, AttributeError):
            return None, raw or r.stderr.decode("utf-8", "replace"), {}
        tok = {"new": sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "output_tokens")),
               "read": u.get("cache_read_input_tokens") or 0}
        said = str(d.get("result") or "").strip()
        return (None, said, tok) if r.returncode or d.get("is_error") else (said or None, "", tok)
    return run


def codex_run(sid, flags, cwd):
    """Its token count goes over the whole thread, so it says nothing about one question and is not shown."""
    def run(text):
        codex.RELAY.mkdir(exist_ok=True)
        out = codex.RELAY / f"aside-{uuid.uuid4().hex[:12]}.md"
        try:
            r = _call([codex.exe(), "exec", "-s", "read-only", "fork", "--ephemeral", "--skip-git-repo-check", "--json", "-o", str(out)]
                      + flags + [sid, "-"], text, cwd, None)
            said = out.read_text(encoding="utf-8", errors="replace").strip() if out.exists() else ""
        finally:
            out.unlink(missing_ok=True)
        if r.returncode == 0 and said:
            return said, "", {}
        why = (r.stdout + r.stderr).decode("utf-8", "replace")
        known = re.findall(r'"message":"((?:[^"\\]|\\.)*)"', why)
        return None, known[-1] if known else why.strip()[-400:], {}
    return run
