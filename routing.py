"""Opt-in local CLI profiles. No credentials or conversation transfers."""
import json
import http.client
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import codex
import usage

CONFIG = Path(__file__).with_name("profiles.json")
LOCK = threading.Lock()
started = {}
reported = {}                # home -> the limits the Claude client itself reported (accounts.poll)
workers = {}
MANAGED = Path.home() / ".buzzzhub-profiles"
LOCAL = threading.Lock()
# Local summary models, best first: the first one installed is used.
LOCAL_MODELS = ("gemma4:12b", "qwen3.5:9b", "llama3:latest")


def shorter(source, result):
    numbers = lambda s: set(re.findall(r"\d+(?:[.,]\d+)?%?", s))
    return bool(result and len(result) < len(source.strip()) and numbers(source) == numbers(result))


def brief(text):
    """Local only: (summary, model), or ("", ""). Never pull a model or follow a redirect."""
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 8000 or not LOCAL.acquire(False):
        return "", ""
    # A 12B model on a slow external disk needs over four minutes for its first load.
    conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=420)
    try:
        conn.request("GET", "/api/tags")
        res = conn.getresponse()
        if res.status != 200:
            return "", ""
        here = {m.get("name") for m in json.loads(res.read(500000))["models"] if not m.get("remote_host")}
        model = next((m for m in LOCAL_MODELS if m in here), None)
        if not model:
            return "", ""
        data = dict(model=model, stream=False, keep_alive="2m", prompt=text,
                    system="Shorten the task to one concise paragraph in the original language, at most half its length. "
                           "Preserve exact paths, numbers, prohibitions, requested actions and reporting instructions. "
                           "Do not solve it, infer new constraints, add headings, bullets or extra requirements.",
                    options={"temperature":0, "num_ctx":8192, "num_predict":600})
        if not model.startswith("llama3"):
            data["think"] = False       # thinking would use up num_predict
        conn.request("POST", "/api/generate", json.dumps(data), {"Content-Type":"application/json"})
        res = conn.getresponse()
        if res.status == 200:
            answer = json.loads(res.read(500000))
            if answer.get("done") and answer.get("done_reason") != "length":
                result = str(answer["response"]).strip()
                return (result, model) if shorter(text, result) else ("", "")
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, AttributeError):
        pass
    finally:
        conn.close()
        LOCAL.release()
    return "", ""


def client(p, claude):
    cx = p["engine"] == "codex"
    exe = codex.exe() if cx else claude
    if os.name != "nt" or not exe or Path(exe).suffix.lower() != ".exe" or not Path(exe).is_absolute():
        raise ValueError("Client unavailable")
    env = os.environ.copy()
    for k in ("OPENAI_API_KEY", "CODEX_API_KEY", "CODEX_ACCESS_TOKEN", "ANTHROPIC_API_KEY",
              "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK",
              "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY", "OPENAI_BASE_URL", "ANTHROPIC_BASE_URL",
              "CODEX_HOME", "CLAUDE_CONFIG_DIR", "CODEX_THREAD_ID"):
        env.pop(k, None)
    # Explicit CLAUDE_CONFIG_DIR changes the client's lookup of ~/.claude.json.
    if cx or p["home"] != (Path.home()/".claude").resolve():
        env["CODEX_HOME" if cx else "CLAUDE_CONFIG_DIR"] = str(p["home"])
    return exe, env


