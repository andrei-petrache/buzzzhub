# The bridge: agents writing to agents

[← Back to the README](../README.md)

Add the MCP server once to each tool (use the full path of your BuzzzHub folder):

```bash
claude mcp add --scope user buzzzhub -- python C:/path/to/buzzzhub/buzz_mcp.py
codex mcp add buzzzhub -- python C:/path/to/buzzzhub/buzz_mcp.py
```

Every agent then has `list_agents`, `send_to_agent` and `project_card`. BuzzzHub must be open: the bridge talks to it on `127.0.0.1` (the port is in `cache/port.txt`). A message arrives with who sent it, and the receiver is told to answer with the same tool if it needs to. Claude reads `CLAUDE.md` and Codex reads `AGENTS.md`: to give both the same project instructions, keep them in `AGENTS.md` and put a line with `@AGENTS.md` in `CLAUDE.md`.

## Letting agents start sessions

It is **off** until you turn it on: open **Router** (**Orchestrator** in Romanian) at the top → **Started by agents**, pick the account, then tick **Let agents start sessions**. Only that account can be used: the bridge cannot prove which agent is calling, so it refuses every other one. To use another account, change it there.

- `list_accounts` shows each account's name, engine, state, remaining limit and reset time. No e-mails, folders or keys.
- `start_agent` takes `account`, `project` (a full path below your home folder), `prompt` (at most 8000 characters) and, optionally, `title`, `permission_mode` and `from_name`. It starts the session in the background, the same way **➕ New agent** does, and returns its title and session id.
- `permission_mode` is `plan` by default (it reads and plans, and changes nothing). An agent may also ask for `manual` (you approve each change) or `acceptEdits` (it may edit files). Modes that skip approvals are refused. For Codex, `plan` and `manual` are a read-only sandbox. The mode is kept when the session is woken up.
- `stop_agent` stops a session started this way, and no other one. It also works with the switch off.
- At most 3 starts in 10 minutes (failed ones count) and 5 sessions open at once. A paused, signed-out or used-up account (at its reserve) is refused. When the limit is not known, the start is allowed and the answer says so.
- Claude must already trust the folder on that account. If it does not, nothing starts: open one session there yourself first.
- Every start is written to `cache/bridge-starts.jsonl` with the time, account, folder and title, never the prompt. The first request itself goes to `messages.jsonl`, like every message sent through BuzzzHub.

The switch guards against mistakes and runaway agents. It is not a wall against a program that already runs as you on this computer: such a program could change BuzzzHub's files.
