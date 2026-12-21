"""✋ Answering an agent from BuzzzHub: its permission requests and its questions (AskUserQuestion).

The agents BuzzzHub starts get two hooks (settings()). When such an agent needs you, ask_hook.py hands the request
to BuzzzHub and waits; you answer from the computer or the phone, and the hook gives Claude the answer. When nobody
answers in time, or BuzzzHub is closed, the hook says nothing and Claude asks the usual way (in its terminal).
Agents open in a terminal window are left to that window: their dialog is already in front of you."""
import json
import secrets
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEY = HERE / "cache" / "ask.key"
WAIT = 25 * 60                  # s: how long an agent waits for an answer here
HOOK_TIMEOUT = WAIT + 120       # s: Claude ends the hook after this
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
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":           # the desktop app: a hook needs a console's stdin and stdout
        exe = exe.with_name("python.exe")
    cmd = f'"{exe.as_posix()}" -I "{(HERE / "ask_hook.py").as_posix()}"'
    hook = [{"type": "command", "command": cmd, "timeout": HOOK_TIMEOUT}]
    return {"PermissionRequest": [{"hooks": hook}], "PreToolUse": [{"matcher": "AskUserQuestion", "hooks": hook}]}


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


def wait(d, wait_s=WAIT):
    """Called for the hook: shows the request and returns the hook's output ({} = no answer)."""
    ev = d.get("hook_event_name")
    tool = str(d.get("tool_name") or "")
    inp = d.get("tool_input") if isinstance(d.get("tool_input"), dict) else {}
    if ev == "PreToolUse" and tool == "AskUserQuestion":
        kind, qs = "question", _questions(inp)
        if not qs:
            return {}
    elif ev == "PermissionRequest":
        kind, qs = "approval", []
    else:
        return {}
    r = {"id": secrets.token_hex(6), "sid": str(d.get("session_id") or ""), "kind": kind, "tool": tool, "t": time.time(),
         "input": {k: _short(v) for k, v in list(inp.items())[:12]} if kind == "approval" else {},
         "questions": qs, "can_always": bool(d.get("permission_suggestions")), "event": threading.Event(),
         "raw": (inp, d.get("permission_suggestions")), "answer": None}
    with _lock:
        _open[r["id"]] = r
    if on_new:
        threading.Thread(target=on_new, args=(dict(r),), daemon=True).start()
    try:
        r["event"].wait(wait_s)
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
                           if r["kind"] == "approval" else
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
            r["answer"] = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                                  "updatedInput": dict(inp, answers=answers)}}
        else:
            return {"ok": False, "error": "choice"}
        r["event"].set()
    return {"ok": True}


def snapshot():
    with _lock:
        return [{k: r[k] for k in ("id", "sid", "kind", "tool", "t", "input", "questions", "can_always")}
                for r in sorted(_open.values(), key=lambda r: r["t"])]


def pending():
    """{session id: its oldest open request}."""
    out = {}
    for r in snapshot():
        out.setdefault(r["sid"], r)
    return out
