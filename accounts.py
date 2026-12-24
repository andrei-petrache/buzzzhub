"""Read only public client status, in memory. Never return credentials or raw account IDs."""
import json
import os
import re
import subprocess
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import routing
from usage import tag

_lock = threading.Lock()
_cache = {}
_pending = set()
TTL = 60
SIGNED_TTL = 600            # a login that works is asked again rarely: each check starts the client


LIMITS = Path(__file__).resolve().parent / "cache" / "limits.json"
LIMITS_TTL = 300            # s between two readings of the limits
_asked = {}
_LINE = re.compile(r"^Current (session|week \(all models\)): (\d+(?:\.\d+)?)% used(?:.*?resets (.+?))?\s*(?:\([^()]*\))?$", re.M)


_MODEL = re.compile(r"^Current week \((?!all models\))([^()\n]{1,40})\): (\d+(?:\.\d+)?)% used(?:.*?resets (.+?))?\s*(?:\([^()]*\))?$", re.M)


def reset_time(text, now):
    """'Dec 17, 5:40pm' or '5:40pm' (local time, no year) -> seconds."""
    m = re.fullmatch(r"(?:([A-Z][a-z]{2}) (\d{1,2}),? (?:at )?)?(\d{1,2})(?::(\d\d))?(am|pm)", (text or "").strip())
    if not m:
        return None
    here = datetime.fromtimestamp(now)
    hour = int(m[3]) % 12 + (12 if m[5] == "pm" else 0)
    try:
        if m[1]:
            month = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split().index(m[1]) + 1
            at = datetime(here.year, month, int(m[2]), hour, int(m[4] or 0))
            if at < here - timedelta(days=30):
                at = at.replace(year=here.year + 1)
        else:
            at = here.replace(hour=hour, minute=int(m[4] or 0), second=0, microsecond=0)
            if at < here:
                at += timedelta(days=1)
        return int(at.timestamp())
    except (ValueError, OverflowError, OSError):
        return None


def limits(text, now):
    out = {"observed": now}
    for kind, used, reset in _LINE.findall(text):
        at = reset_time(reset, now)
        if at or float(used) == 0:
            out["primary" if kind == "session" else "secondary"] = {
                "used_percent": float(used), "resets_at": at, "observed": now}
    own = [{"name": name, "used": float(used), "reset": reset_time(reset, now)} for name, used, reset in _MODEL.findall(text)]
    if own and len(out) > 1:
        out["models"] = own                     # a week of its own for one model
    return out


def keep(home, got):
    """Remembers an answer also for the next start: until the first new one, the old status line would be shown."""
    routing.reported[home] = got
    try:
        with _lock:
            LIMITS.parent.mkdir(exist_ok=True)
            tmp = LIMITS.with_suffix(".tmp")
            tmp.write_text(json.dumps(routing.reported.copy()), encoding="utf-8")
            tmp.replace(LIMITS)
    except OSError:
        pass


def restore():
    try:
        d = json.loads(LIMITS.read_text(encoding="utf-8"))
        for home, got in d.items():
            if isinstance(got, dict):
                routing.reported.setdefault(home, got)
    except (OSError, ValueError, AttributeError):
        pass


