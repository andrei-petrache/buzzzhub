"""An agent that meets the same error again and again: it spends tokens and does not move on.

Only fingerprints of errors and tool names are kept, never commands or error texts.
"""
import hashlib
import json
import re
import time
from datetime import datetime

WINDOW = 900                # s: errors older than this are forgotten
WARN = 3                    # the same error in this many different steps
_TIME = re.compile(rb'"timestamp":"([^"]+)"')
_NOISE = re.compile(r"\x1b\[[0-9;]*m")
_NUMBERS = re.compile(r"0x[0-9a-f]+|\b[0-9a-f]{8,}\b|\d+", re.I)
# not the agent's mistake: you said no, you pressed Esc, or another call of the same step failed first
_NOT_ITS_FAULT = ("the user doesn't want to", "wait for the user to tell you", "interrupted by user",
                  "parallel tool call")


def _hash(text):
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:10]


def _recent(ln, oldest):
    m = _TIME.search(ln)
    try:
        t = datetime.fromisoformat(m[1].decode().replace("Z", "+00:00")).timestamp() if m else 0
    except ValueError:
        return 0
    return t if t >= oldest else 0


def _text(content):
    if isinstance(content, list):
        return " ".join(str(x.get("text") or "") for x in content if isinstance(x, dict))
    return str(content or "")


def _add(s, t, step, tool, call, text):
    low = text.lower()
    if any(w in low for w in _NOT_ITS_FAULT):
        return
    same = " ".join(_NUMBERS.sub("#", _NOISE.sub("", text[:400] + text[-600:])).split())
    if len(same) < 40:                          # "Exit code 1" says nothing: it must be the same call too
        same += call
    rows = [r for r in s.get("errors", []) if r[0] >= t - WINDOW]
    s["errors"] = (rows + [[t, _hash(tool + same), str(step), tool[:80]]])[-60:]


def claude(ln, s, now=None):
    """One transcript line of Claude Code."""
    if b'"tool_use"' not in ln and b'"is_error":true' not in ln:
        return
    t = _recent(ln, (now or time.time()) - WINDOW)
    if not t:
        return
    try:
        m = json.loads(ln).get("message") or {}
        content = m.get("content")
    except (ValueError, AttributeError):
        return
    for x in content if isinstance(content, list) else []:
        if not isinstance(x, dict):
            continue
        calls = s.setdefault("calls", {})
        if x.get("type") == "tool_use":
            calls[str(x.get("id"))] = [str(x.get("name") or "?"), _hash(json.dumps(x.get("input"), sort_keys=True)),
                                       m.get("id")]
            while len(calls) > 64:
                del calls[next(iter(calls))]
        elif x.get("type") == "tool_result" and x.get("is_error") is True:
            tool, call, step = calls.get(str(x.get("tool_use_id"))) or ["?", "", x.get("tool_use_id")]
            _add(s, t, step, tool, call, _text(x.get("content")))


def codex(ln, s, now=None):
    """One line of a Codex rollout file."""
    if b'"token_usage_record"' in ln:
        s["step"] = s.get("step", 0) + 1        # one model response: its parallel calls are one step
        return
    if b'"item_completed"' not in ln or b'"failed"' not in ln:
        return
    t = _recent(ln, (now or time.time()) - WINDOW)
    if not t:
        return
    try:
        it = (json.loads(ln).get("payload") or {}).get("item") or {}
        if it.get("status") != "failed":
            return
        if it.get("type") == "CommandExecution":
            tool, call, text = "terminal", it.get("command"), str(it.get("aggregated_output") or "")
        else:
            r = it.get("result")
            tool, call = str(it.get("tool") or it.get("type") or "?"), it.get("arguments") or it.get("changes")
            text = _text(r.get("content")) if isinstance(r, dict) else str(it.get("error") or r or "")
    except (ValueError, AttributeError):
        return
    _add(s, t, s.get("step", 0), tool, _hash(json.dumps(call, sort_keys=True)), text)


def worst(states, now):
    """The error met most often in the last 15 minutes, if it is a repeated one."""
    best = None
    for s in states:
        found = {}
        for t, key, step, tool in s.get("errors", []):
            if now - WINDOW <= t <= now + 60:
                e = found.setdefault(key, {"key": key, "tool": tool.split("__")[-1], "steps": set(), "at": t})
                e["steps"].add(step)
                e["at"] = max(e["at"], t)
        for e in found.values():
            if len(e["steps"]) >= WARN and (best is None or len(e["steps"]) > best["n"]):
                best = {"key": e["key"], "tool": e["tool"], "n": len(e["steps"]), "at": e["at"]}
    return best
