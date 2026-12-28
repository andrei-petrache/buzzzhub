<p align="center"><img src="buzzzhub.png" width="120" alt="the BuzzzHub bee"></p>

<h1 align="center">BuzzzHub 🐝</h1>

<p align="center"><b>All your AI coding agents in one window: Claude Code, Codex, OpenCode, Gemini CLI, Qwen Code and GitHub Copilot. See who is working, who is waiting for you, and answer them, also from your phone.</b></p>

<p align="center"><a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-f2a65a" alt="MIT license"></a>
<img src="https://img.shields.io/badge/Windows%20%C2%B7%20macOS-desktop-8fb996" alt="Windows and macOS">
<img src="https://img.shields.io/badge/Python-3.10%2B-6fb1e0" alt="Python 3.10+">
<img src="https://img.shields.io/badge/UI-English%20%C2%B7%20Rom%C3%A2n%C4%83-9b8ce0" alt="English and Romanian"></p>

<p align="center"><a href="#install">Install</a> · <a href="#everything-it-does">Everything it does</a> · <a href="docs/phone.md">On your phone</a> · <a href="CHANGELOG.md">What's new</a></p>

<p align="center"><a href="https://github.com/andrei-petrache/buzzzhub/releases/download/v0.7.0/buzzzhub-0.7.0.mp4"><img src="docs/buzzzhub.webp" width="960" alt="A short film: the Hive with its islands and bees, an approval answered on a phone, a photo sent in the chat, the timeline of an agent, a note on a changed line, and the usage page"></a></p>
<p align="center"><b><a href="https://github.com/andrei-petrache/buzzzhub/releases/download/v0.7.0/buzzzhub-0.7.0.mp4">▶ Watch the whole film</a></b> (1:45, with sound)<br><sub>Recorded in the real app, in demo mode, with made-up data.</sub></p>

## Why

With several agents in several terminals, one of them is usually stopped on a question while you look at another. BuzzzHub reads the files Claude Code, Codex and the other programs already keep on your computer and shows all of them in one place.