def read_limits(p, claude):
    """Claude's own /usage command: no request to a model, no tokens, works for every signed-in profile."""
    exe, env = routing.client(p, claude)
    r = subprocess.run([exe, "-p", "/usage", "--output-format", "json", "--no-session-persistence",
                        "--strict-mcp-config", "--setting-sources", "project", "--tools", ""],
                       env=env, cwd=p["home"], stdin=subprocess.DEVNULL, capture_output=True, timeout=60,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return limits(str(json.loads(r.stdout).get("result") or ""), time.time())


def read_codex(p, claude):
    """The same from the Codex client: a question about the account, not a request to a model."""
    exe, env = routing.client(p, claude)
    r = codex_status(exe, env, p["home"], limits_only=True)
    rate = r["rateLimits"]
    got = {"observed": time.time()}
    for key in ("primary", "secondary"):
        w = rate.get(key)
        if w:
            got[key] = dict(used_percent=w["usedPercent"], resets_at=w.get("resetsAt"),
                            window_minutes=w.get("windowDurationMins"), observed=got["observed"])
    credits = rate.get("credits") or {}
    if credits.get("hasCredits"):
        got["credits"] = "∞" if credits.get("unlimited") else str(credits.get("balance") or "")[:20]
    free = r.get("rateLimitResetCredits") or {}
    if free.get("availableCount"):
        ends = [c.get("expiresAt") for c in free.get("credits") or [] if type(c.get("expiresAt")) in (int, float)]
        got["free_resets"] = {"n": free["availableCount"], "until": min(ends, default=None)}
    return got


def poll(claude, force=None):
    """Reads the limits of each account in the background, every few minutes."""
    def refresh(p, key):
        try:
            got = (read_limits if p["engine"] == "claude" else read_codex)(p, claude)
            if routing.windows_of(got, time.time()):
                keep(key, got)
        except (OSError, ValueError, TypeError, AttributeError, subprocess.SubprocessError):
            pass
    try:
        rows = routing.profiles()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return
    for p in rows:
        key = str(p["home"])
        if lookup(p, claude).get("kind") != "signed":
            continue
        with _lock:
            if p["name"] != force and time.monotonic() - _asked.get(key, -LIMITS_TTL) < LIMITS_TTL:
                continue
            _asked[key] = time.monotonic()
        threading.Thread(target=refresh, args=(p, key), daemon=True).start()


_manual = threading.Lock()


def refresh_limits(claude):
    """Fetch current windows concurrently. Keep previous reports on failure."""
    from concurrent.futures import ThreadPoolExecutor
    if not _manual.acquire(blocking=False):
        return {"ok": False, "busy": True}
    def update(p):
        try:
            got = (read_limits if p["engine"] == "claude" else read_codex)(p, claude)
            if routing.windows_of(got, time.time()):
                keep(str(p["home"]), got)
                return True
        except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
            pass
        return False
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(update, routing.profiles()))
        return {"ok": any(results), "updated": sum(results), "total": len(results)}
    finally:
        _manual.release()


def codex_status(exe, env, home, limits_only=False):
    # Keep stdin open until the asynchronous reply arrives, then close only our own client.
    messages = [
        dict(id=1, method="initialize", params=dict(clientInfo=dict(name="buzzzhub", version="1.0"))),
        dict(method="initialized", params={}),
        dict(id=2, method="account/rateLimits/read", params={}) if limits_only else
        dict(id=2, method="account/read", params=dict(refreshToken=False)),
    ]
    with subprocess.Popen([exe,"app-server"], cwd=home, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)) as proc:
        timeout = threading.Timer(12, proc.kill)
        timeout.start()
        try:
            proc.stdin.write(b"".join(json.dumps(m).encode()+b"\n" for m in messages))
            proc.stdin.flush()
            for line in proc.stdout:
                msg = json.loads(line)
                if msg.get("id") == 2:
                    return msg["result"]
            raise ValueError("No account reply")
        finally:
            timeout.cancel()
            proc.stdin.close()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()


def plan_of(meta):
    """What the Claude client wrote down about the signed-in account, without its ids."""
    out = {}
    size = re.search(r"_max_(\d+x)$", str(meta.get("organizationRateLimitTier") or ""))
    if size:
        out["size"] = size[1]
    for k, name in (("subscriptionCreatedAt", "since"), ("displayName", "name")):
        if isinstance(meta.get(k), str) and meta[k]:
            out[name] = meta[k][:80]
    if type(meta.get("hasExtraUsageEnabled")) is bool:
        out["extra"] = meta["hasExtraUsageEnabled"]
    return out


def same(a, b):
    """Is it still the account the user saw? The details beside it may change."""
    return isinstance(b, dict) and all(a.get(k) == b.get(k) for k in ("kind", "email", "plan", "owner"))


