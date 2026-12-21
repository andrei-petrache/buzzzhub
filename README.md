<p align="center"><img src="buzzzhub.png" width="120" alt="the BuzzzHub bee"></p>

<h1 align="center">BuzzzHub 🐝</h1>

<p align="center">A small desktop dashboard for all the <b>Claude Code</b> and <b>Codex</b> agents working in parallel on your computer.<br>
Pick a project and see every agent as a little mascot in its own room: what it is doing right now, whether it has a question for you, who it is writing to.<br>
Open it in a terminal with one click, send it a message or put it to sleep.</p>

<p align="center"><a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-f2a65a" alt="MIT license"></a>
<img src="https://img.shields.io/badge/Windows%20%C2%B7%20macOS-desktop-8fb996" alt="Windows and macOS">
<img src="https://img.shields.io/badge/Python-3.10%2B-6fb1e0" alt="Python 3.10+">
<img src="https://img.shields.io/badge/UI-English%20%C2%B7%20Rom%C3%A2n%C4%83-9b8ce0" alt="English and Romanian"></p>

---

<p align="center"><img src="docs/studio.png" alt="Studio, the home page: agents at work, what needs your review, token use and the limits of each account"></p>
<p align="center"><i>Studio, the home page (here in Romanian): who is working, what needs your review, tokens for the last 24 hours and the limits of each account.</i></p>

<p align="center"><img src="docs/hive.jpg" alt="The Hive: a project as an island of honeycomb, its agents as robot bees at their screens, one of them under a beam of light because it needs an approval"></p>
<p align="center"><i>🐝 The Hive: every project is an island, every agent a bee that does what the real agent does (here <b>review</b> waits for an approval, <b>codex</b> is at the terminal, <b>research</b> on the web). Click a bee to talk to it.</i></p>

<p align="center"><img src="docs/usage.png" alt="The usage tab: tokens per hour, per agent and per model, context size per message, and suggestions"></p>
<p align="center"><i>📊 Usage: tokens and API-equivalent cost per project and agent, live per hour, how big each agent's context is, and local suggestions to spend fewer tokens.</i></p>

<p align="center"><img src="docs/agents.png" alt="A project's agents: who is working, who is waiting, who needs approval, plus the details panel"></p>
<p align="center"><i>The agents of a project (here as animals with hobbies), each with its status. The side panel shows what the agent is doing; you can write to it, open it in a terminal, change its model and effort, give it a <b>BUZZ!</b> or put it to sleep.</i></p>

<p align="center"><img src="docs/links.png" alt="The links map: who wrote to whom and how many messages"></p>
<p align="center"><i>The links map (here with dev robots and the night theme): arrows show who wrote to whom, their thickness how many messages there were.</i></p>

<sub>The screenshots use made-up data: <code>python server.py --demo</code>.</sub>

---

## What it does

BuzzzHub opens in **Studio**, the new home page. **The Hive**, in the sidebar, shows the same agents as a living 3D world. The detailed usage report opens from the usage page; go back with the **Studio** button.

