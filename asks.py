"""✋ Answering an agent from BuzzzHub: its permission requests and its questions (AskUserQuestion).

The agents BuzzzHub starts get two hooks (settings()). When such an agent needs you, ask_hook.py hands the request
to BuzzzHub and waits; you answer from the computer or the phone, and the hook gives Claude the answer. When nobody
answers in time, or BuzzzHub is closed, the hook says nothing and Claude asks the usual way (in its terminal).
An agent open in a terminal window shows its dialog there at the same time: the first answer, there or here, counts.
For the agents you open yourself, outside BuzzzHub, install() puts the hook in Claude's own settings (your click)."""
import json
import os
import secrets
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEY = HERE / "cache" / "ask.key"
WAIT = 25 * 60                  # s: how long an agent waits for an answer here
HOOK_TIMEOUT = WAIT + 120       # s: Claude ends the hook after this
CHECK = 4                       # s: how often a request also shown in a window is checked for an answer there
QUIET = 20                      # s: a window's request is announced only when nobody answers it there by then
TEXT = 1500                     # characters of each field shown
_lock = threading.Lock()
_open = {}                      # id -> request
on_new = None                   # on_new(request): set by server.py, tells you (Windows, Telegram)


def key():
    """The secret the hook shows to prove it runs on this computer (a web page cannot read it)."""
    try:
        k = KEY.read_text(encoding="utf-8").strip()
        if len(k) >= 32:
            return k
    except OSError:
        pass
    k = secrets.token_urlsafe(32)
    KEY.parent.mkdir(exist_ok=True)
    KEY.write_text(k, encoding="utf-8")
    return k


def settings():
    """The hooks for --settings: permission requests, and questions before Claude shows them."""
    hook = [_command()]
    return {"PermissionRequest": [{"hooks": hook}], "PreToolUse": [{"matcher": "AskUserQuestion", "hooks": hook}]}


def _command(flag=""):
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":           # the desktop app: a hook needs a console's stdin and stdout
        exe = exe.with_name("python.exe")
    cmd = f'"{exe.as_posix()}" -I "{(HERE / "ask_hook.py").as_posix()}"' + flag
    return {"type": "command", "command": cmd, "timeout": HOOK_TIMEOUT}


# ---------------------------------------------------------------- the agents you open yourself in a terminal
def _read_settings(home):
    """Claude's settings.json of one account; ValueError when it is there but not readable as settings."""
    f = Path(home) / "settings.json"
    if not f.exists():
        return {}
    s = json.loads(f.read_text(encoding="utf-8-sig"))
    if not isinstance(s, dict) or not isinstance(s.get("hooks", {}), dict) \
            or not isinstance(s.get("hooks", {}).get("PermissionRequest", []), list):
        raise ValueError("settings")
    return s


def transcript(d):
    """The transcript that will hold the result: a sub-agent has its own, next to the session's."""
    p, sub = str(d.get("transcript_path") or ""), str(d.get("agent_id") or "")
    if not sub:
        return p
    sub = "".join(c for c in sub if c.isalnum() or c in "-_")
    return str(Path(p).with_suffix("") / "subagents" / f"agent-{sub}.jsonl")


def _ours(h):
    return isinstance(h, dict) and "ask_hook.py" in str(h.get("command")) and "--window" in str(h.get("command"))


def installed(home):
    try:
        return any(_ours(h) for row in _read_settings(home).get("hooks", {}).get("PermissionRequest", [])
                   if isinstance(row, dict) for h in row.get("hooks") or [])
    except (OSError, ValueError):
        return False


