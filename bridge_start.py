"""Sessions that agents start through the bridge (start_agent in buzz_mcp.py).

Off until the user turns it on in the interface, and only with the one account the user picked there: the bridge
cannot prove which agent is calling, so it does not try to compare accounts. Nothing here returns a path to a
profile, an e-mail or raw client output, and the journal never holds the prompt.
"""
import json
import subprocess
import threading
import time
from pathlib import Path

import accounts
import codex
import moving
import routing

JOURNAL = Path(__file__).resolve().parent / "cache" / "bridge-starts.jsonl"
ROOT = Path.home()
WINDOW, PER_WINDOW, MAX_OPEN = 600, 3, 5
GRACE = 120                     # s: a new session may not be listed yet
MAX_PROMPT = 8000
# The modes an agent may ask for, most restrictive first. The ones that skip approvals are never offered.
MODES = ("plan", "manual", "acceptEdits")
OFF = "dezactivat de utilizator (disabled by the user: BuzzzHub, Router / Orchestrator, “Let agents start sessions”)"
_lock = threading.Lock()

WHY = {"not_trusted": "this account has not trusted the folder yet; the user must open one session there from BuzzzHub "
                      "and confirm it",
       "no_claude": "Claude Code is not installed", "no_codex": "Codex is not installed",
       "start_failed": "the client did not answer in time or could not run",
       "not_started": "the client refused to start the session"}


# ---------------------------------------------------------------- the user's setting
def settings(cfg):
    s = cfg.get("bridge_start")
    s = s if isinstance(s, dict) else {}
    account = s.get("account") if isinstance(s.get("account"), str) else ""
    return {"on": s.get("on") is True and bool(account), "account": account}


def change(d):
    """New settings from the interface, or None when they are not valid."""
    on, account = d.get("on"), d.get("account")
    if type(on) is not bool or not isinstance(account, str) or (on and not account):
        return None
    if account and not any(p["name"] == account and startable(p) for p in _profiles()):
        return None
    return {"on": on, "account": account}


def _profiles():
    try:
        return routing.profiles()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def startable(p):
    """BuzzzHub starts Codex in the background only on its main account."""
    return p["engine"] == "claude" or p["home"] == codex.HOME.resolve()


# ---------------------------------------------------------------- journal
def journal():
    """Every line, oldest first. Raises OSError when the file is there and cannot be read: no limit without it."""
    try:
        lines = JOURNAL.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []
    out = []
    for line in lines:
        try:
            r = json.loads(line)
            if isinstance(r, dict) and type(r.get("t")) in (int, float):
                out.append(r)
        except ValueError:
            continue
    return out


def _write(event, **fields):
    JOURNAL.parent.mkdir(exist_ok=True)
    now = time.time()
    with open(JOURNAL, "a", encoding="utf-8") as f:
        f.write(json.dumps({"t": now, "time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
                            "event": event, **fields}, ensure_ascii=False) + "\n")


def snapshot(cfg):
    """For the interface."""
    try:
        last = [{k: r.get(k) for k in ("t", "event", "account", "folder", "title")}
                for r in journal() if r.get("event") in ("started", "failed")][-5:]
    except (OSError, ValueError):
        last = []
    return dict(settings(cfg), recent=last[::-1])


def open_count(rows, agents, live_known, now):
    """Sessions started here that still run. When it cannot be known, they count as open."""
    stopped = {r.get("id") for r in rows if r.get("event") == "stopped"}
    n = 0
    for r in rows:
        if r.get("event") != "started":
            continue
        age = now - r["t"]
        unsure = age < GRACE or (r.get("engine") == "claude" and not live_known and age < 86400)
        if (agents.get(r.get("id")) or {}).get("running") or (unsure and r.get("id") not in stopped):
            n += 1
    return n


def mode_of(sid):
    """The permission mode a Claude session was started with here, or None. It is kept when the session is woken."""
    r = _started(sid)
    return r.get("mode") if r and r.get("engine") == "claude" and r.get("mode") in MODES else None