def save(rows):
    tmp = CONFIG.with_suffix(".tmp-" + uuid.uuid4().hex)
    tmp.write_text(json.dumps(rows, default=str, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(CONFIG)


def quota_setup(home):
    path = home / "settings.json"
    try:
        cfg = json.loads(path.read_text(encoding="utf-8-sig"))
        if "statusLine" not in cfg:
            return "missing"
        line = cfg.get("statusLine") or {}
        return "enabled" if "claude_quota.py" in line.get("command","") else "custom"
    except FileNotFoundError:
        return "missing"
    except (OSError,ValueError,AttributeError,TypeError):
        return "error"


def enable_quota(p):
    """Keep existing status lines intact. Only write to approved Claude homes."""
    home = p["home"]
    if p["engine"] != "claude" or (home != (Path.home()/".claude").resolve() and home.parent != MANAGED.resolve()):
        return False
    settings = home / "settings.json"
    if settings.is_symlink():
        return False
    if quota_setup(home) == "enabled":
        return True
    before = settings.read_bytes() if settings.exists() else None
    cfg = json.loads(before.decode("utf-8-sig")) if before is not None else {}
    if not isinstance(cfg, dict) or "statusLine" in cfg:
        return False
    python = Path(sys.executable)
    if python.name.lower() == "pythonw.exe":
        python = python.with_name("python.exe")
    script = Path(__file__).resolve().with_name("claude_quota.py")
    if not python.is_file() or not script.is_file() or any(c in str(python)+str(script) for c in '$`%"!'):
        return False
    cfg["statusLine"] = {"type":"command", "command":f'"{python.as_posix()}" "{script.as_posix()}"'}
    temp = home / ("settings-"+uuid.uuid4().hex+".tmp")
    if before is not None:
        (home/("settings.before-buzzz-"+uuid.uuid4().hex+".bak")).write_bytes(before)
    if (settings.read_bytes() if settings.exists() else None) != before:
        return False
    temp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(settings)
    return True


def manage(d, claude):
    with LOCK:
        try:
            rows = profiles()
            name, op = d["profile"].strip(), d["op"]
            p = next((x for x in rows if x["name"].casefold() == name.casefold()), None)
            if op == "profile_add":
                if p or not name.isprintable() or not 1 <= len(name) <= 48 or d["engine"] not in ("codex","claude"):
                    return False
                p = dict(name=name, engine=d["engine"], home=MANAGED / uuid.uuid4().hex, paused=True)
                rows.append(p)
            elif not p:
                return False
            if op == "profile_quota":
                return enable_quota(p)
            if op == "profile_login" and (p["home"].parent != MANAGED.resolve() or not p.get("paused")):
                return False
            if op in ("profile_login", "profile_check") or (op == "profile_pause" and d.get("paused") is False
                                                            and p["home"].parent == MANAGED.resolve()):
                exe, env = client(p, claude)
                cx = p["engine"] == "codex"
                if op != "profile_login":
                    args = ["login", "status"] if cx else ["auth", "status"]
                    result = subprocess.run([exe, *args], env=env, cwd=p["home"], timeout=15,
                                            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
                    if op == "profile_check" or result.returncode:
                        return result.returncode == 0
                else:
                    args = ["login"] if cx else ["auth", "login"]
                    subprocess.Popen([exe, *args], cwd=p["home"], env=env, creationflags=subprocess.CREATE_NEW_CONSOLE)
                    return True
            if op == "profile_pause" and type(d["paused"]) is bool:
                p["paused"] = d["paused"]
            elif op in ("profile_add","profile_edit"):
                folder = Path(d["folder"]).expanduser()
                tasks = d["tasks"]
                if (not folder.is_absolute() or folder.drive.startswith("\\\\") or not folder.is_dir()
                        or not isinstance(tasks, list) or not tasks or not set(tasks) <= {"code","review","plan"}
                        or type(d["reserve"]) is not int or not 0 <= d["reserve"] <= 99):
                    return False
                p.update(folder=folder.resolve(), tasks=tasks, reserve=d["reserve"])
                if op == "profile_add":
                    p["home"].mkdir(parents=True, exist_ok=False)
            else:
                return False
            save(rows)
            return True
        except (ValueError, KeyError, TypeError, OSError, AttributeError, subprocess.SubprocessError):
            return False


def profiles():
    if not CONFIG.exists():
        return []
    rows = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
    homes, names = set(), set()
    for p in rows:
        home = Path(p["home"]).expanduser()
        folder = Path(p["folder"]).expanduser()
        if (p["engine"] not in ("codex", "claude") or not isinstance(p["name"], str)
                or not p["name"] or p["name"].casefold() in names or not home.is_absolute()
                or type(p.get("reserve",10)) is not int or not 0 <= p.get("reserve",10) <= 99
                or not folder.is_absolute() or home.resolve() in homes
                or not home.is_dir() or not folder.is_dir()
                or not isinstance(p["tasks"], list) or not set(p["tasks"]) <= {"code", "review", "plan"}):
            raise ValueError("Invalid profile")
        names.add(p["name"].casefold())
        homes.add(home.resolve())
        p.update(home=home.resolve(), folder=folder.resolve())
    return rows


def merge(a, b):
    """What a session wrote (a) and what the client answered when it was asked (b), for one account.

    An idle terminal redraws its status line with an old number and a new time, so in the same window the time of a
    status line says nothing; "raised", when its number last went up, does. A number can also go down inside a window:
    the limit was reset by hand. Then only the client's answer knows."""
    out = {}
    for key in ("primary", "secondary", "spend"):
        both = []
        for r in (a, b):
            w = r.get(key) if isinstance(r, dict) else None
            if isinstance(w, dict) and type(w.get("used_percent")) in (int, float):
                both.append(dict(w, observed=w.get("observed", r.get("observed")) or 0))
        if len(both) == 2:
            x, y = both
            rx, ry = x.get("resets_at") or 0, y.get("resets_at") or 0
            if abs(rx - ry) <= 120:
                if x.get("raised", x["observed"]) <= y["observed"]:
                    pick = y
                else:
                    pick = max(both, key=lambda w: w["used_percent"]) if "raised" in x else x
                same = x["used_percent"] == y["used_percent"]
                both = [dict(pick, observed=max(x["observed"], y["observed"]) if same or pick is x else pick["observed"])]
            elif rx and ry:
                both = [x if rx > ry else y]
            else:                                   # one says "not started": the newer report is right
                both = [max(both, key=lambda w: w["observed"])]
        if both:
            out[key] = both[0]
    return dict(out, observed=max((w["observed"] for w in out.values()), default=0))


def windows_of(rate, now):
    windows = {}
    for key in ("primary","secondary","spend"):
        w = rate.get(key)
        if not isinstance(w,dict):
            continue
        used, reset = w.get("used_percent"), w.get("resets_at")
        observed = w.get("observed", rate.get("observed"))
        if used == 0 and reset is None and type(observed) in (float,int) and now-18000 < observed <= now:
            windows[key] = dict(used=0, reset=None, observed=observed, stale=now-observed>900)
            continue
        if not all(type(v) in (float,int) for v in (used,reset,observed)):
            continue
        if not (0 <= used <= 100 and now < reset < now+370*86400 and 0 < observed <= now):
            continue
        minutes = w.get("window_minutes")
        slot = {300:"primary",10080:"secondary",43200:"monthly"}.get(minutes,key) if type(minutes) is int else key
        if slot != "spend" and minutes and minutes not in (300,10080,43200):
            continue
        windows[slot] = dict(used=used, reset=reset, observed=observed, stale=now-observed>900)
    return windows


def remaining(rate, now):
    if rate.get("blocked") and 0 <= now - rate["observed"] <= 900:
        return 0
    windows = windows_of(rate,now)
    if not windows or any(w["stale"] for w in windows.values()):
        return None
    return min(100 - w["used"] for w in windows.values())


def inspect_profile(p, now):
    home = p["home"]
    cx = p["engine"] == "codex"
    paths = ((home / "sessions").glob("*/*/*/rollout-*.jsonl") if cx else
             (home / "projects").glob("*/*.jsonl"))
    rate, agents, elsewhere = {}, [], []
    for path in paths:
        try:
            st = path.stat()
            # Windows may retain the opening mtime while the CLI appends events.
            if st.st_mtime < now - 86400:
                cached = usage.INDEX.files.get(str(path))
                if not cached or (cached["off"] == st.st_size and
                                  max(cached["last"], cached.get("quota", {}).get("observed", 0)) < now - 900):
                    continue
            if cx:
                s = usage.INDEX.file(path, st)
                r = s.get("quota") or {}
                if r.get("observed", 0) > rate.get("observed", 0):
                    rate = r
                m = usage.minute(s, [], now)
            else:
                m = usage.INDEX.session(path, st)["minute"]
                s = usage.INDEX.files.get(str(path)) or {}
                if m["requests"] and s.get("app") == "claude-desktop":
                    # the Claude app has its own login: this session may be paid by another account
                    elsewhere.append(dict(m, session=path.stem[-12:], payer=s.get("payer")))
                    continue
            if m["requests"]:
                agents.append(dict(m, session=path.stem[-12:]))
        except OSError:
            continue
    if not cx and (home / "buzzz-quota.json").is_file():
        try:
            raw = json.loads((home / "buzzz-quota.json").read_text(encoding="utf-8"))
            rate = raw if isinstance(raw,dict) else {}
            for w in rate.values():
                if isinstance(w, dict):
                    w.setdefault("raised", 0)       # written before this was noted: unknown, so an answer goes first
        except (OSError, ValueError):
            rate = {}
    if not cx or str(home) in reported:
        blocked = rate.get("blocked") and 0 <= now - rate["observed"] <= 900
        rate = merge(rate, reported.get(str(home)))
        if blocked:
            rate["blocked"] = True
    windows = windows_of(rate,now)
    left = remaining(rate, now)
    # A previous report below reserve is still a reason to hold the profile until reset.
    floor = min((100-w["used"] for w in windows.values()),default=100)
    if floor <= p.get("reserve",10) and left is None:
        left = floor
    if not cx and left is None and now < p.get("valid_until", 0):
        left = p.get("remaining")
        if type(left) not in (int, float) or not 0 <= left <= 100:
            raise ValueError("Invalid quota")
    reset = next((w["reset"] for w in windows.values() if 100-w["used"] == left), None)
    occupied = any(proc.poll() is None and (folder == p["folder"] or name == p["name"])
                   for name, (folder, proc) in workers.copy().items())
    told = reported.get(str(home)) or {}
    own = [m for m in told.get("models") or [] if not m.get("reset") or m["reset"] > now]
    return dict(name=p["name"], engine=p["engine"], folder=str(p["folder"]), tasks=p["tasks"],
                models=own, credits=told.get("credits"), free_resets=told.get("free_resets"),
                occupied=occupied, windows=windows, quotaSetup=None if cx else quota_setup(home),
                paused=bool(p.get("paused")), managed=home.parent == MANAGED.resolve(),
                reserve=p.get("reserve",10), reset=reset, left=left, agents=agents, elsewhere=elsewhere,
                busy=occupied or bool(agents) or now - started.get(p["name"], 0) < 60)


def options():
    try:
        now = time.time()
        return [inspect_profile(p, now) for p in profiles()]
    except (ValueError, TypeError, KeyError, OSError, AttributeError):
        return None


def eligible(row, task, folder):
    return (row["folder"] == folder and task in row["tasks"] and not row["busy"]
            and not row.get("paused") and (row["left"] is None or row["left"] > row.get("reserve",10)))


def launch(d, claude):
    with LOCK:
        try:
            p = next(p for p in profiles() if p["name"] == d.get("profile"))
            row = inspect_profile(p, time.time())
            prompt = str(d.get("text") or "").strip()
            if (os.name != "nt" or not eligible(row, d.get("task"), d.get("folder"))
                    or row["engine"] != d.get("engine") or not prompt or len(prompt) > 8000
                    or prompt.startswith(("-", "/")) or "\0" in prompt):
                return False
            exe, env = client(p, claude)
            # Keep two orchestrated writers out of the same workspace.
            if any(proc.poll() is None and (folder == p["folder"] or name == p["name"])
                   for name, (folder, proc) in workers.items()):
                return False
            options = codex.window_flags() if row["engine"] == "codex" else []
            proc = subprocess.Popen([exe, *options, prompt], cwd=p["folder"], env=env,
                                    creationflags=subprocess.CREATE_NEW_CONSOLE)
            workers[p["name"]] = (p["folder"], proc)
            started[p["name"]] = time.time()
            return True
        except (ValueError, KeyError, TypeError, StopIteration, OSError, AttributeError):
            return False