def install(homes, on):
    """Adds or removes our one hook in the settings.json of these accounts; nothing else in them changes.
    All are read before any is written, and the file from before the first change stays next to it."""
    try:
        todo = [(Path(h) / "settings.json", _read_settings(h)) for h in homes]
        for f, s in todo:
            before = json.dumps(s)
            hooks = dict(s.get("hooks") or {})
            rows = []
            for row in hooks.get("PermissionRequest") or []:
                if isinstance(row, dict) and any(_ours(h) for h in row.get("hooks") or []):
                    row = dict(row, hooks=[h for h in row["hooks"] if not _ours(h)])
                    if not row["hooks"]:
                        continue
                rows.append(row)
            if on:
                rows.append({"hooks": [_command(" --window")]})
            hooks["PermissionRequest"] = rows
            if not rows:
                hooks.pop("PermissionRequest")
            s["hooks"] = hooks
            if not hooks:
                s.pop("hooks")
            if json.dumps(s) == before:
                continue
            copy = f.with_name("settings.json.before-buzzzhub")
            if f.exists() and not copy.exists():
                copy.write_bytes(f.read_bytes())
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_name("settings.json.buzzzhub-tmp")
            tmp.write_text(json.dumps(s, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            os.replace(tmp, f)
    except (OSError, ValueError):
        return False
    return True


def answered(path, tool, inp, since=0):
    """Does the transcript hold a result of this tool call newer than since? Then it was answered in the window."""
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 2_000_000))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except (OSError, TypeError, ValueError):
        return False
    done = set()
    for line in reversed(lines):
        try:
            row = json.loads(line)
            c = (row.get("message") or {}).get("content")
            t = datetime.fromisoformat(str(row.get("timestamp")).replace("Z", "+00:00")).timestamp()
        except (ValueError, AttributeError):
            continue
        for x in c if isinstance(c, list) else []:
            if not isinstance(x, dict):
                continue
            if x.get("type") == "tool_result" and t >= since:
                done.add(x.get("tool_use_id"))
            elif x.get("type") == "tool_use" and x.get("name") == tool and x.get("input") == inp:
                return x.get("id") in done          # the newest call like this one
    return False


def _short(v):
    if isinstance(v, str):
        return v if len(v) <= TEXT else v[:TEXT] + " …"
    if isinstance(v, (int, float, bool)) or v is None:
        return v
    return _short(json.dumps(v, ensure_ascii=False))


def _questions(inp):
    out = []
    for q in (inp.get("questions") or [])[:4] if isinstance(inp, dict) else []:
        if isinstance(q, dict) and isinstance(q.get("question"), str):
            out.append({"question": q["question"], "header": str(q.get("header") or ""), "multi": q.get("multiSelect") is True,
                        "options": [{"label": str(o.get("label") or ""), "description": str(o.get("description") or "")}
                                    for o in (q.get("options") or []) if isinstance(o, dict)][:6]})
    return out


def wait(d, wait_s=WAIT, alive=None, gone=None, quiet=None):
    """Called for the hook: shows the request and returns the hook's output ({} = no answer).
    alive(): False once the call has its result, so it was answered somewhere else.
    quiet: seconds before you are told; without it, QUIET when alive() is given (a window shows it too).
    gone(): True when the hook itself has ended, so nobody is left to take the answer."""
    ev = d.get("hook_event_name")
    tool = str(d.get("tool_name") or "")
    inp = d.get("tool_input") if isinstance(d.get("tool_input"), dict) else {}
    if ev == "PreToolUse" and tool == "AskUserQuestion":
        kind, qs = "question", _questions(inp)
        if not qs:
            return {}
    elif ev == "PermissionRequest":
        qs = _questions(inp) if tool == "AskUserQuestion" else []      # a window asks its questions through this event
        kind = "question" if qs else "approval"
    else:
        return {}
    r = {"id": secrets.token_hex(6), "sid": str(d.get("session_id") or ""),
         "sub": str(d.get("agent_id") or ""), "kind": kind, "tool": tool, "t": time.time(),
         "event_name": ev, "window": bool(d.get("window")),
         "input": {k: _short(v) for k, v in list(inp.items())[:12]} if kind == "approval" else {},
         "questions": qs, "can_always": bool(d.get("permission_suggestions")), "event": threading.Event(),
         "raw": (inp, d.get("permission_suggestions")), "answer": None}
    with _lock:
        if any(x["sid"] == r["sid"] and x["sub"] == r["sub"] and x["window"] != r["window"] and x["raw"][0] == inp and x["tool"] == tool
               and r["t"] - x["t"] < 10 for x in _open.values()):
            return {}                               # both our hooks run in this agent: one is enough
        _open[r["id"]] = r
    try:
        told, end = False, r["t"] + wait_s
        quiet = (QUIET if alive else 0) if quiet is None else quiet
        while time.time() < end and not r["event"].is_set():
            if on_new and not told and time.time() - r["t"] >= quiet:
                told = True
                threading.Thread(target=on_new, args=(dict(r),), daemon=True).start()
            r["event"].wait(min(CHECK if alive or gone else wait_s, max(0, end - time.time())))
            if not r["event"].is_set() and (gone and gone() or alive and not alive()):
                break
    finally:
        with _lock:
            _open.pop(r["id"], None)
    return r["answer"] or {}


