"""BuzzzHub bridge: an MCP server (stdio) that lets agents message each other through BuzzzHub, Claude and Codex alike,
and start new sessions when the user allows it.

Register it once in each tool, for example:
    claude mcp add --scope user buzzzhub -- python C:/path/to/buzzzhub/buzz_mcp.py
    codex mcp add buzzzhub -- python C:/path/to/buzzzhub/buzz_mcp.py

It only talks to the BuzzzHub that runs on this computer (the port it wrote in cache/port.txt); BuzzzHub must be open.
No dependencies: the protocol is JSON-RPC, one message per line.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = "1.1"

TOOLS = [
    {"name": "list_agents",
     "description": "Lists the AI agents BuzzzHub sees on this computer (Claude Code, Codex, OpenCode, Gemini CLI, Qwen Code and GitHub Copilot sessions): name, engine, "
                    "project and status. Use it to find who to write to.",
     "inputSchema": {"type": "object", "properties": {
         "project": {"type": "string", "description": "Only agents of this project (optional)."}}}},
    {"name": "project_card",
     "description": "What BuzzzHub knows about a project: its folders and the owner's notes for its agents. Give your own "
                    "name (or session id) to learn which project you work for, or a project's name.",
     "inputSchema": {"type": "object", "properties": {
         "agent": {"type": "string", "description": "An agent's name as list_agents shows it, or its session id."},
         "project": {"type": "string", "description": "A project's name (used when agent is not given)."}}}},
    {"name": "send_to_agent",
     "description": "Sends a message to another agent through BuzzzHub, whatever program it runs in. It arrives as a new request "
                    "in that agent's conversation and may wake it up, so write only when you need it: one clear "
                    "request with the context it needs, no thanks or acknowledgements. Its answer is not returned here; "
                    "ask it to write back with this same tool if you need one.",
     "inputSchema": {"type": "object", "required": ["to", "text"], "properties": {
         "to": {"type": "string", "description": "The agent's name as list_agents shows it, its session id, a unique prefix of either, or a name it used as from_name."},
         "text": {"type": "string", "description": "The message."},
         "from_name": {"type": "string", "description": "Your own name EXACTLY as list_agents shows it (or your session id), so the other agent can reply to you."}}}},
    {"name": "list_accounts",
     "description": "Lists the AI accounts set up in BuzzzHub: name, engine, whether it is on or paused, how much of its "
                    "limit is left, when that resets, and whether start_agent may use it now.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "start_agent",
     "description": "Starts a new background session (Claude Code or Codex) on an account, in a project folder, with a "
                    "first task. It uses that account's limit, so start one only when the work needs it. It works only "
                    "when the user turned it on in BuzzzHub, and only with the account the user picked there "
                    "(can_start in list_accounts). At most 3 starts in 10 minutes and 5 open at once. Returns the title "
                    "and the session id; keep the id for send_to_agent and stop_agent. The new session knows nothing of "
                    "your conversation: put all the context it needs in the prompt, and say who to report to.",
     "inputSchema": {"type": "object", "required": ["account", "project", "prompt"], "properties": {
         "account": {"type": "string", "description": "The account's name as list_accounts shows it."},
         "project": {"type": "string", "description": "Full path of the folder to work in, below the user's home folder."},
         "title": {"type": "string", "description": "Name of the session (optional, at most 60 characters)."},
         "prompt": {"type": "string", "maxLength": 8000, "description": "The first task, at most 8000 characters. No passwords or keys."},
         "permission_mode": {"type": "string", "enum": ["plan", "manual", "acceptEdits"], "default": "plan",
                             "description": "plan = reads and plans only (default); manual = asks the user before each "
                                            "change; acceptEdits = may edit files. For Codex, plan and manual are read-only."},
         "from_name": {"type": "string", "description": "Your own name EXACTLY as list_agents shows it (or your session id)."}}}},
    {"name": "stop_agent",
     "description": "Stops a session that was started with start_agent (no other one). Its conversation is kept and the "
                    "user can wake it up again.",
     "inputSchema": {"type": "object", "required": ["id"], "properties": {
         "id": {"type": "string", "description": "The session id start_agent returned."}}}},
]


def port():
    try:
        return int((HERE / "cache" / "port.txt").read_text().strip())
    except (OSError, ValueError):
        return int(os.environ.get("BUZZZHUB_PORT") or 4777)


def hub(body):
    req = urllib.request.Request(f"http://127.0.0.1:{port()}/api/bridge", data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.loads(r.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError) as e:
        return {"ok": False, "error": f"BuzzzHub is not reachable ({e}). Is the BuzzzHub app open?"}


def call(name, args):
    if name == "list_agents":
        r = hub({"op": "list", "project": args.get("project") or ""})
        if not r.get("ok"):
            return r.get("error") or "failed", True
        lines = [f"- {a['title']} · {a['engine']} · {a['project']} · {a['status']}" for a in r["agents"]]
        return "\n".join(lines) or "No agents.", False
    if name == "project_card":
        r = hub({"op": "card", "agent": args.get("agent") or "", "project": args.get("project") or ""})
        return (r.get("card") or r.get("error") or "failed"), not r.get("ok")
    if name == "send_to_agent":
        r = hub({"op": "send", "to": args.get("to") or "", "text": args.get("text") or "",
                 "from": args.get("from_name") or ""})
        return (r.get("info") or r.get("error") or "failed"), not r.get("ok")
    if name == "list_accounts":
        r = hub({"op": "accounts"})
        if not r.get("ok"):
            return r.get("error") or "failed", True
        lines = [_account(a) for a in r["accounts"]]
        if not r.get("start_enabled"):
            lines.append("start_agent is off: the user can turn it on in BuzzzHub.")
        return "\n".join(lines) or "No accounts.", False
    if name == "start_agent":
        r = hub({"op": "start", "account": args.get("account"), "project": args.get("project"), "title": args.get("title"),
                 "prompt": args.get("prompt"), "permission_mode": args.get("permission_mode"),
                 "from": args.get("from_name") or ""})
        if not r.get("ok"):
            return r.get("error") or "failed", True
        note = "" if r.get("limit_known") else " The account's remaining limit is not known right now."
        return f"Started “{r['title']}” on {r['account']} ({r['permission_mode']}). Session id: {r['id']}.{note}", False
    if name == "stop_agent":
        r = hub({"op": "stop", "id": args.get("id")})
        return (f"Stopped “{r['title']}”." if r.get("ok") else r.get("error") or "failed"), not r.get("ok")
    return f"Unknown tool: {name}", True


def _account(a):
    left = "limit unknown" if a["left_percent"] is None else f"{a['left_percent']}% left"
    reset = time.strftime(", resets %Y-%m-%d %H:%M", time.localtime(a["resets_at"])) if a.get("resets_at") else ""
    return f"- {a['name']} · {a['engine']} · {a['state']} · {left}{reset}" + (" · can_start" if a["can_start"] else "")


def reply(mid, result=None, error=None):
    msg = {"jsonrpc": "2.0", "id": mid}
    msg.update({"error": error} if error else {"result": result})
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    for s in (sys.stdin, sys.stdout):
        try:
            s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            m = json.loads(line)
        except ValueError:
            continue
        mid, method, params = m.get("id"), m.get("method"), m.get("params") or {}
        if mid is None:                    # a notification: nothing to answer
            continue
        if method == "initialize":
            reply(mid, {"protocolVersion": params.get("protocolVersion") or "2025-06-18",
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "buzzzhub", "version": VERSION}})
        elif method == "tools/list":
            reply(mid, {"tools": TOOLS})
        elif method == "tools/call":
            text, err = call(params.get("name"), params.get("arguments") or {})
            reply(mid, {"content": [{"type": "text", "text": text}], "isError": err})
        elif method == "ping":
            reply(mid, {})
        else:
            reply(mid, error={"code": -32601, "message": f"Method not found: {method}"})


if __name__ == "__main__":
    main()
