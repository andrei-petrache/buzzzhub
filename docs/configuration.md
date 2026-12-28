# Configuration and files

[← Back to the README](../README.md)

## Configuration

On the first start the app creates `config.json` from `config.example.json`. It is in `.gitignore`, because it is your local setup.

```json
{
  "your_name": "Ana",
  "terminal": "auto",
  "shared_folders": [],
  "moved_folders": {},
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
- `projects_dir` (optional): where the folder of a new project is made when its first agent gets no folder. Without it: the first folder in `shared_folders` that exists, else `projects` in your home folder.
- `moved_folders`: for folders that are gone because you moved them or unplugged a disk, as `{"D:/work": "C:/Users/you/work"}`. An agent whose folder no longer exists continues in the new place (its subfolders too). BuzzzHub moves no files.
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

Upgrading from an older version? Its `proiecte.json` is copied into `config.json` on the first start (see [INSTALL.md](../INSTALL.md#upgrading-from-an-older-version)).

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
| `codex.py` | reads the Codex threads and runs the `codex` commands (messages, archive) |
| `engines.py` | the same for OpenCode, Gemini CLI, Qwen Code and GitHub Copilot |
| `acp_run.py` | runs one background message to one of these programs over the Agent Client Protocol and brings its permission requests to BuzzzHub |
| `reviews.py` | a review of an agent's changes by the program and model you choose; it runs as a process of its own, and the result is kept in `cache/reviews` |
| `buzz_mcp.py` | the bridge: an MCP server agents use to write to each other and to start sessions through BuzzzHub |
| `bridge_start.py` | the rules for sessions started by agents: the switch, the account, the limits, the journal |
| `accounts.py` / `routing.py` | the AI accounts: who is signed in, their limits, and starting a task on one of them |
| `moving.py` | moves an agent to another account, or writes its hand-over file |
| `watch.py` | the alerts, the Windows notifications and the webhook |
| `timeline.py` | one agent's timeline, read from its transcript when you open it |
| `gitinfo.py` | the Git state of a project's folders, only read |
| `review.py` | what an agent changed, for you to check; only read |
| `browse.py` | the files of the folder where an agent works; only read |
| `attachments.py` | the pictures and files you add to a message |
| `webpush.py` / `sw.js` | notifications on the phone: the signed, empty push, and what the phone shows |
| `thumbs.py` | small copies of big pictures for the phone, made by Windows, in `cache/small` |
| `search.py` | search in all conversations (SQLite, in `cache/search.db`) |
| `signals.py` | the rule about two agents changing the same file |
| `speech.py` | 🔊 Listen: turns the progress into words and, on Windows, into sound |
| `spent.py` | tokens per project and day, kept also after the transcripts are gone |
| `asides.py` | side questions to an agent (`/btw`), kept only by BuzzzHub |
| `board.py` / `board.js` | the task board: the tasks and how they follow their agents / the board in Studio |
| `gitwork.py` / `repo.js` | Git: the separate copy (worktree) of a task, commit, push, pull request, merge / the Git page |
| `marks.py` / `roster.js` | pinned and archived agents, kept in `marks.local.json` / the Agents page |
| `automation.py` / `remote_actions.py` | the commands that come through the local n8n, and their confirmations |
| `schedules.py` | scheduled tasks: when they are due, which account starts them, what ran |
| `local_chat.py` | the chat with a model in Ollama |
| `mcp_gateway.py` / `mcp_manager.py` | the MCP gateway: which tools your agents get, the switches and the call counts (never the content). For Windows; the MCP servers themselves are installed separately |
| `studio.js` / `studio.css` | Studio, the home page |
| `chat.js` / `chat.css` | the chat with one agent |
| `desk.js` / `desk.css` | the page of one agent in Studio |
| `code.js` | the colours of code |
| `hive.js` / `hive-gl.js` / `hive.css` | the Hive, the 3D view, and the small WebGL2 engine that draws it (no libraries) |
| `index.html` | the detailed usage report, the simple rooms for computers without WebGL2, and the parts Studio shares with it (no dependencies, SVG mascots, English and Romanian texts) |
| `demo.py` | made-up data for `--demo` |
| `make_icon.py` | draws the `buzzzhub.ico` / `buzzzhub.png` icon in code, with no libraries |
| `config.example.json` | the starting configuration |
