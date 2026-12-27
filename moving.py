"""Moving an agent to another account, always on the user's own click.

Claude -> Claude: the conversation file goes to the other account's home (same id, name and project) and the
client continues it there. Anything else (ChatGPT, the Claude app, or just to spend less): a hand-over file made
here from the transcript, with no tokens, and a new agent that starts from it.
"""
import hashlib
import json
import re
import shutil
import time
from collections import deque
from pathlib import Path

import codex
import routing

HERE = Path(__file__).resolve().parent
RELAY = HERE / "relay"
MAIN = Path.home() / ".claude"


# ---------------------------------------------------------------- the other Claude homes
def homes():
    """Homes of the extra Claude accounts (the default one is not in the list)."""
    try:
        return [p["home"] for p in routing.profiles() if p["engine"] == "claude" and p["home"] != MAIN.resolve()]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def busy_homes():
    """The extra homes that hold at least one conversation: only those can have running agents."""
    out = []
    for h in homes():
        try:
            if next((h / "projects").glob("*/*.jsonl"), None):
                out.append(h)
        except OSError:
            pass
    return out


def extra_env(a, cfg):
    """Variables for a client that works on this agent, on top of the normal ones."""
    out = {}
    if a.get("home"):
        out["CLAUDE_CONFIG_DIR"] = a["home"]
    if a.get("id") in (cfg.get("moved") or {}):
        out["CLAUDE_CODE_DISABLE_ACCOUNT_DIALOG"] = "1"   # "this session belongs to another account": already confirmed
    return out


def _json(path):
    try:
        d = json.loads(path.read_text(encoding="utf-8-sig"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def slug(folder):
    """The name Claude gives a folder under projects/."""
    return re.sub(r"[^A-Za-z0-9]", "-", str(folder))


def inherited(folder):
    """What an agent on another account keeps from the main one: permissions and hooks (the git guard among them),
    the compaction window and the project's memory. Nothing that can hold a key is read into it."""
    main = _json(MAIN / "settings.json")
    s = {k: main[k] for k in ("permissions", "hooks", "autoMode") if main.get(k)}
    win = (main.get("env") or {}).get("CLAUDE_CODE_AUTO_COMPACT_WINDOW")
    if win:
        s["env"] = {"CLAUDE_CODE_AUTO_COMPACT_WINDOW": str(win)}
    if at := memory(folder):
        s["autoMemoryDirectory"] = at
    return s


def memory(folder):
    """The memory folder that the main account keeps for the agents started in this folder, or None."""
    d = MAIN / "projects" / slug(folder) / "memory"
    return d.as_posix() if d.is_dir() else None


def scratch(prefix, data):
    """A settings file in relay/, named by its content."""
    body = json.dumps(data, sort_keys=True, ensure_ascii=False)
    RELAY.mkdir(exist_ok=True)
    f = RELAY / f"{prefix}-{hashlib.sha1(body.encode()).hexdigest()[:10]}.json"
    if not f.exists():
        f.write_text(body, encoding="utf-8")
    return str(f)


def bridge_flag():
    """The buzzzhub MCP server (messages between agents), as it is set up for the main account.
    With "=", because the option takes several values and would swallow the prompt after it."""
    m = (_json(Path.home() / ".claude.json").get("mcpServers") or {}).get("buzzzhub")
    if not isinstance(m, dict) or not m.get("command"):
        return []
    server = {k: m[k] for k in ("type", "command", "args") if k in m}
    return ["--mcp-config=" + scratch("mcp", {"mcpServers": {"buzzzhub": server}})]


def transfer(src: Path, home: Path):
    """Moves one closed conversation (transcript, sub-agents, file history) to another Claude home.
    The transcript goes first: if that fails nothing has changed."""
    old = src.parent.parent.parent
    dest = home / "projects" / src.parent.name / src.name
    if dest.exists() or dest.with_suffix("").exists():
        raise FileExistsError(str(dest))
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dest))
    for a, b in ((src.with_suffix(""), dest.with_suffix("")),
                 (old / "file-history" / src.stem, home / "file-history" / src.stem)):
        try:
            if a.is_dir() and not b.exists():
                b.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(a), str(b))
        except OSError:                              # old tool output or undo history: not needed to continue
            pass
    return dest


# ---------------------------------------------------------------- the hand-over file
ASKS, REPLIES, FILES, STEPS = 12, 3, 20, 12
EDITS = ("Edit", "MultiEdit", "Write", "NotebookEdit")


def _cut(s, n):
    s = str(s or "").strip()
    return s if len(s) <= n else s[:n].rstrip() + " […]"