def sandbox_of(sid):
    r = _started(sid)
    return sandbox_for(r.get("mode")) if r and r.get("engine") == "codex" else None


def sandbox_for(mode):
    return "workspace-write" if mode == "acceptEdits" else "read-only"


def given_mode(sid):
    """The mode a session was started with here, whatever the engine, or None."""
    r = _started(sid)
    return r.get("mode") if r and r.get("mode") in MODES else None


def moved(sid, engine, mode):
    """The user moved a session started here and a new one took its place: the new one keeps the mode. It is the
    user's from now on, so it does not count as open and stop_agent does not reach it."""
    try:
        _write("moved", id=sid, engine=engine, mode=mode)
    except OSError:
        pass


def _started(sid):
    try:
        return next((r for r in journal() if r.get("event") in ("started", "moved") and r.get("id") == sid), None)
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- accounts
def list_accounts(cfg):
    rows = routing.options()
    if rows is None:
        return {"ok": False, "error": "The accounts could not be read."}
    can = {p["name"] for p in _profiles() if startable(p)}
    chosen = settings(cfg)
    return {"ok": True, "start_enabled": chosen["on"], "accounts": [
        {"name": r["name"], "engine": r["engine"], "state": "paused" if r["paused"] else "on",
         "left_percent": None if r["left"] is None else round(r["left"]), "reserve_percent": r["reserve"],
         "resets_at": r["reset"],
         "can_start": chosen["on"] and r["name"] == chosen["account"] and r["name"] in can and _refused(r) is None}
        for r in rows]}


def when(ts):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(ts)) if ts else ""


def _refused(row):
    if row["paused"]:
        return f"The account “{row['name']}” is paused in BuzzzHub."
    if row["left"] is not None and row["left"] <= row["reserve"]:
        reset = f" It resets at {when(row['reset'])}." if row["reset"] else ""
        return (f"The account “{row['name']}” has no limit left for new sessions ({round(row['left'])}% left, "
                f"{row['reserve']}% kept in reserve).{reset}")
    return None


# ---------------------------------------------------------------- start and stop
def folder_of(value):
    """A real folder below the user's home, or None. Links are followed first, so they cannot lead out of it."""
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        return None
    try:
        given = Path(value.strip())
        if not given.is_absolute():
            return None
        folder = given.resolve(strict=True)
        inside = folder.relative_to(ROOT.resolve()).parts
    except (OSError, ValueError, RuntimeError):
        return None
    # Not the home folder itself, nor the folders where programs keep their logins and settings.
    if not inside or inside[0].startswith(".") or inside[0].casefold() == "appdata" or not folder.is_dir():
        return None
    return folder


