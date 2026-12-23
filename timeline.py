"""What one agent really did, in order, read from its own transcript when you ask for it.

Every event here was written down by Claude Code or Codex; nothing is guessed. The two things worked out by rules are the
label of a command ("test", "git"), from its text, and "ok"/"error", from what the tool answered. No tokens are used.
"""
import json
import re

import codex
from usage import _ts

TAIL = 48 * 1024 * 1024     # bytes read from the end: enough for a day of work, still well under a second
SHOWN = 600
_TEST = re.compile(r"\b(pytest|unittest|vitest|jest|playwright test|(?:npm|pnpm|yarn|bun)(?: run)? (?:test|e2e)\S*|"
                   r"(?:cargo|go|dotnet|mvn|gradlew?) test|phpunit|rspec|ctest)\b")
_GIT = re.compile(r"\bgit\b[^|;&\n]*?\s(commit|push|merge|rebase|tag|revert|cherry-pick)\b|\bgh (pr|release) "
                  r"(?:create|merge|review|edit|upload)\b")
_READ = ("Read", "Grep", "Glob", "NotebookRead", "ToolSearch")
_EDIT = ("Edit", "Write", "NotebookEdit")
_MSG = ("SendMessage", "mcp__buzzzhub__send_to_agent")
_FROM = re.compile(r'from-name="([^"]+)"')
_BRIDGE = re.compile(r"\[message from (.+?), via the BuzzzHub bridge")
_CROSS = re.compile(r"<cross-session-message[^>]*>(.*?)</cross-session-message>", re.S)
_NOTE = re.compile(r"<summary>(.*?)</summary>", re.S)
_SLASH = re.compile(r"<command-name>(.*?)</command-name>")


def command_kind(cmd):
    cmd = str(cmd or "")
    return "test" if _TEST.search(cmd) else "git" if _GIT.search(cmd) else "cmd"


def _short(s, n):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[:n - 1] + "…"


def _name(p):
    return re.split(r"[\\/]", str(p or ""))[-1]


def _tail(path):
    """(lines, was the beginning left out)"""
    with open(path, "rb") as f:
        size = f.seek(0, 2)
        f.seek(max(0, size - TAIL))
        if size > TAIL:
            f.readline()
        return f.read().split(b"\n"), size > TAIL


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
    text = next((v for v in inp.values() if isinstance(v, str) and v), "")
    return _event(t, "tool", _short(text, 120), name.split("__")[-1])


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
        return _event(t, "in", (who[1] if who else "?") + ": " + _short(text, 200), None, _short(text, 600))
    if s.startswith("<task-notification"):
        m = _NOTE.search(s)
        return _event(t, "sub", _short(m[1], 200)) if m else None
    m = _SLASH.search(s) if s.startswith("<command-") else None
    if m:
        return _event(t, "you", m[1])
    s = re.sub(r"</?pasted_content[^>]*>", " ", s).strip()
    if not s or s.startswith("<"):
        return None
    return _event(t, "you", _short(s, 240), None, _short(s, 600))


def claude(path):
    lines, cut = _tail(path)
    out, calls = [], {}
    for d in _rows(lines, b'"type":"assistant"', b'"type":"user"', b'"type":"system"'):
        typ, t = d.get("type"), _ts(d.get("timestamp"))
        if d.get("isSidechain") or not t or typ not in ("assistant", "user", "system"):
            continue
        if not out and not cut:
            out.append(_event(t, "start", ""))
        if typ == "system" and d.get("subtype") == "compact_boundary":
            m = d.get("compactMetadata") or {}
            out.append(_event(t, "compact", "", None, "", None) | {"pre": m.get("preTokens"), "post": m.get("postTokens")})
        msg = d.get("message") or {}
        content = msg.get("content")
        if typ == "assistant":
            for c in content if isinstance(content, list) else []:
                if not isinstance(c, dict):
                    continue
                if c.get("type") == "text" and str(c.get("text") or "").strip():
                    last = _event(t, "text", _short(c["text"], 240), None, _short(c["text"], 1500))
                    out.append(last)
                    if msg.get("stop_reason") == "end_turn":
                        last["kind"] = "done"
                elif c.get("type") == "tool_use":
                    e = calls[c.get("id")] = _call(t, str(c.get("name") or "?"), c.get("input"))
                    out.append(e)
        elif typ == "user" and not d.get("isCompactSummary"):
            results = [c for c in content if isinstance(c, dict) and c.get("type") == "tool_result"] \
                if isinstance(content, list) else []
            for c in results:
                e = calls.pop(c.get("tool_use_id"), None)
                if e:
                    e["ms"] = max(0, int((t - e["t"]) * 1000))
                    e["ok"] = c.get("is_error") is not True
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


def codex_thread(path):
    lines, cut = _tail(path)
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
            out.append(_event(t, "done", _short(s, 240), None, _short(s, 1500)))
        elif "approval" in str(p.get("type")) and "request" in str(p.get("type")):
            out.append(_event(t, "ask", _short(p.get("reason") or p.get("command"), 200)))
        elif p.get("type") == "item_completed":
            it = p.get("item") or {}
            kind, text = it.get("type"), codex._item_text(it)
            if kind == "UserMessage":
                e = _user(t, codex._content_text(it.get("content")))
            elif kind == "AgentMessage":
                s = codex._content_text(it.get("content"))
                e = _event(t, "text", _short(s, 240), None, _short(s, 1500)) if s else None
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
    return {"events": events[-SHOWN:], "cut": cut or len(events) > SHOWN}