- **🗂️ Studio.** An overview, what needs your review, tasks, agents, usage, automations and AI accounts, for one project or all of them. Ctrl+K finds agents, projects, tasks and commands. More: [docs/studio.md](docs/studio.md) (in Romanian).
- **✅ Tasks.** A board with To do, In progress, Review and Done. A task can name an agent and open a draft for it; nothing is sent until you press Send. Tasks are plain text in `tasks.local.json` on your computer, so keep secrets out of them.
- **🔀 Several accounts.** Add a folder for each Claude or ChatGPT account in **Router** (**Orchestrator** in Romanian) and sign in with the official client. You see each account's 5-hour and weekly limits and which one every agent uses. **🔀 Move** takes an agent to another account: the whole conversation between Claude accounts, or a new agent with a hand-over file made locally. BuzzzHub never moves one by itself. More: [docs/orchestrator.md](docs/orchestrator.md) (in Romanian).
- **🔔 Alerts.** For fast token use, an agent that repeats the same error, and an account at its reserve: in BuzzzHub, as Windows notifications and, if you set `alert_webhook`, in a local n8n.
- **📱 On your phone.** Through your own private Tailscale network, off by default and paired with a one-time code: see agents, tasks and limits, write to agents and start new ones. More: [docs/phone.md](docs/phone.md).
- **⚙️ Automations.** With your own n8n and Telegram bot on this computer (they are not part of this repository), you can ask for the status, limits and usage, add a task, or stop, move and write to an agent after a confirmation. Only the projects and accounts you list are visible. More: [docs/automations.md](docs/automations.md) (in Romanian).
- **⏰ Scheduled tasks.** At set times BuzzzHub starts a new background agent with a request you wrote, in a project and a folder, on the account with the most limit left (or one you pick). By default it only reads and plans. BuzzzHub must be open; a run missed while it was closed happens up to an hour late.
- **💬 Local chat.** Ask a model in [Ollama](https://ollama.com) on your computer about a project's state, or have it shorten a long request. It runs no commands and edits no files.
- **Projects.** Sessions are grouped by project using the project's name or keywords in the session name, the folder it worked in the most, the files it read or edited, or keywords from its first requests. An agent that another agent starts, and that fits nowhere, joins the project of the one that started it. The home page shows how many agents are working in each project. From an agent's panel you can move it to another project or to a new one (➕ new project…). Each project can hold notes for its agents (what it is, where the code is, who leads it); an agent BuzzzHub starts there gets them, with the project's name and folders, from its first turn, and any agent can ask for them with the `project_card` tool. A conversation keeps that card until it is summarised; after that the agent can ask again.
- **➕ Create, edit, merge and delete.** Make a project from the home page (name, emoji, colour, plus the keywords and folders that pull agents into it), and edit it, merge it into another one or delete it from its page (deleting a project keeps its agents; they get placed automatically again). **➕ New agent** starts a fresh Claude session with a name, a folder, a project and, if you like, a model, an effort and a first request: in a terminal window, or in the background (`claude --session-id … -n … --bg`). From an agent's panel, ✏️ renames it (the same lines `/rename` writes) or moves it, and 🗑️ deletes it: it is put to sleep first and its conversation moves to BuzzzHub's 🗑️ trash, where you can restore it or delete it for good.
- **🤝 Codex next to Claude.** If [Codex](https://openai.com/codex/) is installed (the desktop app or the `codex` command), its threads show up as agents too, with a green **Codex** badge: status, activity, sub-agents, model, tokens and how much of your ChatGPT plan's 5-hour and weekly limits is used. From the panel you write to one (`codex exec resume <id>`: the same thread continues in the background), open it in a terminal (`codex resume`), change its model or effort for the next turn, rename it, or delete it (`codex archive`, so the 🗑️ trash can bring it back with `codex unarchive`). **➕ New agent** can start a Codex thread instead of a Claude one, in a window or in the background. Codex work uses your ChatGPT plan, not the Claude one.
- **🔍 Review with Codex.** In a Claude agent's panel, **Review with Codex** has Codex read what that agent changed in its folder (the uncommitted changes, otherwise the last commit, with `codex exec review`) and shows the review there. **📨 Send to the agent** passes it to the Claude agent, which checks each point, fixes what is right and says which ones it disagrees with.
- **🌉 Agents writing to agents.** `buzz_mcp.py` is a small MCP server: agents use `list_agents` and `send_to_agent` to write to each other, `project_card` to learn what their project is, and, if you allow it, `start_agent` to open new sessions on the account you picked. Add it to Claude Code and to Codex and their agents can write to each other through BuzzzHub, whatever the engine: a Claude agent can ask a Codex one for a second opinion and the other way round. A message wakes the receiver like one from you does, so BuzzzHub lets one agent receive at most 6 bridge messages in 10 minutes, which stops ping-pong loops.
- **Agents.** Every session gets a mascot animated by its status:
  - ⚡ **working**: it bounces and its star spins. You also see what it runs, e.g. "runs Run all tests".
  - 👋 **waiting for you**: it is done and waves at you.
  - 🙋 **has a question** / ✋ **needs approval**: it won't move until you answer. It comes first in the list, with a **🖥️ Answer in terminal** button.
  - 😅 **stuck?**: it stopped at a tool, maybe waiting for a permission.
  - 💤 **sleeping**: the session is closed or untouched for a few hours.
- **🏡 Workshop.** Every awake agent has a room with a mailbox, a terminal, a desk, a window and a bookshelf. The mascot walks to the right spot for what it is doing: the terminal when it runs commands, the desk when it writes code, the shelf when it reads or searches, the window when it searches the web, the mailbox when it sends messages. A speech bubble says exactly what it is doing. Below the room you see its crew of sub-agents, each with its own task. New messages between agents fly as ✉️ envelopes from one room to another. Sleeping agents stay in the dorm. All of it comes from local files, so it costs no tokens.
- **📊 Usage.** Exact token counts for every project, agent and sub-agent, read from the `usage` block Claude Code writes after every reply, for the period you pick (1 hour to 30 days, or any start and end): tokens, an estimate in dollars at API list prices, the average per hour and per day at that pace, steps, how much came from the cache, and a chart over the period (10-minute precision). For each agent you see what one step costs right now (every reply or tool call re-reads the whole conversation), next to its 24-hour and 7-day averages, so you can tell when it starts using less. A histogram shows how big the context was at each message and how much an earlier automatic summary would save. Suggestions are written locally from rules, with no model calls.
- **Details.** Click an agent to see your last request, the last thing it said, what it did recently (tools, files, messages), its sub-agents, its branch and the command to resume it.
- **🕸️ Links.** A map of who wrote to whom (`SendMessage`). The arrow's thickness shows how many messages there were, and a moving dot marks a message from the last 15 minutes. Hover an arrow to read the latest messages.
- **🖥️ Terminal.** Any agent opens in a terminal window with one click (Git Bash by default, with the agent's name in the title), where you see it and answer it:
  - **closed session**: it wakes it in the background (with your message, if you wrote one) and opens it with `claude attach`;
  - **background session**: it opens it with `claude attach`. If you close the window, the agent keeps working and you can reopen it any time;
  - **already open in a terminal**: it brings that window to the front.
  - Note: plain `claude` always starts a new session. For an old one you need `claude attach <id>` (background) or `claude --resume <id>`.
- **🧠 Model & effort.** Every agent shows the model and effort level its last reply used (read from the transcript), on its card, in its room and in the usage table. Change them from its panel: a closed agent gets them the next time you wake it (`claude --resume --model … --effort …`); a running one is restarted in the background with them, and one open in a terminal is reopened in a new window (the old one is closed), keeping the conversation. BuzzzHub remembers the choice and passes it on every later start too, because `claude --resume` keeps the model but falls back to the default effort; it shows the new model right away, and if you switch with `/model` or `/effort` inside Claude, that wins. The panel warns that switching models re-processes the whole context once, while changing only the effort keeps the cache on Opus 5.5 and Fable 5.1+.
- **📝 Summarise.** When an agent with a big conversation (150k+ tokens) stops working, its card says so. While its prompt cache is still warm (it worked in the last hour), a summary is cheap: it reads the conversation from cache. A sleeping agent is summarised from the panel with **📝 Summarise now** (`claude -p --resume <id> /compact`, the same session, no fork); a running one with **😴 Sleep + summarise**. The next start then re-reads only the summary.
- **⚙️ Saving settings per project.** In a project's 📊 Usage tab: summarise automatically at 200k / 300k / 500k tokens, and turn prompt suggestions off (each one re-reads the whole conversation after every reply). BuzzzHub passes them with `--settings` to every agent of the project it starts or wakes, from whatever folder the session belongs to.
- **😴 Put to sleep.** Stops a running agent: a background one with `claude stop`, one in a terminal by typing Ctrl+C into its window, so Claude quits by itself and switches the terminal's mouse mode off (it is closed by force only if it does not quit within 8 seconds). The conversation is kept and you wake it any time with 🖥️ Terminal or a message. It asks first, and warns you if the agent is working right then.
- **✈️ Messages.** Write to an agent straight from the app:
  - **running session**: the message reaches it through the official `SendMessage` tool, carried by a short `claude -p` relay on Haiku. The agent sees it as a message from a teammate, so it does not count as your approval;
  - **closed session**: it starts it in the background with your message (`claude --resume <id> --bg`), keeping its name. If the agent then asks you something, you see it on the card and answer from 🖥️ Terminal.
- **🐝 BUZZ!** Like the old messenger nudge: press **BUZZ!** and the agent's card shakes with a buzz. The agent gets a poke: "Buzzz! 🐝 How is it going? Give me a short update…". Handy when an agent seems stuck or has been quiet for a while. Only for running sessions.
- **🐾 Three mascot families:** 🟠 blobs with a star, 🤖 dev robots (a screen face, an LED that blinks while working, a badge with their favourite language: JS, PY, RS, GO…) and 🦊 animals with hobbies (cat, fox, bear, panda, owl, penguin, bunny, frog, puppy or hamster; into music, coffee, code, games, reading, painting, cooking, gardening, guitar, photos or hiking). Each agent always gets the same mascot, based on its name.
- **🎨 Three themes:** 🍑 Cream (follows the system light/dark setting), 🌙 Starry night and 🍵 Matcha.
- **🌍 Two languages:** English and Romanian, switched with **EN / RO** at the top. By default it follows your system language; the app remembers your choice.
- It refreshes every 3 seconds. It runs on **Windows** (WSL sessions included) and **macOS**.

## How it works

To show things, the app only **reads** and never changes anything in `~/.claude`. It starts, stops or moves something only when you press a button (such as ✈️ Send, 🐝 BUZZ!, 🖥️ Terminal, 😴 Put to sleep, 🔀 Move), or through two features that are off until you set them up: [agents that start sessions](#letting-agents-start-sessions) and commands from Telegram. Agents with the [bridge](#the-bridge-agents-writing-to-agents) can also write to each other.

| What it shows | Where it comes from |
|---|---|
| sessions, activity, last messages | the transcripts in `~/.claude/projects/*/*.jsonl`, read incrementally |
| exact status of running sessions | `claude agents --json` |
| running sessions missing from `claude agents` | the list of `claude` processes (their `--resume` argument), without starting anything |
| sub-agents and what each one is doing | `<session>/subagents/*.meta.json` and the tail of each sub-agent's transcript |
| token usage | the `usage` block of every reply in the transcripts (and sub-agents' transcripts), counted once per message, indexed in `cache/usage.json` so only new bytes are read |
| links | the `SendMessage` calls in the transcripts. Technical addresses become names via `~/.claude/sessions/*.json` and received messages. |
| Codex threads, their status, tokens and plan limits | `~/.codex/sessions/*/*/*/rollout-*.jsonl` and the thread names in `~/.codex/session_index.jsonl`, read the same way; the commands are those of the `codex` CLI (the one in PATH, or the one inside the Codex desktop app) |

For WSL sessions the status is estimated from how recently the session wrote and from its last message.

The server listens only on `127.0.0.1`, answers only under that address or `localhost`, and uses only the Python standard library. The desktop window uses [pywebview](https://pywebview.flowrl.com/): WebView2 on Windows (already part of Windows 10/11) and WebKit on macOS.

## Install

📘 **Step by step, for Windows and macOS: [INSTALL.md](INSTALL.md)**

In short, you need Python 3.10+ and Claude Code (`claude` on your PATH). Then:

| | |
|---|---|
| 🪟 **Windows** | *Code* → *Download ZIP*, extract it, double-click **`install.bat`**, then open **BuzzzHub** from the Desktop |
| 🍎 **macOS** | *Code* → *Download ZIP*, then double-click **`start.command`**. The first time: right-click → *Open*. |

With git:

```bash
git clone https://github.com/andrei-petrache/buzzzhub.git
cd buzzzhub
# Windows:  install.bat
# macOS:    bash start.command
```

Prefer a browser to a window? `start-in-browser.bat` (or `python3 server.py`) opens http://127.0.0.1:4777. Change the port with the `BUZZZHUB_PORT` environment variable.

## Configuration

On the first start the app creates `config.json` from `config.example.json`. It is in `.gitignore`, because it is your local setup.

```json
{
  "your_name": "Ana",
  "terminal": "auto",
  "shared_folders": [],
  "projects": [
    {
      "name": "My app",
      "emoji": "🚀",
      "color": "#f2a65a",
      "description": "backend, frontend, review",
      "titles": ["backend", "frontend", "review"],
      "keywords": ["my app"],
      "paths": ["my-app"]
    }
  ],
  "assignments": {}
}
```

- `titles`: session names (set with `/rename`) that belong to the project.
- `keywords`: words looked up in the session name and its first requests (accents are ignored). The project's own name counts automatically.
- `paths`: pieces of the session's working folder. What counts is the folder the session spent most time in; the home folder, Temp and `.claude` are ignored.
- `shared_folders`: folders where you start sessions from several projects. They never decide the project, even when one lists them in its `paths`.
- `terminal`: `auto` (Git Bash, then Windows Terminal, then cmd), `gitbash`, `wt` or `cmd`.
- `auto_compact` (per project): the automatic summary threshold in tokens (100000–1000000) for the agents BuzzzHub starts.
- `prompt_suggestions` (per project): `false` turns prompt suggestions off for them. Both are set from the project's 📊 Usage tab.
- `pending`: a model/effort chosen in BuzzzHub for a closed agent, applied (and removed) when it next starts.
- `assignments`: manual moves, saved automatically when you pick another project in an agent's panel.
- `your_name`: shown in the messages you send ("from …, via BuzzzHub").
- `alert_webhook`: an `http` address on this computer (`127.0.0.1` or `localhost`) that also gets the alerts, for example a local n8n. They hold only names and numbers, plus one-time buttons to stop or move the agent when the Telegram commands are set up.
- `schedules`: the scheduled tasks, set in the page (Studio → Automations). What ran and when is kept in `cache/schedules.json`.
- `scan_wsl` / `extra_roots`: where else to look for transcripts.

Whatever matches nothing goes to **Other**.

Upgrading from an older version? Its `proiecte.json` is copied into `config.json` on the first start (see [INSTALL.md](INSTALL.md#upgrading-from-an-older-version)).

## Files

| File | Role |
|---|---|
| `app.py` | the desktop window (pywebview) |
| `install.bat` / `start.bat` / `start-in-browser.bat` | install and start on Windows |
| `create-shortcut.ps1` | the Desktop shortcut (called by `install.bat`) |
| `start.command` | install (into a `.venv`) and start on macOS |
| `server.py` | the local server: reads the sessions, works out statuses and links, runs the buttons |
| `processes.py` | finds the running `claude` processes and the session of each (a safety net for status) |
| `usage.py` | token usage and cost per session, the local index, the context histogram and the suggestion rules |
| `terminal.py` | opens an agent in a terminal window (Git Bash / Windows Terminal / cmd / Terminal on macOS) |
| `codex.py` | reads the Codex threads and runs the `codex` commands (messages, reviews, archive) |
| `buzz_mcp.py` | the bridge: an MCP server agents use to write to each other and to start sessions through BuzzzHub |
| `bridge_start.py` | the rules for sessions started by agents: the switch, the account, the limits, the journal |
| `accounts.py` / `routing.py` | the AI accounts: who is signed in, their limits, and starting a task on one of them |
| `moving.py` | moves an agent to another account, or writes its hand-over file |
| `watch.py` | the alerts, the Windows notifications and the webhook |
| `board.py` | the task board |
| `automation.py` / `remote_actions.py` | the commands that come through the local n8n, and their confirmations |
| `schedules.py` | scheduled tasks: when they are due, which account starts them, what ran |
| `local_chat.py` | the chat with a model in Ollama |
| `mcp_gateway.py` / `mcp_manager.py` | the MCP gateway: which tools your agents get, the switches and the call counts (never the content). For Windows; the MCP servers themselves are installed separately |
| `studio.js` / `studio.css` | Studio, the home page |
| `hive.js` / `hive-gl.js` / `hive.css` | the Hive, the 3D view, and the small WebGL2 engine that draws it (no libraries) |
| `index.html` | the detailed usage report, the simple rooms for computers without WebGL2, and the parts Studio shares with it (no dependencies, SVG mascots, English and Romanian texts) |
| `demo.py` | made-up data for `--demo` |
| `make_icon.py` | draws the `buzzzhub.ico` / `buzzzhub.png` icon in code, with no libraries |
| `config.example.json` | the starting configuration |

## The bridge (agents writing to agents)

Add the MCP server once to each tool (use the full path of your BuzzzHub folder):

```bash
claude mcp add --scope user buzzzhub -- python C:/path/to/buzzzhub/buzz_mcp.py
codex mcp add buzzzhub -- python C:/path/to/buzzzhub/buzz_mcp.py
```

Every agent then has `list_agents`, `send_to_agent` and `project_card`. BuzzzHub must be open: the bridge talks to it on `127.0.0.1` (the port is in `cache/port.txt`). A message arrives with who sent it, and the receiver is told to answer with the same tool if it needs to. Claude reads `CLAUDE.md` and Codex reads `AGENTS.md`: to give both the same project instructions, keep them in `AGENTS.md` and put a line with `@AGENTS.md` in `CLAUDE.md`.

### Letting agents start sessions

It is **off** until you turn it on: open **Router** (**Orchestrator** in Romanian) at the top → **Started by agents**, pick the account, then tick **Let agents start sessions**. Only that account can be used: the bridge cannot prove which agent is calling, so it refuses every other one. To use another account, change it there.

- `list_accounts` shows each account's name, engine, state, remaining limit and reset time. No e-mails, folders or keys.
- `start_agent` takes `account`, `project` (a full path below your home folder), `prompt` (at most 8000 characters) and, optionally, `title`, `permission_mode` and `from_name`. It starts the session in the background, the same way **➕ New agent** does, and returns its title and session id.
- `permission_mode` is `plan` by default (it reads and plans, and changes nothing). An agent may also ask for `manual` (you approve each change) or `acceptEdits` (it may edit files). Modes that skip approvals are refused. For Codex, `plan` and `manual` are a read-only sandbox. The mode is kept when the session is woken up.
- `stop_agent` stops a session started this way, and no other one. It also works with the switch off.
- At most 3 starts in 10 minutes (failed ones count) and 5 sessions open at once. A paused, signed-out or used-up account (at its reserve) is refused. When the limit is not known, the start is allowed and the answer says so.
- Claude must already trust the folder on that account. If it does not, nothing starts: open one session there yourself first.
- Every start is written to `cache/bridge-starts.jsonl` with the time, account, folder and title, never the prompt. The first request itself goes to `messages.jsonl`, like every message sent through BuzzzHub.

The switch guards against mistakes and runaway agents. It is not a wall against a program that already runs as you on this computer: such a program could change BuzzzHub's files.

## Limits

- On macOS it is written to work, but it has not been tried on a real Mac yet. If something breaks, please open an issue.
- WSL status is estimated, not exact.
- WSL sessions can't get messages from the app, because a different `claude` runs there. You can still open them in a terminal (`wsl.exe … claude --resume`).
- Claude starts background sessions only in folders you trusted. Otherwise the app opens the session interactively in a terminal so you can trust the folder once.
- A Codex thread that is working in the Codex app can't get a message until it finishes, and BuzzzHub can't stop it: only threads it started itself in the background can be put to sleep from here. The app does not show a thread's new turns live if they were added from outside; reopen the thread there.

## Saving tokens: what we found

We read Anthropic's guides ([costs](https://code.claude.com/docs/en/costs), [prompt caching](https://code.claude.com/docs/en/prompt-caching), [model config](https://code.claude.com/docs/en/model-config)) and measured real sessions with the usage tab. In short:

1. **Context size is the main cost.** Claude Code sends the whole conversation with every request. Thanks to the prompt cache most of it is billed at the cheap cache-read rate, but in long sessions it still dominates: in our own sessions 99% of all tokens were cache reads, with contexts of 400k–950k tokens per message.
2. **Compact earlier.** By default a 1M-token model lets the conversation grow almost to the limit (it compacts at about 967k). `CLAUDE_CODE_AUTO_COMPACT_WINDOW` sets the point where Claude summarises it on its own (minus a 33k buffer). The usage tab estimates what it would save on your sessions; that is a model, not a measurement, since the summary itself costs one read of the conversation. Measured on one of our agents after setting 300k: one step went from 858k to 80k tokens. Set it per project in BuzzzHub, or for everything in `~/.claude/settings.json`:
   ```json
   { "env": { "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "300000" } }
   ```
   A project folder's `.claude/settings.json` only works for sessions started in that folder; many sessions are started elsewhere (e.g. the home folder) and must be resumed from there, which is why BuzzzHub passes the setting with `--settings`. To cover every session however it is started, put it in `~/.claude/settings.json` (inside WSL too, if you run Claude there); BuzzzHub then shows it as the default. In our test, one agent went from about 469k to 175k tokens per step (−60%) and about −30% tokens per hour, while doing twice as many steps per hour, with no loss in quality we could notice.
3. **Clear between unrelated tasks.** `/rename`, then `/clear`, and `/resume` when you come back. `/compact` with a focus ("keep the open decisions") at natural breaks, not mid-task.
4. **Every message wakes the whole context.** A message from another session (or BuzzzHub's ✈️ / 🐝 BUZZ!) to an idle agent starts a new turn that re-sends its entire context. Send fewer, bigger messages. `"crossSessionInbound": "hold"` makes idle agents keep them until their next turn, but then agents that coordinate through messages wait for you.
5. **Breaks longer than the cache lifetime are expensive.** On a subscription the main conversation's cache lives one hour; after a longer pause the next message re-processes everything. Summarise before stepping away, while the cache is warm: that is when it is cheap (📝 in BuzzzHub). `/clear` costs nothing.
6. **Model and effort.** Fable models cost twice as much per token as Opus 5.5; use them where they earn it. Lower `/effort` for routine steps. Give reading-heavy sub-agents `model: haiku` or `sonnet`.
7. **Keep the always-loaded context small.** `CLAUDE.md` under ~200 lines; move workflow-specific instructions into skills, which load only when used; disable MCP servers you don't use.
8. **Background requests.** Prompt suggestions re-read the conversation after every reply; agents that mostly work alone don't need them (`"promptSuggestionEnabled": false`, or per project in BuzzzHub). Session recaps, `/loop`, goal check-ins and messages from other sessions also start turns while you are away. Run `/usage` in Claude Code for its own breakdown and recommendations.

**Should BuzzzHub keep its own store so agents don't re-read their history?** For BuzzzHub itself, yes: it now keeps a small index of every transcript's token totals (`cache/usage.json`, about 100 KB for 450 MB of transcripts), so it reads each file once and then only new bytes, and the dashboard costs no tokens at all. For the agents, no: they don't re-read their history from disk; the history lives in their conversation and is re-sent to the model with every message. What shrinks that is a smaller conversation (compaction, `/clear`), and the right "local store" for knowledge that must survive is what Claude Code already has: `CLAUDE.md`, auto memory and skills.

## What it costs

Almost nothing. The dashboard, the Hive, the statuses, the sub-agents and the map all come from Claude's local files and the process list, with no tokens. Only these use a little:

- **✈️ a message or 🐝 BUZZ!** to a running session: a short `claude -p` relay on Haiku carries it;
- **📝 Summarise**: one request that reads the conversation, mostly from cache if the agent worked in the last hour;
- **what the agent does next**: your message puts it to work, just as if you had typed it to it directly.
- **Codex** (a message, a new thread or a 🔍 review) runs on your ChatGPT plan. The panel shows how much of its limits is used.

## What's new

Each version and what it added: [CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE): you may use, copy, change and share it freely, as long as you keep the copyright notice.