def start(d, cfg, claude, new_agent, agents, live_known):
    """new_agent is the function behind ➕ New agent; agents() gives the current list by session id, and
    live_known() says whether Claude could be asked what runs."""
    no = lambda text: {"ok": False, "error": text}
    chosen = settings(cfg)
    if not chosen["on"]:
        return no(OFF)
    account, prompt = d.get("account"), d.get("prompt")
    if not isinstance(account, str) or not account.strip():
        return no("Give `account` (a name from list_accounts).")
    p = next((x for x in _profiles() if x["name"].casefold() == account.strip().casefold()), None)
    if not p:
        return no("No account with this name. Use list_accounts for the names.")
    if p["name"] != chosen["account"]:
        return no(f"Agents may start sessions only with the account the user picked: “{chosen['account']}”.")
    if not startable(p):
        return no("BuzzzHub can start Codex only on its main account.")
    folder = folder_of(d.get("project"))
    if not folder:
        return no(f"`project` must be the full path of an existing project folder below {ROOT}.")
    if not isinstance(prompt, str) or not prompt.strip():
        return no("Give `prompt`, the first task.")
    prompt = prompt.strip()
    if len(prompt) > MAX_PROMPT:
        return no(f"`prompt` has {len(prompt)} characters; the most is {MAX_PROMPT}.")
    if prompt.startswith(("-", "/", "!")) or "\0" in prompt:       # options, client commands, shell commands
        return no("`prompt` must be plain text: it cannot start with “-”, “/” or “!”.")
    mode = d.get("permission_mode") or MODES[0]
    if mode not in MODES:
        return no(f"`permission_mode` must be one of: {', '.join(MODES)}.")
    title = d.get("title") if isinstance(d.get("title"), str) else ""
    title = " ".join("".join(c if c.isprintable() else " " for c in title).split()).lstrip("-/ ")[:60].strip()
    title = title or f"{folder.name[:50]} {time.strftime('%H:%M')}".lstrip("-/ ")
    if p["engine"] == "claude" and str(claude or "").lower().endswith((".cmd", ".bat")):
        return no("Claude Code runs here through a .cmd file, which cannot take a task safely.")
    if not _lock.acquire(False):
        return no("Another session is starting right now; try again in a minute.")
    try:
        row = routing.inspect_profile(p, time.time())
        if why := _refused(row):
            return no(why)
        rows, now = journal(), time.time()
        recent = [r["t"] for r in rows if r.get("event") == "starting" and now - r["t"] < WINDOW]
        if len(recent) >= PER_WINDOW:
            wait = max(1, round((recent[-PER_WINDOW] + WINDOW - now) / 60))
            return no(f"At most {PER_WINDOW} sessions in {WINDOW // 60} minutes; try again in about {wait} min.")
        current = agents()
        if open_count(rows, current, live_known(), now) >= MAX_OPEN:
            return no(f"{MAX_OPEN} sessions started by agents are still open; stop one first (stop_agent).")
        if accounts.read(p, claude).get("kind") not in ("signed", "api"):
            return no(f"The account “{p['name']}” is not signed in.")
        line = dict(account=p["name"], engine=p["engine"], folder=str(folder), title=title)
        _write("starting", **line)          # before the launch: a start that cannot be written down does not happen
        cx = p["engine"] == "codex"
        home = None if cx or p["home"] == moving.MAIN.resolve() else str(p["home"])
        ok, code, params = new_agent(
            {"name": title, "folder": str(folder), "text": prompt, "engine": p["engine"], "background": True,
             "project": d.get("hub_project") or ""},
            "en", home, [] if cx else ["--permission-mode", mode], window=False,
            sandbox="workspace-write" if mode == "acceptEdits" else "read-only")
        if not ok:
            _write("failed", **line, code=code)
            return no(f"The session did not start: {WHY.get(code, 'unknown reason')}.")
        _write("started", **line, id=params.get("id"), mode=mode)
        return {"ok": True, "title": title, "id": params.get("id"), "account": p["name"], "permission_mode": mode,
                "limit_known": row["left"] is not None}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        return no("The start could not be completed: the account, the client or the journal did not answer as expected. "
                  "Check list_agents before you try again.")
    finally:
        _lock.release()


def stop(d, put_to_sleep):
    """Only sessions this bridge started. Works with the switch off too: stopping is always safe."""
    sid = d.get("id")
    try:
        mine = next((r for r in journal() if r.get("event") == "started" and sid and r.get("id") == sid), None)
        if not mine:
            return {"ok": False, "error": "Only a session started with start_agent can be stopped; give its session id."}
        ok, code, _ = put_to_sleep(sid)
        if not ok and code != "already_asleep":
            return {"ok": False, "error": f"The session was not stopped ({code})."}
        _write("stopped", id=sid, **{k: mine.get(k) for k in ("account", "engine", "folder", "title")})
        return {"ok": True, "title": mine.get("title"), "id": sid}
    except (OSError, ValueError):
        return {"ok": False, "error": "The journal could not be used."}