def read(p, claude):
    more = {}
    exe, env = routing.client(p, claude)
    home = p["home"]
    if p["engine"] == "codex":
        result = codex_status(exe, env, home)
        a = result.get("account") or {}
        mail, plan, owner = a.get("email"), a.get("planType"), result.get("userId")
        kind = "api" if a.get("type") == "apiKey" else "signed" if a else "off"
    else:
        status = subprocess.run([exe,"auth","status","--json"], env=env, cwd=home, capture_output=True,
                                timeout=12, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        a = json.loads(status.stdout)
        mail, plan, owner = a.get("email"), a.get("subscriptionType"), None
        if type(a.get("loggedIn")) is not bool:
            raise ValueError("Incomplete Claude login status")
        kind = "off" if not a["loggedIn"] else "api" if a.get("authMethod") in ("api_key","apiKey") else "signed"
        config = Path.home()/".claude.json" if "CLAUDE_CONFIG_DIR" not in env else home/".claude.json"
        if mail and kind == "signed":
            try:
                meta = json.loads(config.read_text(encoding="utf-8-sig")).get("oauthAccount") or {}
                if meta.get("emailAddress") == mail and meta.get("organizationUuid") == a.get("orgId"):
                    owner = meta.get("accountUuid")
                    more = plan_of(meta)
            except (OSError, ValueError, AttributeError):
                pass
    if kind != "signed":
        return {"kind":kind}
    return {"kind":kind, "email":mail if isinstance(mail,str) and "@" in mail else None,
            "plan":plan if isinstance(plan,str) else None, "owner":tag(owner), **more}


def lookup(p, claude, force=False):
    key = (p["engine"],p["home"])
    def refresh():
        result = {"kind":"unknown"}
        try:
            result = read(p,claude)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
            pass
        finally:
            with _lock:
                # Retry a transient CLI failure without presenting it as a logout.
                if data and data.get("kind") == "signed" and result["kind"] in ("unknown","off"):
                    result = {"kind":"retry","previous":data.get("email")}
                _cache[key] = (time.monotonic(), result)
                _pending.discard(key)
    with _lock:
        at, data = _cache.get(key, (0,None))
        if force or data is None or time.monotonic()-at >= {"retry": 8, "signed": SIGNED_TTL}.get(data.get("kind"), TTL):
            if key not in _pending:
                _pending.add(key)
                threading.Thread(target=refresh,daemon=True).start()
            return data or {"kind":"checking"}
        return data


def attach(out, claude):
    try:
        profiles = routing.profiles()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        profiles = []
    by_name = {}
    for p in profiles:
        by_name[p["name"]] = lookup(p,claude)
    poll(claude)
    owners = {(p["engine"], by_name[p["name"]].get("owner")): p["name"] for p in profiles
              if by_name[p["name"]].get("owner")}
    rows = {r["name"]: r for r in out.get("profiles") or []}
    for row in list(rows.values()):
        for m in row.pop("elsewhere", []):           # sessions of the Claude app go to the account that pays
            payer = rows.get(owners.get(("claude", m.pop("payer"))))
            if payer:
                payer["agents"].append(m)
    for row in out.get("profiles") or []:
        row["account"] = by_name.get(row["name"], {"kind":"unknown"})
        engine = row["engine"]
        env, folder = ("CODEX_HOME",".codex") if engine == "codex" else ("CLAUDE_CONFIG_DIR",".claude")
        default = Path(os.environ.get(env) or Path.home()/folder).resolve()
        row["default"] = any(p["name"] == row["name"] and p["home"] == default for p in profiles)
    for group in out["projects"]:
        for a in group["agents"]:
            a["desktop"] = a.get("app") == "claude-desktop"
            if a["desktop"]:
                a["profile"] = owners.get(("claude", a.get("payer")))
            else:
                a["profile"] = next((p["name"] for p in profiles if p["engine"] == a["engine"]
                                     and tag(str(p["home"])) == a.get("profile_key")), None)
