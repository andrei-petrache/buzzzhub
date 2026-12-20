# Changelog

What changed in each version of BuzzzHub. The newest version is at the top.

## Unreleased

- **Agents can start sessions, if you allow it.** New bridge tools `list_accounts`, `start_agent` and `stop_agent`. Off by default; you turn it on and pick the one account agents may use in **Router**. At most 3 starts in 10 minutes and 5 open at once, read-and-plan mode by default, and a journal without the prompts.
- The bridge now refuses operations it does not know (before, they were treated as a message).

## 0.3.0 (2026-11-20): Codex joins in

- **🤝 Codex next to Claude.** OpenAI Codex threads show up as agents with a green **Codex** badge: status, activity, sub-agents, model, tokens and how much of your ChatGPT plan's limits is used.
- **Drive Codex from BuzzzHub.** Send it a message, open it in a terminal, change its model or effort, rename it, delete it (to the trash, so it can be restored) or start a new Codex agent.
- **🔍 Review with Codex.** Codex reviews what a Claude agent changed, and the review can be sent back to that agent.
- **🌉 Agents writing to agents.** `buzz_mcp.py` is an MCP server that lets Claude and Codex agents message each other through BuzzzHub. One agent can receive at most 6 bridge messages in 10 minutes, so they don't loop.

## 0.2.0 (2026-11-16): Projects and agents from the app

- Create, edit, merge and delete projects; create, rename and delete agents, with a 🗑️ trash to restore them from.
- The model and effort you pick are remembered and used on every start.
- The usage tab shows any period, from 1 hour to 30 days or a custom range.
- A global `CLAUDE_CODE_AUTO_COMPACT_WINDOW` is shown as the default context limit.

## 0.1.0 (2026-11-14): First version

- A desktop dashboard for all the Claude Code agents running on your computer, grouped by project, with mascots animated by each agent's status.
- A map of who messages whom, a workshop view, the **BUZZ!** button, themes, and macOS support.
- Open an agent in a terminal, put it to sleep, write to it from the app.
- Token usage dashboard with cost per step, and model/effort per agent.
- English and Romanian interface. MIT license.