def answer(d):
    """{"id", "choice": allow | always | deny, "message", "answers": {question: label}} from the page."""
    with _lock:
        r = _open.get(str(d.get("id") or ""))
        if not r or r["answer"] is not None:
            return {"ok": False, "error": "gone"}
        inp, suggestions = r["raw"]
        choice = d.get("choice")
        msg = " ".join(str(d.get("message") or "").split())[:1000]
        if choice == "deny":
            why = msg or "The user said no, from BuzzzHub."
            r["answer"] = ({"hookSpecificOutput": {"hookEventName": "PermissionRequest",
                                                   "decision": {"behavior": "deny", "message": why}}}
                           if r["event_name"] == "PermissionRequest" else
                           {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                   "permissionDecisionReason": why}})
        elif r["kind"] == "approval" and choice in ("allow", "always"):
            dec = {"behavior": "allow"}
            if choice == "always" and suggestions:
                dec["updatedPermissions"] = suggestions
            r["answer"] = {"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": dec}}
        elif r["kind"] == "question" and choice == "allow":
            got = d.get("answers") if isinstance(d.get("answers"), dict) else {}
            answers = {}
            for q in r["questions"]:
                a = got.get(q["question"])
                a = ", ".join(map(str, a)) if isinstance(a, list) else str(a or "")
                if not a.strip():
                    return {"ok": False, "error": "empty"}
                answers[q["question"]] = a.strip()[:1000]
            new = dict(inp, answers=answers)
            r["answer"] = {"hookSpecificOutput": (
                {"hookEventName": "PermissionRequest", "decision": {"behavior": "allow", "updatedInput": new}}
                if r["event_name"] == "PermissionRequest" else
                {"hookEventName": "PreToolUse", "permissionDecision": "allow", "updatedInput": new})}
        else:
            return {"ok": False, "error": "choice"}
        r["event"].set()
    return {"ok": True}


def snapshot():
    with _lock:
        return [{k: r[k] for k in ("id", "sid", "sub", "kind", "tool", "t", "input", "questions", "can_always")}
                for r in sorted(_open.values(), key=lambda r: r["t"])]


def mark(agents):
    """Puts the open requests on their agents. Only an agent's own request holds it up: while one of its
    sub-agents waits for you, the agent keeps its status and "sub_asks" counts those requests."""
    own, subs = {}, {}
    for r in snapshot():
        if r["sub"]:
            subs.setdefault(r["sid"], []).append(r)
        else:
            own.setdefault(r["sid"], r)
    for a in agents:
        r, waiting = own.get(a.get("id")), subs.get(a.get("id")) or []
        if waiting:
            a["sub_asks"] = len(waiting)
            if not r and a.get("asks"):             # its window shows the dialog of a sub-agent
                r = waiting[0]
        if r:
            a.update(asks=r["kind"], ask=r["id"], status="stuck",
                     activity={"k": "asks", "kind": r["kind"], "mode": a.get("mode")})
