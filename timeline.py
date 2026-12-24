"""What one agent really did, in order, read from its own transcript when you ask for it.

Every event here was written down by Claude Code or Codex; nothing is guessed. The two things worked out by rules are the
label of a command ("test", "git"), from its text, and "ok"/"error", from what the tool answered. No tokens are used.
"""
import json
import re
from pathlib import Path

import codex
from usage import _ts

TAIL = 48 * 1024 * 1024     # bytes read from the end: enough for a day of work, still well under a second
SHOWN = 600
CHAT_TAIL = 3 * 1024 * 1024  # a chat is asked for every few seconds: the last part is enough, unless you want more
CHAT_SHOWN, CHAT_MORE = 80, 500
LONG = 20_000               # characters of one message in the chat
_TEST = re.compile(r"\b(pytest|unittest|vitest|jest|playwright test|(?:npm|pnpm|yarn|bun)(?: run)? (?:test|e2e)\S*|"
                   r"(?:cargo|go|dotnet|mvn|gradlew?) test|phpunit|rspec|ctest)\b")
_GIT = re.compile(r"\bgit\b[^|;&\n]*?\s(commit|push|merge|rebase|tag|revert|cherry-pick)\b|\bgh (pr|release) "
                  r"(?:create|merge|review|edit|upload)\b")
_READ = ("Read", "Grep", "Glob", "NotebookRead", "ToolSearch")
_EDIT = ("Edit", "Write", "NotebookEdit")
_MSG = ("SendMessage", "mcp__buzzzhub__send_to_agent")
_SENT, MAX_SENT = "SendUserFile", 30             # the tool an agent shows you files with
_FROM = re.compile(r'from-name="([^"]+)"')
_BRIDGE = re.compile(r"\[message from (.+?), via the BuzzzHub bridge")
_CROSS = re.compile(r"<cross-session-message[^>]*>(.*?)</cross-session-message>", re.S)
_NOTE = re.compile(r"<summary>(.*?)</summary>", re.S)
_SIGNED = re.compile(r"^\[(?:from|de la) [^\]]{1,80}?, (?:via|prin) BuzzzHub\.[^\]]*\]\s*")   # server.SIGNATURE
_SLASH = re.compile(r"<command-name>(.*?)</command-name>")


def command_kind(cmd):
    cmd = str(cmd or "")
    return "test" if _TEST.search(cmd) else "git" if _GIT.search(cmd) else "cmd"


def _short(s, n):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[:n - 1] + "…"


def _name(p):
    return re.split(r"[\\/]", str(p or ""))[-1]


def _tail(path, tail=TAIL):
    """(lines, was the beginning left out)"""
    with open(path, "rb") as f:
        size = f.seek(0, 2)
        f.seek(max(0, size - tail))
        if size > tail:
            f.readline()
        return f.read().split(b"\n"), size > tail


def _rows(lines, *needs):
    """The lines that hold one of these words, parsed. Broken or half-written ones are left out."""
    for ln in lines:
        if any(w in ln for w in needs):
            try:
                d = json.loads(ln)
            except ValueError:
                continue
            if isinstance(d, dict):
                yield d


def _event(t, kind, text, tool=None, detail="", ok=None):
    return {"t": t, "kind": kind, "text": text, "tool": tool, "detail": detail, "ok": ok, "ms": None, "n": 1}


def _said(t, kind, text, shown=None, limit=240, more=600, **extra):
    """Something written by someone: short for the timeline, whole ("full") for the chat."""
    text = str(text).strip()
    return dict(_event(t, kind, _short(shown or text, limit), None, _short(text, more)),
                full=text if len(text) <= LONG else text[:LONG] + "…", **extra)


