# Changelog

What changed in each version of BuzzzHub. The newest version is at the top.

## Unreleased

- **Faster chats, above all on the phone.** A conversation you opened recently shows at once, and only what is new is loaded. When you go to another chat, the loading of the old one stops.
- **Small pictures on the phone.** Big pictures in a chat are loaded as small copies, made on your computer (Windows) and kept in `cache/small` for 30 days; a tap opens the original.
- **📱 The phone on a weak network.** The page stays on the phone (only the page, never your data), so opening BuzzzHub asks one short question instead of loading 16 files. A request that hangs is given up after 15 seconds and asked again; before, it could hold a chat for minutes. When the computer cannot be reached, the phone says so and what to check; before, it kept showing old data without a word.

## 0.9.0 (2026-12-28): Studio, from task to pull request

- **A page for each agent.** On a wide screen, an agent in Studio now opens on its own page instead of a side panel: the other agents beside it (who needs you, who works, who has a new answer), and tabs for its **Conversation**, **Changes**, **Files** and **Steps**. The model, the account, moving and usage are under **Settings**. The browser's Back button and a reload keep your place; `Alt+↑ / ↓` goes to the next agent, `Alt+1…4` changes the tab, and `Ctrl+K` now works while you write too. On a narrow screen an agent opens as a conversation.
- **✅ Tasks that start agents.** Press Start on a task and choose each time: a new agent in the project folder, a new agent in a separate copy of the repository (its own Git worktree and branch, so agents do not get in each other's way), or an agent you already have. The card shows what its agent does now; the task moves to Review by itself when the agent has finished, with its last words and a button for its changes. Drag cards between columns, delete tasks. Also from the phone. The Inbox no longer asks whether a stopped agent's task is done.
- **⑂ Git from Studio.** A Git tab for each agent (also from the phone, and from a project's Git card): see what is not committed, tick the files, write the message and commit; push, get what is new, and open a pull request on GitHub (with the `gh` program). For the separate copy of a task: bring its work into the project's branch, then remove the copy. Before anything leaves the computer, a window says which commits go, to what address and branch, and whether the repository is public; if something changed since you looked, nothing is done. BuzzzHub never forces a push, and files that look like they hold passwords are left out until you tick them.
- **📌 A better list of agents.** Agents are grouped by what they need from you: who waits for you, pinned, at work, new answers, the others. Search by name, project, model, account or branch, or put them in order by time, name, tokens or context. **Pin** an agent to the top; **archive** one that is in the way, and it comes back by itself when it works again, needs you or says something new. **Select several** to pin, archive, put to sleep or move to another project at once. Computer and phone show the same pins and archive.
- **📁 Files.** See the files of the folder where an agent works, without leaving BuzzzHub: a tree, a search, coloured code, pictures. Click a line number to put that line in your message. Only to look at: nothing can be changed there, files that Git ignores are left out, and what is in files with passwords or keys is not shown.
- **Coloured code** in conversations, changes and files, with a Copy button on code blocks.
- **👤 AI accounts** is now a profile of everything you use, one card per account: email, plan (with its size, such as Max 5x), the 5-hour and weekly limits with the time left until each reset, a model's own weekly limit, when you subscribed, and how much its agents used. Write the price and a payment date once and it shows the next payment and what you pay a month in total. For Claude the next payment is estimated until you write it. The data comes from the official programs, with no tokens. OpenCode, Gemini CLI, Qwen Code and GitHub Copilot have a card too, filled in by you.
- **ChatGPT limits are read every few minutes**, as for Claude, not only after a Codex session. Plans with one 30-day limit now show it.
- **🧮 Tokens per project.** A project's overview shows what it used today, in 7 days, this month and in total, by day, week or month, and its biggest agents; the Usage page puts all projects side by side. An agent moved to another account or folder counts once, and the numbers stay after Claude Code deletes old transcripts.
- **💬 Side questions.** In the chat of a Claude Code or Codex agent, 💬 Ask aside (or `/btw …` in the message box) asks about its work without interrupting it and without adding to its conversation. BuzzzHub keeps the questions and answers of each agent, also for the phone.
- **🔊 Listen to the progress.** In an agent's chat, 🔊 Listen plays how it stands, what it waits for and its last answer; on the Overview, the Inbox and Agents, who waits for you, who works and who finished. No tokens: a voice of Windows makes the sound on your computer. On a phone it should also go on with the screen off, or through the car.
- **🔀 Move an agent from the phone** to another account or program (ⓘ in its chat → 🔀 Move), as on the computer. It goes on in the background, with no window. If the other account does not trust the folder yet, nothing is stopped or moved until you say so. An agent that was started in your home folder, where Claude starts nothing in the background, moves with its whole conversation too: it goes on in the folder of its project.
- **🔀 Move** says in the question how many tokens the new account will load.
- **🔓 Trust a folder from the phone.** Claude Code starts in the background only in folders you trusted, separately for each account, and until now you could say so only at the computer. When you start or move an agent from the phone, BuzzzHub shows the folder and the account and asks you; **I trust it, go on** saves the answer in that account's `.claude.json` and goes on. Only a paired phone can do it, never an agent, and never for your home folder.
- **Trust from the chat.** When a message sent from the phone is refused because the account does not trust the folder, the button to trust it is now in the conversation as well.
- **🎤 Dictation on the phone** no longer stops at the first pause: it listens until you tap 🎤 again or send, starts again by itself if the browser stops or hangs, and does not lose the last words. A new RO / EN button chooses the language you speak.
- **📁 A new project gets its own folder.** When you start an agent in a project and leave the folder empty, it works where the other agents of the project do; for the first one BuzzzHub makes a folder named after the project (`projects_dir` in `config.json`). From the phone, a missing first request is now said clearly.
- **Folders that moved.** If the folder of an old agent is gone (you moved it, or unplugged its disk), tell BuzzzHub the new place in `moved_folders` in `config.json`, and the agent continues there.
- **n8n and Telegram** cards show only while n8n runs. Options → Show n8n and Telegram brings them back.

Fixed and changed:

- The conversation stays at its end when pictures finish loading.
- The page's app manifest and icon were missing on the computer, so the browser could not keep BuzzzHub as an app.
- A new agent of a project whose agents were started in the home folder got that folder too, where Claude does not start in the background.
- With two pages open at once (the computer and the phone), reading the usage could fail now and then.
- In the demo, moving an agent to another project was written to your real settings.
- Notices no longer cover the message box, and one day is written "1 day ago".

## 0.8.0 (2026-12-25): Any program, any model

- **🧩 Other programs and models.** Besides Claude Code and Codex, BuzzzHub now shows and runs OpenCode, Gemini CLI, Qwen Code and GitHub Copilot CLI: status, chat, timeline, tokens and search, and you can write to them, start them, change their model, move work to or from them and schedule them. Through OpenCode that covers almost any model, also local ones. They are found by themselves when installed; keys and sign-ins stay in each program. Gemini CLI no longer works with personal Google accounts (Google's change of 18 June 2026), only with a paid API key or a company plan.
- **✋ Approvals for the other programs.** When OpenCode, Gemini CLI, Qwen Code or GitHub Copilot wants to run a command in the background, you now get the request in BuzzzHub and on your phone, as with Claude: allow, always allow, or say no with a message. Until now such commands were simply refused. In **Programs and models** you can choose for each program: ask me (the default), allow commands without asking, or refuse them.
- **🔍 Choose who reviews.** The review is no longer tied to Codex: pick the program, the Claude account and the model, for any agent, and keep the choice if you like. There is no default.
- **🔍 Reviews from the phone.** 🔍 in an agent's chat now also asks another program or model to review what the agent changed: choose who, start it, get a notification when it is over (if notifications are on), read it and send it to the agent.
- **A review survives a restart of BuzzzHub.** It goes on while BuzzzHub is closed, and its result is kept for 30 days in `cache/reviews`, or until you close it.
- **Pictures and files an agent sends you** (Claude Code's `SendUserFile`) now show in its chat, also on the phone: pictures as thumbnails that open on the whole screen, other files as downloads. Your own pictures open the same way. Only files the agent really sent can be opened, and no path leaves your computer.
- **Opus 5.6 and Sonnet 5.6** are in the list of models, and the usage estimate has their prices. Before, Opus 5.6 was counted at the higher price of Opus 5.

Fixed and changed:

- Gemini CLI can delete a conversation by itself when it is opened again; BuzzzHub now puts it back.
- When a review by Codex fails, you see the reason itself instead of the start of its log.
- The README and [docs/features.md](docs/features.md) now describe everything up to 0.7.0, with a new film.

## 0.7.0 (2026-12-24): Talk to every agent from your phone

- **A chat with every agent.** On the phone, tapping an agent opens its conversation, like a chat app: your messages, its whole answers, and what it did in between, folded into one line you can open. It updates by itself every few seconds. Write to the agent, wake one that sleeps, and answer its permission requests and questions right there. On the computer: "Open the chat" in the agent's panel. Works for Claude Code and Codex. Read from the agent's own transcript; only the messages you send use tokens.
- **Pictures and files in the chat.** 📎 adds up to 10 to a message (20 MB each), also from the phone; on the computer you can paste or drop them too. Big photos are made smaller first, which also removes the place they were taken. They stay on your computer, in `cache/attachments`, for 30 days, and the agent gets their paths. An agent that asks before reading outside its folder will ask you here too.
- **Notifications on the phone**, even with BuzzzHub closed: when an agent asks for permission or has a question and, if you want, when it finishes. Tap one to open that agent's chat. Studio → ⋯ Options → Notifications on this phone. The push that goes through Google, Apple or Mozilla is empty; your phone asks your own computer what happened. On an iPhone, add BuzzzHub to the Home Screen first.
- **A working agent is no longer stopped to change its model or effort.** The change waits until it finishes its turn. Before any restart BuzzzHub checks that the agent can start again; if not, it stops nothing and says why.
- A notice on the phone when an agent stops while it was working, or when it could not be started again.
- **Search in all conversations.** Search (Studio, top) also finds what you or an agent said, in any conversation, with or without accents; a click opens the chat at that message. The words are kept in `cache/search.db`, only on your computer.
- **Dictate a message** in the chat on the phone (🎤), in browsers that can do it. You see the text before you send it.
- **Long messages**: a chat message can have 50,000 characters (it was 8,000). Above 6,000 the agent gets the start and a file with the whole text.
- **New project from the phone**: in the menu, next to Projects, or while moving an agent. Editing and deleting projects stay on the computer.
- **Restart BuzzzHub from the phone** (⋯ Options), for example after an update. It checks first that the new code starts, and does not restart while an agent waits for your answer.
- **Simpler install on Windows.** `install.bat` finds Python even when it is not on PATH, offers to install it when it is missing, and keeps everything in a private `.venv` folder. Run it again any time to repair. The shortcut now also works in folders with letters like ș or ł.

Fixed and changed:

- Task descriptions and first requests hold 20,000 characters, and a text that is too long is announced instead of cut in silence. From the phone, an agent that cannot start because its folder is not trusted now says so clearly.
- The timeline now also shows the messages you wrote while the agent was working.
- An agent that Claude continues under a new id (it had unsaved work in a worktree) now keeps its project and its place in the list.
- An agent started in the background no longer appears under the wrong project: newer Claude Code versions give it another id than the one asked for.
- Writing to an agent that had been quiet for more than a day no longer answers, now and then, that the agent does not exist.

## 0.6.0 (2026-12-23): Check the work, see what happened, approve from anywhere

- **Check the work.** An agent's panel opens what it changed: the files, the changed lines, its last answer and its last test run, with a warning if files were changed after that run. Click a line to write a note; all the notes go to the agent in one message. Works for uncommitted files, whole branches, single commits, worktrees and WSL. Only read, no tokens until you send.
- **An approval from the phone that counts.** Claude never takes a message sent to a running agent as your approval, because it arrives through another session. The message now tells the agent to ask with a real question instead; you answer it in the Inbox with one tap, and that answer is yours. Agents started in a project know this from the beginning.
- **Timeline.** An agent's panel opens what it really did, step by step: requests, messages, sub-agents, changed files, tests, Git, errors. Filter it, and click a line for the command or the error. Read from the agent's own transcript, only when you open it.
- **The Overview starts with what matters:** what needs you, who finished (with the last answer, and a mark until you open it), who works now. Usage and limits moved to the side.
- **A project opens on its own overview, with its Git state:** the repositories and worktrees its agents use, uncommitted files, commits not pushed, the last commits. Only read, never fetched or changed. Folders inside WSL are read by the git installed there, if that distribution is running.
- A project's Git card also lists the worktrees where its agents changed files, not only the folders they were started in.
- **A speedometer for every agent.** It shows how many new tokens the agent and its sub-agents use per minute, averaged over the last 5 minutes; red begins at your alert limit. The agent's panel also says how much was only re-read from the cache or loaded again after a pause.
- **See an agent's sub-agents right in the list.** The line under an agent says how many it has and how many work now. Click it to see what each one does, how fast it uses tokens, and to answer the ones that wait for you.
- **Same file, two agents.** The Inbox says when two agents changed the same file less than an hour apart, with the full path. Before, it noticed only two edits at the very same moment. It learns from changes made after this update.
- The Inbox also says when a working agent has written nothing for 20 minutes, and when the agent of a task in progress has stopped.
- **A message to a running agent costs about 15 times less.** The short relay that carries it now loads only the tool it needs: about 9 thousand tokens instead of 130 to 175 thousand in our own use (Haiku, mostly cached).
- Studio → Usage says what BuzzzHub itself spent on carrying messages.

Fixed and changed:

- **Account limits are right after a manual reset.** When a limit was reset by hand in the middle of its window, BuzzzHub went on showing the old number, for example 100%, until the window ended. Now Claude's own later answer counts, also after BuzzzHub is restarted, and you are warned again if the limit runs low a second time.
- **An agent is no longer shown as blocked while only its sub-agents wait for you.** It keeps its real status, and every request has its own row in the Inbox, with the sub-agent's name. Before, only the oldest request was listed.
- An agent no longer stays on "Needs you" after Claude allowed the request by itself (auto mode): BuzzzHub now sees that the call already has its result.
- A request disappears within seconds when its agent was stopped, instead of staying up to 25 minutes.
- High token use is reported once an hour for the same agent or project, not every five minutes; an alert that becomes critical still comes at once. It now also counts new text that was left out together with context reloads.
- An agent that waits for your answer says "Needs you" instead of "Blocked".
- An agent's request or question can be answered only from BuzzzHub's own page: a plain command sent to the local address is refused.

## 0.5.0 (2026-12-22): The Hive, your phone and approvals in one place

- **🐝 The Hive, a living 3D view of your agents** (Studio → The Hive). It replaces the rooms of the classic view. Every project is an island of honeycomb and every agent a small robot bee that does on its cell what the real agent does: types in a terminal, edits, reads, searches the web, sleeps in its cocoon. Sub-agents circle around it, messages fly as comets, the jar in the middle fills with the tokens of the last 24 hours, and an agent that needs you stands under a beam of light. Click a bee for its panel, write to anyone from the bar at the bottom (`@` picks the agent), take the automatic tour (T). The light follows your clock. It works on a phone, uses no tokens and no downloaded libraries. The detailed usage report stays where it was; without WebGL2 you get the simple rooms.
- **✋ Approve agents that are open in a terminal, also from the phone.** Their permission requests and questions now show up in BuzzzHub while they stay in the window too; the first answer, there or here, counts. Agents opened by BuzzzHub do this by themselves from their next start. For the ones you open yourself, turn on Studio → Automations → Phone → Approvals from terminals, once, on the computer: it adds one hook to the Claude Code settings of each account and keeps a copy of the file from before. Nothing is approved by itself, and turning it off takes the hook out again.
- 💬 Quick commands in an agent's panel (Go on, Summary, Tests, Pause, Commit) and a Message button on a project page, which goes to the project's lead.
- 🔔 When an agent waits for your answer you get a Windows notice and, through n8n, a Telegram message with the link to answer. It names the agent and the tool, never the command.
- ← A back arrow on every page; the phone's Back button closes a window or the agent panel and goes back through pages instead of closing the app.

- **✋ Answer your agents from BuzzzHub, also from the phone.** When an agent BuzzzHub started in the background asks for permission (a command, a file edit) or asks you a question, it shows up first in the Inbox and in the agent's panel, with what it wants to run. You allow it once, allow it always for that kind of action, or say no with a message; for a question you pick an option or write your own answer. The browser tab shows how many agents wait. When nobody answers within 25 minutes, or BuzzzHub is closed, the agent asks the usual way.
- **📱 BuzzzHub on your phone** (Studio → Automations → Phone). Through [Tailscale](https://tailscale.com), your own private network, so nothing becomes public. You see the agents, tasks and limits, write to agents, start new ones in the background, and run scheduled tasks. Off by default; each phone is paired once with a code shown only on the computer and can be disconnected there. A phone cannot open windows on the computer, delete agents, move them, or change accounts, projects or connections. Setup: [docs/phone.md](docs/phone.md).
- **⏰ Scheduled tasks** (Studio → Automations, or ⏰ in the classic view). At set times and days BuzzzHub starts a new background agent with a request, in a project and a folder, on the account with the most limit left or on one you pick; it only reads and plans unless you allow edits. The agent gets the project card. BuzzzHub must be open: a run missed while it was closed still happens up to an hour late, a run waits while the previous one of the same task is still working, and each task shows its last runs.
- **Notes for a project's agents.** Each project has a text field, “Notes for its agents”. Every agent BuzzzHub starts in a project, from the interface or from another agent, gets a short project card from its first turn: the project, its folders and these notes. Agents started some other way can ask for it with the new `project_card` tool.
- **Agents land in the right project.** A shared folder no longer pulls every session that starts in it into one project. The files an agent reads and edits now count, a session called “review” follows its folder, and an agent started by another agent joins that agent's project when nothing else fits. The first start after this update reads all transcripts once more.
- Renaming an agent no longer fixes it in the project where it happens to be.
- Two changes saved to `config.json` at the same moment no longer undo each other.
- An agent started by another agent keeps its permission mode (for example read-and-plan) when you move it with a summary.
- Demo mode (`python server.py --demo`) has an approval you can answer; nothing runs.
- A shorter README, with the details in `docs/`.

## 0.4.0 (2026-12-20): Studio, several accounts and automations

**New**

- **Studio, the new home page.** An overview, an **Inbox** of what needs you, tasks, agents, usage, automations and accounts in one sidebar, with Ctrl+K search. The workshop, the links map and the detailed usage report stay in the classic interface, one click away.
- **Task board.** To do, In progress, Review and Done, kept on this computer in `tasks.local.json`. When two windows change the same task, the second save is refused instead of overwriting the first.
- **Orchestrator (Router in English): several Claude and ChatGPT accounts.** One folder per account, with its real 5-hour and weekly limits. Claude's come from the client's own `/usage` command, without tokens. Each agent shows the account that pays, and **New agent** lets you pick a Claude account.
- **🔀 Move an agent to another account.** Between Claude accounts the whole conversation moves. Otherwise a new agent goes on from a hand-over file made locally, without tokens, and takes the old one's place in the list. Only when you click and confirm.
- **Alerts** for fast token use (per agent and per project), for an agent that repeats the same error and for an account that reached its reserve. They also show as Windows notifications and can go to a webhook on this computer, such as a local n8n.
- **Commands from Telegram, through your own local n8n.** Status, limits, usage and new tasks; stop or move an agent, or send it a request, after a separate confirmation. Only for the projects and accounts you list.
- **Local chat about a project**, and shorter versions of long requests, with a model in Ollama on your computer.
- **MCP gateway.** GitHub (read-only), Chrome DevTools and a local n8n check for your agents, with only a fixed list of tools and a switch per client. For Windows; the MCP servers themselves are installed separately.
- **Agents can start sessions, if you allow it.** New bridge tools `list_accounts`, `start_agent` and `stop_agent`. Off by default; you turn it on and pick the one account agents may use in **Router**. At most 3 starts in 10 minutes and 5 open at once, read-and-plan mode by default, and a journal without the prompts.
- The usage figures separate new tokens from cache reads for the last 24 hours.

**Fixed**

- `config.json` could be read half written and taken for empty, and the next save would then lose your projects. It is now replaced in one step.
- The local server answers only under `127.0.0.1` or `localhost`. Before, a website that pointed its own domain at your computer could have read the data shown in BuzzzHub.
- The bridge says when a message did **not** reach a Codex thread, names the sender, and no longer limits replies to an agent that just wrote.
- The bridge refuses operations it does not know (before, they were treated as a message).
- Codex windows open again with the CLI from the desktop app.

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