def _middle(s, n):
    """Shortened in the middle: a summary ends with the current work and the next step."""
    s = str(s or "").strip()
    return s if len(s) <= n else s[:n * 2 // 5].rstrip() + "\n\n[…]\n\n" + s[-(n * 3 // 5):].lstrip()


class _Talk:
    """The last requests, for each turn only what the agent said at its end, and the steps of the turn it is in."""
    def __init__(self):
        self.asks, self.replies, self.last = deque(maxlen=ASKS), deque(maxlen=REPLIES), ""
        self.steps, self.open = deque(maxlen=STEPS), False

    def ask(self, text):
        self.asks.append(text)
        self.end()
        self.steps.clear()
        self.open = True

    def say(self, text):
        self.last = text

    def step(self, text):
        self.steps.append(_cut(" ".join(str(text).split()), 220))
        self.open = True

    def end(self):
        if self.last:
            self.replies.append(self.last)
        self.last = ""


def unfinished(path):
    """True if the last turn of a Claude conversation did not reach its end: it was working, or the limit stopped it.
    A turn the user stopped by hand counts as ended."""
    size, is_open = path.stat().st_size, False
    with open(path, "rb") as fh:
        fh.seek(max(0, size - 4_000_000))
        lines = fh.read().split(b"\n")
    for ln in lines:
        try:
            d = json.loads(ln)
        except ValueError:                           # also the first line, cut in the middle
            continue
        if d.get("isSidechain") or d.get("isMeta") or d.get("isCompactSummary"):
            continue
        m = d.get("message") or {}
        c = m.get("content")
        if d.get("type") == "assistant":
            is_open = bool(d.get("isApiErrorMessage")) or m.get("stop_reason") != "end_turn"
        elif d.get("type") == "user":
            text = c if isinstance(c, str) else " ".join(x.get("text") or "" for x in c or [] if isinstance(x, dict))
            result = isinstance(c, list) and any(isinstance(x, dict) and x.get("type") == "tool_result" for x in c)
            if text.startswith("[Request interrupted"):
                is_open = False
            elif result or (text.strip() and not text.lstrip().startswith("<")):
                is_open = True
    return is_open


def _note(files, path):
    if path and not re.search(r"[\\/]AppData[\\/]Local[\\/]Temp[\\/]", path):
        files.pop(path, None)
        files[path] = True                           # the latest change goes last


def read_claude(path, user_text):
    talk, files, summary = _Talk(), {}, ""
    with open(path, "rb") as fh:
        for ln in fh:
            kind = (b'"type":"user"' in ln, b'"type":"assistant"' in ln, b'"queued_command"' in ln)
            if not any(kind):
                continue
            try:
                d = json.loads(ln)
            except ValueError:
                continue
            if d.get("isSidechain") or d.get("isMeta") or d.get("isApiErrorMessage"):
                continue
            c = (d.get("message") or {}).get("content")
            if d.get("type") == "user":
                if d.get("isCompactSummary"):
                    summary = c if isinstance(c, str) else "\n".join(
                        x.get("text", "") for x in c or [] if isinstance(x, dict))
                    continue
                got = user_text(c)
                if got and got[0] == "you":
                    talk.ask(got[1])
            elif d.get("type") == "attachment":      # written while the agent was working
                got = user_text((d.get("attachment") or {}).get("prompt"))
                if got and got[0] == "you":
                    talk.ask(got[1])
            elif d.get("type") == "assistant" and isinstance(c, list):
                for x in c:
                    if not isinstance(x, dict):
                        continue
                    if x.get("type") == "text" and (x.get("text") or "").strip():
                        talk.say(x["text"])
                    elif x.get("type") == "tool_use":
                        i = x.get("input") or {}
                        f = i.get("file_path") or i.get("notebook_path")
                        if x.get("name") in EDITS:
                            _note(files, f)
                        talk.step(f"{x.get('name')}: " + str(f or i.get("description") or i.get("command") or
                                                             next((v for v in i.values() if isinstance(v, str)), "")))
                if (d.get("message") or {}).get("stop_reason") == "end_turn":
                    talk.open = False
    talk.end()
    return dict(steps=list(talk.steps) if talk.open else [], summary=summary,
                asks=list(talk.asks), replies=list(talk.replies), files=list(files)[-FILES:])


def read_codex(path):
    talk, files = _Talk(), {}
    with open(path, encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            if '"item_completed"' not in ln and '"task_complete"' not in ln and '"turn_aborted"' not in ln:
                continue
            try:
                p = json.loads(ln).get("payload") or {}
                it = p.get("item") or {}
            except (ValueError, AttributeError):
                continue
            if p.get("type") in ("task_complete", "turn_aborted"):
                talk.open = False
            elif it.get("type") in codex.ITEM_TOOL:
                talk.step(f"{codex.ITEM_TOOL[it['type']]}: {codex._item_text(it)}")
            if it.get("type") == "FileChange":
                for f in it.get("changes") or {}:
                    _note(files, f)
            elif it.get("type") in ("UserMessage", "AgentMessage"):
                txt = codex._content_text(it.get("content"))
                if txt and not txt.startswith("<"):
                    (talk.ask if it["type"] == "UserMessage" else talk.say)(txt)
    talk.end()
    return dict(steps=list(talk.steps) if talk.open else [], summary="",
                asks=list(talk.asks), replies=list(talk.replies), files=list(files)[-FILES:])


TEXT = {
    "en": dict(h="Hand-over from “{t}”", intro="Made by BuzzzHub from the conversation of another agent ({e}). You are now "
               "that agent: go on from its last step. What is recorded as done is done; do not repeat or recheck it.",
               folder="Folder", branch="Branch", full="Whole conversation (long: search in it, do not read it all)",
               s="Summary of the earlier part", a="What the user asked, oldest first", r="What the agent said at the end of its last turns",
               f="Files it edited, latest last (changes made by commands can be missing)", none="—",
               st="Steps of the turn that was cut short, the last one is where it stopped",
               go="You continue the work of the agent “{t}”. Read {f}: it holds everything you need. Go on straight away "
                  "from the point where it stopped. Do not redo or recheck what is done, do not read the old conversation "
                  "from the start, and do not write me a recap. Open a file only when the next step needs it. "
                  "If it was waiting for my answer or approval, I have not given it: ask me again, short. "
                  "If nothing is left open, say so in one line.",
               **{"in": "Claude now runs in the folder {there}, no longer in the home folder. Your work is still in {work}: use full paths."},
               on="You were moved to another account of mine in the middle of your work. Go on exactly from where you "
                  "stopped, without redoing or rechecking what is done. If you were waiting for my answer or approval, "
                  "I have not given it: ask me again, short."),
    "ro": dict(h="Predare de la „{t}”", intro="Făcut de BuzzzHub din conversația altui agent ({e}). Acum tu ești "
               "acel agent: continui de la ultimul lui pas. Ce e trecut ca făcut e făcut; nu repeta și nu reverifica.",
               folder="Folder", branch="Ramură", full="Conversația întreagă (lungă: caută în ea, nu o citi toată)",
               s="Rezumatul părții mai vechi", a="Ce a cerut utilizatorul, de la vechi la nou",
               r="Ce a spus agentul la sfârșitul ultimelor ture",
               f="Fișiere editate, ultimele la sfârșit (schimbările făcute prin comenzi pot lipsi)", none="—",
               st="Pașii turei întrerupte, ultimul e locul unde s-a oprit",
               go="Continui munca agentului „{t}”. Citește {f}: are tot ce îți trebuie. Mergi mai departe direct din "
                  "punctul în care s-a oprit. Nu reface și nu reverifica ce e gata, nu citi conversația veche de la "
                  "început și nu-mi scrie un rezumat. Deschide un fișier doar când îl cere pasul următor. Dacă aștepta "
                  "un răspuns sau un acord de la mine, nu l-am dat: întreabă-mă din nou, pe scurt. Dacă nu a rămas "
                  "nimic deschis, spune-o într-un rând.",
               **{"in": "Claude rulează acum din folderul {there}, nu din folderul personal. Lucrul tău e tot în {work}: folosește căi complete."},
               on="Te-am mutat pe alt cont al meu, în mijlocul lucrului. Continuă exact de unde ai rămas, fără să refaci "
                  "sau să reverifici ce e gata. Dacă așteptai un răspuns sau un acord de la mine, nu l-am dat: "
                  "întreabă-mă din nou, pe scurt."),
}


def handoff(a, path, user_text, lang, extra="", d=None):
    """Writes the hand-over file; returns (file, first message for the new agent). extra = what the user typed.
    d: what was said, when the conversation is another program's (engines.handoff) and path only names it."""
    cx = a.get("engine") == "codex"
    whole = d is None
    d = d or (read_codex(path) if cx else read_claude(path, user_text))
    if not (d["asks"] or d["replies"] or d["summary"]):
        raise ValueError("empty conversation")
    w = TEXT[lang]
    out = [f"# {w['h'].format(t=a['title'])}", "", w["intro"].format(e="Codex" if cx else "Claude" if whole else path), "",
           f"- {w['folder']}: {a.get('cwd') or w['none']}", f"- {w['branch']}: {a.get('branch') or w['none']}"] + ([f"- {w['full']}: {path}"] if whole else [])
    if d["summary"]:
        out += ["", f"## {w['s']}", "", _middle(d["summary"], 14000)]
    out += ["", f"## {w['a']}", ""] + [f"{i}. {_cut(x, 900)}" for i, x in enumerate(d["asks"], 1)]
    out += ["", f"## {w['r']}"] + ["\n" + _cut(x, 2500) for x in d["replies"]]
    if d["steps"]:
        out += ["", f"## {w['st']}", ""] + [f"- {x}" for x in d["steps"]]
    out += ["", f"## {w['f']}", ""] + ([f"- {x}" for x in d["files"]] or [w["none"]])
    folder = RELAY / "handoff"
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"{a['id'][:8]}-{time.strftime('%Y%m%d-%H%M%S')}.md"
    f.write_text("\n".join(out) + "\n", encoding="utf-8")
    return f, w["go"].format(t=a["title"], f=f) + ("\n\n" + extra if extra else "")