def _call(t, name, inp):
    """The event of one tool call."""
    inp = inp if isinstance(inp, dict) else {}
    if name in ("Bash", "PowerShell"):
        cmd = str(inp.get("command") or "")
        return _event(t, command_kind(cmd), _short(inp.get("description") or cmd, 160), name, _short(cmd, 600))
    if name in _EDIT:
        p = inp.get("file_path") or inp.get("notebook_path")
        return _event(t, "edit", _name(p), name, str(p or ""))
    if name in _READ:
        p = inp.get("file_path")
        return _event(t, "read", _name(p) if p else _short(inp.get("pattern") or inp.get("query"), 100), name, str(p or ""))
    if name in ("Agent", "Task"):
        return _event(t, "sub", _short(inp.get("description"), 160), name, _short(inp.get("prompt"), 600))
    if name in _MSG:
        body = inp.get("message") or inp.get("text")
        return _event(t, "out", "→ " + _short(inp.get("to") or inp.get("agent"), 60) + ": "
                      + _short(inp.get("summary") or body, 160), name, _short(body, 600))
    if name == _SENT:
        files = _files(inp)
        return _event(t, "tool", _short(", ".join(_name(f) for f in files), 160), name) | {
            "files": files, "caption": _short(inp.get("caption"), 1000)}
    text = next((v for v in inp.values() if isinstance(v, str) and v), "")
    return _event(t, "tool", _short(text, 120), name.split("__")[-1])


def _files(inp):
    f = inp.get("files") if isinstance(inp, dict) else None
    return [x for x in ([f] if isinstance(f, str) else f if isinstance(f, list) else []) if isinstance(x, str) and x][:MAX_SENT]


def _place(p, cwd):
    """Where a file the agent named is, or None. Never a network address: only asking for it would sign you in there."""
    if not p or "\0" in p or p.replace("\\", "/").startswith("//"):
        return None
    f = Path(p) if Path(p).is_absolute() else Path(cwd) / p if cwd and Path(cwd).is_absolute() else None
    return None if f is None or str(f).replace("\\", "/").startswith("//") else f