- **✋ Answer from one place.** Permission requests and questions come first in the Inbox, with the exact command. Allow once, allow always, or say no with a message. Agents you open yourself in a terminal need [one switch](docs/phone.md#what-a-phone-can-do), turned on once.
- **🐝 See what everyone does.** In the Hive every project is an island and every agent a bee that types, reads, searches or sleeps as the real one does. Prefer a plain list? Studio, the home page, has it.
- **📱 Leave the desk.** Your phone tells you when an agent needs you. Open its chat, allow the command, send a photo or dictate the next request. It goes through your own private [Tailscale](https://tailscale.com) network, is off by default and is paired with a one-time code.
- **🔍 Check what it did.** A timeline of every step, the lines it changed and its last test run. Click a line, write a note, and it goes back to the agent.
- **📊 Know what it costs.** Tokens and API-equivalent cost per project, agent and model, the limits of each account, and suggestions for spending less.
- **🤝 Claude and Codex together.** Agents can write to each other through a small MCP server, and any program or model you choose can review what an agent changed.

Also: search in every conversation, a task board, scheduled agents, several accounts, alerts. The full list is [below](#everything-it-does).

## Try it without your own data

You only need Python 3.10+. This opens BuzzzHub in the browser with made-up agents:

```bash
git clone https://github.com/andrei-petrache/buzzzhub.git
cd buzzzhub
python server.py --demo
```

Then open http://127.0.0.1:4777. The agent called *review* waits for an approval: answer it and it goes on (nothing really runs).

## Install

You need Claude Code (`claude` on your PATH) and Python 3.10+ (on Windows, the installer offers to get it). Step by step: **[INSTALL.md](INSTALL.md)**.

| | |
|---|---|
| 🪟 **Windows** | *Code* → *Download ZIP*, extract it, double-click **`install.bat`**, then open **BuzzzHub** from the Desktop |
| 🍎 **macOS** (not tried on a real Mac yet) | *Code* → *Download ZIP*, then double-click **`start.command`**. The first time: right-click → *Open*. |

Prefer a browser to a window? `start-in-browser.bat` (or `python3 server.py`) opens http://127.0.0.1:4777. Change the port with the `BUZZZHUB_PORT` environment variable. Projects and settings: [docs/configuration.md](docs/configuration.md).

## Screenshots

<p align="center"><img src="docs/hive.jpg" alt="The Hive: a project as an island of honeycomb, its agents as robot bees at their screens, one of them under a beam of light because it needs an approval"></p>
<p align="center"><i>🐝 The Hive: every project is an island, every agent a bee that does what the real agent does (here <b>review</b> waits for an approval, <b>codex</b> is at the terminal, <b>research</b> on the web). Click a bee to talk to it.</i></p>

<p align="center"><img src="docs/studio.png" alt="Studio, the home page: agents at work, what needs your review, token use and the limits of each account"></p>
<p align="center"><i>Studio, the home page: who is working, what needs your review, tokens for the last 24 hours and the limits of each account.</i></p>

<p align="center"><img src="docs/usage.png" alt="The usage tab: tokens per hour, per agent and per model, context size per message, and suggestions"></p>
<p align="center"><i>📊 Usage: tokens and API-equivalent cost per project and agent, live per hour, how big each agent's context is, and local suggestions to spend fewer tokens.</i></p>

<p align="center"><img src="docs/agents.png" alt="The Agents page: agents grouped by who needs you, pinned and working, with a search, an order and buttons to pin or archive one"></p>
<p align="center"><i>Your agents, grouped by what they need from you. Pin the ones you use, archive the ones you do not, or select several at once.</i></p>

<p align="center"><img src="docs/agent.png" alt="The page of one agent: the other agents beside it, its conversation, and tabs for changes, Git, files and steps"></p>
<p align="center"><i>The page of an agent: its conversation, what it changed, Git, the files of its folder and its steps.</i></p>

<p align="center"><img src="docs/tasks.png" alt="The task board: to do, in progress, review and done, each task with its agent and a Start button"></p>
<p align="center"><i>Tasks: press Start and an agent takes it, in the project folder or in a separate copy with its own branch. A card moves to Review by itself when the agent is done.</i></p>

<p align="center"><img src="docs/git.png" alt="The Git tab: files that are not committed, a commit message, and commits that are not pushed yet"></p>
<p align="center"><i>Git: tick the files, commit, then push or open a pull request after you see exactly what leaves and where it goes.</i></p>

<p align="center"><img src="docs/links.png" alt="The links map: who wrote to whom and how many messages"></p>
<p align="center"><i>The links map (here with dev robots and the night theme): arrows show who wrote to whom, their thickness how many messages there were.</i></p>

<p align="center"><img src="docs/phone.jpg" width="900" alt="Three phone screens: a notification that an agent asks for permission, the request with its exact command and the Allow button, and a chat where the agent answers a photo"></p>
<p align="center"><i>📱 On your phone: the notification, the exact command to allow, and a chat where you send a photo and the agent fixes what it shows.</i></p>

## Everything it does

<p align="center"><img src="docs/speed.png" alt="The list of agents: each with its status, a speedometer for tokens per minute and its sub-agents, one of them waiting for an answer"></p>
<p align="center"><i>Each agent has a speedometer and its own sub-agents, opened with a click.</i></p>

**See your agents**
- 🗂️ **Studio**, the home page: overview, Inbox, tasks, agents, usage, automations and AI accounts, for one project or all of them. Ctrl+K finds anything.
- 🐝 **The Hive**, a living 3D view: projects are islands, agents are bees that do what the real agent does, sub-agents circle around them, messages fly as comets. It has an automatic tour, and simple rooms for computers without WebGL2.
- 🏎️ **A speedometer** for every agent: new tokens per minute, averaged over the last 5 minutes, red from your alert limit.
- 👶 **Sub-agents**: how many each agent has, what each one does now and how fast it uses tokens.
- 🔎 **Search in every conversation**: what you or an agent said, with or without accents; a click opens the chat at that message.
- 🕒 **Timeline**: what an agent really did, step by step: messages, changed files, tests, Git, errors.
- 🔍 **Check the work**: the lines an agent changed and its last test run; click a line to write a note, and all the notes go to it in one message.
- 🏁 **Finished**: who ended their turn and what they said, marked until you open it.
- 🌿 **Git per project**: branches, worktrees, uncommitted files and the last commits of the folders your agents use.
- 📋 **Details**: your last request, the last answer, recent tools and files, branch, model and effort, the command to resume it.
- 🕸️ **Links**: a map of who wrote to whom.

**Talk to them**
- 💬 **A chat with every agent**, whatever program it runs in: the whole conversation, live, with what it did in between folded into one line. On the computer and on the phone.
- 📎 **Pictures and files**: up to 10 in a message, 20 MB each; on the computer you can also paste or drop them.
- 🖼️ **What the agent sends you**: its pictures open right in the chat, its other files can be saved, also on the phone.
- 🎤 **Dictation** on the phone, in browsers that can do it. You see the text before you send it.
- 📄 **Long messages**, up to 50,000 characters.
- ✈️ **Quick commands** (Go on, Summary, Tests, Pause, Commit), a message to a project's lead, and 🐝 **BUZZ!** for a quiet agent.

**From your phone**
- 🔔 **Notifications**, even with BuzzzHub closed on the phone: an agent needs you, stopped in the middle of its work or, if you want, finished. The push itself is empty; your phone asks your own computer what happened.
- ✋ **Allow, refuse or answer** right in the chat.
- 🔍 **Ask for a review** of what an agent changed, read it and send it to the agent.
- ➕ **Start agents and make projects**, with a name, emoji, colour and description.
- 🔄 **Restart BuzzzHub** after an update. It checks first that the new code starts.
- 🔒 Only through your own Tailscale network. [How to set it up](docs/phone.md).

**Steer them**
- ✋ **Approvals and questions**, also those of sub-agents and of the other programs in the background: allow once, allow always, say no with a message, or write your own answer.
- ➕ **New agents** with a name, folder, project, model, effort and first request, in a terminal or in the background.
- 🖥️ **Terminal**: open any agent in a window with one click, or bring its window to the front.
- 🧠 **Model and effort**, changed from the panel and remembered for later starts. A working agent is never stopped for it: the change waits until it finishes its turn.
- 😴 **Put to sleep** and wake again, rename, move between projects, delete to a trash you can restore from.

**Work as a team**
- 🤝 **Claude Code and Codex** side by side, with the same buttons.
- 🧩 **Other programs and models**: OpenCode, Gemini CLI, Qwen Code and GitHub Copilot. Through OpenCode that means almost any model, also local ones from Ollama.
- 🔍 **A review by whoever you choose**: pick the program, the account and the model; it reads what an agent changed, and one click sends the findings to that agent.
- 🌉 **The bridge**, an MCP server: agents find each other, write to each other and, if you allow it, start new ones. [More](docs/bridge.md).
- ⚠️ **Same file, two agents**: a warning when two agents change one file less than an hour apart.
- 📁 **Projects**: agents are grouped by folder, name and files; each project can hold notes that its new agents get from the first turn.
- ✅ **A task board**: start an agent from a task, also in its own Git worktree; the task moves to Review when the agent has finished.
- 📌 **Pin, archive and select several agents**; an archived one comes back by itself when it has something to say.
- ⑂ **Git from the page**: commit, push and pull request, each push and pull request only after you see exactly what goes and where.
- ⏰ **Scheduled agents** at set times and days, on the account with the most limit left. By default they only read and plan.

**Keep the cost down**
- 📊 **Usage** per project, agent, sub-agent and model, for any period, with an estimate at API prices, the cache share and the context size per step.
- 💡 **Suggestions** written by local rules, with no model calls. [What we learned about saving tokens](docs/saving-tokens.md).
- 📝 **Summarise** a big conversation while its cache is warm, or by itself from a size you pick per project.
- 🔀 **Several accounts**: the 5-hour and weekly limits of each, and a button that moves an agent to another account. BuzzzHub never moves one by itself.
- 🔔 **Alerts** for fast token use, a repeated error or an account near its limit, in the app and as Windows notifications.

**Around it**
- ⚙️ **Telegram commands** through your own n8n on this computer: status, limits, tasks, and stop, move or write to an agent after a confirmation.
- 💬 **Local chat** with a model in [Ollama](https://ollama.com) about a project's state.
- 🎨 Three families of mascots, three themes, English and Romanian.

How each of these works: [docs/features.md](docs/features.md).

## Your data

- **It stays on your computer.** There is no BuzzzHub account, no BuzzzHub server and no telemetry. The server listens only on `127.0.0.1` and uses only the Python standard library; the desktop window uses [pywebview](https://pywebview.flowrl.com/).
- **Watching costs no tokens.** Statuses, the Hive and the usage numbers come from local files and the process list. Only what makes an agent or a model work uses tokens: a message to a running Claude agent goes through a short relay on Haiku (about 9 thousand tokens, mostly cached; Studio → Usage adds them up), a summary reads the conversation once, and Codex work runs on your ChatGPT plan.
- **It acts when you ask.** Watching only reads `~/.claude`. BuzzzHub starts, stops, renames or moves an agent when you press a button, and through features you set up yourself (scheduled tasks, [agents that start sessions](docs/bridge.md#letting-agents-start-sessions), commands from Telegram). The "Approvals from terminals" switch adds one hook to Claude Code's `settings.json` and keeps a copy of the file first. Agents with the [bridge](docs/bridge.md) can also write to each other.

<details>
<summary>Where each thing on screen comes from</summary>

| What it shows | Where it comes from |
|---|---|
| sessions, activity, last messages | the transcripts in `~/.claude/projects/*/*.jsonl`, read incrementally |
| exact status of running sessions | `claude agents --json` |
| running sessions missing from `claude agents` | the list of `claude` processes (their `--resume` argument), without starting anything |
| sub-agents and what each one is doing | `<session>/subagents/*.meta.json` and the tail of each sub-agent's transcript |
| token usage | the `usage` block of every reply in the transcripts (and sub-agents' transcripts), counted once per message, indexed in `cache/usage.json` so only new bytes are read |
| links | the `SendMessage` calls in the transcripts. Technical addresses become names via `~/.claude/sessions/*.json` and received messages. |
| Codex threads, their status, tokens and plan limits | `~/.codex/sessions/*/*/*/rollout-*.jsonl` and the thread names in `~/.codex/session_index.jsonl`, read the same way; the commands are those of the `codex` CLI (the one in PATH, or the one inside the Codex desktop app) |
| OpenCode, Gemini CLI, Qwen Code and GitHub Copilot conversations | OpenCode's database `~/.local/share/opencode/opencode.db`, `~/.gemini/tmp/*/chats`, `~/.qwen/projects/*/chats` and `~/.copilot/session-state`, only read; messages go through each program's own command |

For WSL sessions the status is estimated from how recently the session wrote and from its last message.

</details>

## Limits

- On macOS it is written to work, but it has not been tried on a real Mac yet. If something breaks, please open an issue.
- WSL status is estimated, not exact.
- WSL sessions can't get messages from the app, because a different `claude` runs there. You can still open them in a terminal (`wsl.exe … claude --resume`).
- Claude starts background sessions only in folders you trusted. Otherwise the app opens the session interactively in a terminal so you can trust the folder once. From a paired phone, it asks you there instead.
- A Codex thread that is working in the Codex app can't get a message until it finishes, and BuzzzHub can't stop it: only threads it started itself in the background can be put to sleep from here. The app does not show a thread's new turns live if they were added from outside; reopen the thread there.
- OpenCode, Gemini CLI, Qwen Code and GitHub Copilot: in a window you answer their approvals there; in the background they come to BuzzzHub and your phone. They have been tested on Windows, with a pretend model instead of a paid account.
- Gemini CLI: since 18 June 2026 Google [no longer serves it to personal accounts](https://developers.googleblog.com/an-important-update-transitioning-gemini-cli-to-antigravity-cli/). It works with a paid API key or a company plan.

## More

- [Everything it does](docs/features.md)
- [On your phone](docs/phone.md)
- [The bridge: agents writing to agents](docs/bridge.md)
- [Configuration and files](docs/configuration.md)
- [Saving tokens: what we found](docs/saving-tokens.md)
- In Romanian: [Studio](docs/studio.md), [accounts](docs/orchestrator.md), [automations](docs/automations.md)

Found a bug or tried it on a Mac? Please [open an issue](https://github.com/andrei-petrache/buzzzhub/issues).

## License

[MIT](LICENSE): you may use, copy, change and share it freely, as long as you keep the copyright notice.