def _user(t, content):
    """The event of something that came to the agent: from you, from another agent, or a sub-agent's end."""
    if isinstance(content, list):
        content = " ".join(c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text")
    s = str(content or "").strip()
    m = _CROSS.search(s)
    if m or s.startswith("[message from "):
        body = (m[1] if m else s).strip()
        who = _BRIDGE.search(body) or (_FROM.search(s) if m else None)
        text = re.sub(r"^\[message from [^\]]*\]\s*", "", body)
        who, mine = who[1] if who else "?", _SIGNED.sub("", text)
        if mine != text:                                # you, writing from BuzzzHub
            return _said(t, "in", mine, "BuzzzHub: " + mine, mine=True)
        return _said(t, "in", text, who + ": " + text, who=who)
    if s.startswith("<task-notification"):
        m = _NOTE.search(s)
        return _event(t, "sub", _short(m[1], 200)) if m else None
    m = _SLASH.search(s) if s.startswith("<command-") else None
    if m:
        return _event(t, "you", m[1])
    s = re.sub(r"</?pasted_content[^>]*>", " ", s).strip()
    if not s or s.startswith("<"):
        return None
    return _said(t, "you", s)


def claude(path, tail=TAIL):
    lines, cut = _tail(path, tail)
    out, calls = [], {}
    for d in _rows(lines, b'"type":"assistant"', b'"type":"user"', b'"type":"system"', b'"queued_command"'):
        typ, t = d.get("type"), _ts(d.get("timestamp"))
        if d.get("isSidechain") or not t or typ not in ("assistant", "user", "system", "attachment"):
            continue
        if not out and not cut:
            out.append(_event(t, "start", ""))
        if typ == "system" and d.get("subtype") == "compact_boundary":
            m = d.get("compactMetadata") or {}
            out.append(_event(t, "compact", "", None, "", None) | {"pre": m.get("preTokens"), "post": m.get("postTokens")})
        if typ == "attachment":                         # written while it was working: read between two steps
            q = d.get("attachment") or {}
            e = _user(t, q.get("prompt")) if q.get("type") == "queued_command" else None
            if e:
                out.append(e)
            continue
        msg = d.get("message") or {}
        content = msg.get("content")
        if typ == "assistant":
            for c in content if isinstance(content, list) else []:
                if not isinstance(c, dict):
                    continue
                if c.get("type") == "text" and str(c.get("text") or "").strip():
                    last = _said(t, "text", c["text"], more=1500)
                    out.append(last)
                    if msg.get("stop_reason") == "end_turn":
                        last["kind"] = "done"
                elif c.get("type") == "tool_use":
                    e = calls[c.get("id")] = _call(t, str(c.get("name") or "?"), c.get("input"))
                    if c.get("name") == "AskUserQuestion":
                        e["questions"] = [str(q.get("question") or "") for q in (c.get("input") or {}).get("questions") or []
                                          if isinstance(q, dict)]
                    if "files" in e:
                        e.update(id=str(c.get("id") or ""), cwd=str(d.get("cwd") or ""))
                    out.append(e)
        elif typ == "user" and not d.get("isCompactSummary"):
            results = [c for c in content if isinstance(c, dict) and c.get("type") == "tool_result"] \
                if isinstance(content, list) else []
            for c in results:
                e = calls.pop(c.get("tool_use_id"), None)
                if e:
                    e["ms"] = max(0, int((t - e["t"]) * 1000))
                    e["ok"] = c.get("is_error") is not True
                    if "questions" in e:
                        r = d.get("toolUseResult")
                        r = r.get("answers") if isinstance(r, dict) else None
                        e["answers"] = {str(k): v if isinstance(v, str) else ", ".join(map(str, v)) if isinstance(v, list)
                                        else str(v) for k, v in r.items()} if isinstance(r, dict) else {}
                    if not e["ok"]:
                        r = c.get("content")
                        r = " ".join(str(x.get("text") or "") for x in r if isinstance(x, dict)) if isinstance(r, list) else r
                        e["error"] = _short(r, 400)
                        if str(r).lower().startswith("the user doesn't want to"):
                            e["refused"] = True         # you said no: not a mistake of the agent
            if not results and (not d.get("isMeta") or "<cross-session-message" in str(content)):
                e = _user(t, content)
                if e:
                    out.append(e)
    return _tidy(out), cut


def codex_thread(path, tail=TAIL):
    lines, cut = _tail(path, tail)
    out = []
    for d in _rows(lines, b'"event_msg"', b'"session_meta"'):
        p, t = d.get("payload") or {}, _ts(d.get("timestamp"))
        if not isinstance(p, dict) or not t:
            continue
        if d.get("type") == "session_meta":
            out.append(_event(t, "start", ""))
        elif p.get("type") == "task_complete" and p.get("last_agent_message"):
            s = codex.fix_text(p["last_agent_message"])
            if out and out[-1]["kind"] == "text":
                out.pop()                               # the same text, as the item before
            out.append(_said(t, "done", s, more=1500))
        elif "approval" in str(p.get("type")) and "request" in str(p.get("type")):
            out.append(_event(t, "ask", _short(p.get("reason") or p.get("command"), 200)))
        elif p.get("type") == "item_completed":
            it = p.get("item") or {}
            kind, text = it.get("type"), codex._item_text(it)
            if kind == "UserMessage":
                e = _user(t, codex._content_text(it.get("content")))
            elif kind == "AgentMessage":
                s = codex._content_text(it.get("content"))
                e = _said(t, "text", s, more=1500) if s else None
            elif kind == "CommandExecution":
                e = _event(t, command_kind(text), text, "Bash", text, it.get("status") != "failed")
            elif kind == "FileChange":
                files = list(it.get("changes") or {})
                e = _event(t, "edit", text, "Edit", "\n".join(files[:12]), it.get("status") != "failed")
            elif kind == "SubAgentActivity":
                e = _event(t, "sub", text, "Agent")
            elif kind in codex.ITEM_TOOL:
                e = _event(t, "read" if kind == "ImageView" else "tool", text, codex.ITEM_TOOL[kind], "",
                           it.get("status") != "failed")
            else:
                e = None
            if e:
                if e["ok"] is False:
                    e["error"] = _short(it.get("aggregated_output") or it.get("error"), 400)
                out.append(e)
    return _tidy(out), cut


def _tidy(events):
    """Reads in a row, and edits of one file in a row, become one line with a count."""
    out = []
    for e in events:
        p = out[-1] if out else None
        if p and e["ok"] is not False and p["ok"] is not False and e["kind"] == p["kind"] and (
                e["kind"] == "read" or e["kind"] == "edit" and e["detail"] == p["detail"]):
            p.update(n=p["n"] + 1, text=e["text"], detail=e["detail"], last=e["t"])
            continue
        out.append(e)
    return out


def read(path, engine="claude"):
    events, cut = (codex_thread if engine == "codex" else claude)(path)
    return {"events": [{k: v for k, v in e.items() if k not in ("full", "files", "caption", "cwd", "id")} for e in events[-SHOWN:]],
            "cut": cut or len(events) > SHOWN}


def _shown(e):
    """The files an agent sent you, for the page: names, never paths. "v" changes when the file does."""
    out = []
    for p in e["files"]:
        f = _place(p, e.get("cwd"))
        try:
            s = f.stat() if f and f.is_file() else None
        except (OSError, ValueError):
            s = None
        out.append({"name": _name(p), "size": s.st_size, "v": int(s.st_mtime)} if s else {"name": _name(p), "gone": True})
    return out


def sent(path, call, n):
    """The n-th file of one "send this to the user" call in this transcript, or None. The page gives only the call's id
    and a number, so nothing can be asked for that the agent did not send you itself."""
    if not re.fullmatch(r"[\w-]{6,100}", call) or not 0 <= n < MAX_SENT:
        return None
    found, word = None, call.encode()
    for d in _rows(_tail(path)[0], word):
        content = (d.get("message") or {}).get("content")
        if d.get("isSidechain"):
            continue
        for c in content if isinstance(content, list) else []:
            if not isinstance(c, dict):
                continue
            if d.get("type") == "assistant" and c.get("type") == "tool_use" and c.get("id") == call and c.get("name") == _SENT:
                files = _files(c.get("input"))
                found = _place(files[n], str(d.get("cwd") or "")) if n < len(files) else None
            elif d.get("type") == "user" and c.get("type") == "tool_result" and c.get("tool_use_id") == call:
                try:
                    return found if found and c.get("is_error") is not True and found.is_file() else None
                except (OSError, ValueError):
                    return None
    return None                                         # not answered yet: it was not sent


def _chat(events):
    """The same events as a conversation: whole messages, and the steps between them folded together."""
    out = []
    for e in events:
        k, t = e["kind"], e["t"]
        if k == "you" or e.get("mine"):
            out.append({"k": "me", "t": t, "text": e.get("full") or e["text"]})
        elif k == "in":
            out.append({"k": "other", "t": t, "who": e.get("who") or "?", "text": e.get("full") or e["text"]})
        elif k in ("text", "done"):
            out.append({"k": "agent", "t": t, "text": e.get("full") or e["text"]})
        elif e.get("questions"):
            out.append({"k": "ask", "t": t, "questions": e["questions"], "answers": e.get("answers"), "refused": bool(e.get("refused"))})
        elif e.get("files") and e["ok"]:
            out.append({"k": "files", "t": t, "id": e["id"], "text": e["caption"], "files": _shown(e)})
        elif k == "compact":
            out.append({"k": "compact", "t": t})
        elif k != "start":
            if not out or out[-1]["k"] != "steps":
                out.append({"k": "steps", "t": t, "steps": []})
            out[-1]["steps"].append({x: e.get(x) for x in ("t", "kind", "text", "tool", "detail", "ok", "ms", "n", "error", "refused")
                                     if e.get(x) not in (None, "")})
    return out


def chat(path, engine="claude", more=False):
    read_ = codex_thread if engine == "codex" else claude
    events, cut = read_(path, TAIL if more else CHAT_TAIL)
    items = _chat(events)
    if cut and not more and len(items) < 30:            # big pictures or outputs filled the end of the file
        events, cut = read_(path)
        items = _chat(events)
    n = CHAT_MORE if more else CHAT_SHOWN
    return {"items": items[-n:], "cut": len(items) > n or cut and not more}
