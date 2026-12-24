"""⏰ Scheduled tasks: at set times BuzzzHub gives a request to a new background agent, in a project and a folder,
on the account with the most limit left (or on the one the user picked).

The schedules live in config.json ("schedules"); what ran and when lives in cache/schedules.json."""
import json
import re
import threading
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import accounts
import bridge_start
import engines
import routing

STATE = Path(__file__).resolve().parent / "cache" / "schedules.json"
LATE = 3600            # s: a run missed while BuzzzHub was closed still happens up to an hour late, then it is skipped
MAX = 20               # schedules
MAX_TEXT = 4000
KEEP = 6               # runs remembered per schedule
MODES = ("plan", "acceptEdits")
_lock = threading.Lock()


def _short(s, n):
    return " ".join(str(s or "").split())[:n]


def clean(d, old=None, now=None):
    """A valid schedule from the form, or (None, error code)."""
    name = _short(d.get("name"), 60)
    text = str(d.get("text") or "").strip()
    hhmm = str(d.get("time") or "")
    days = d.get("days")
    folder = str(d.get("folder") or "").strip().strip('"')
    if not name:
        return None, "name_needed"
    if not text or len(text) > MAX_TEXT or text.startswith(("-", "/", "!")) or "\0" in text:
        return None, "sched_text"
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", hhmm):
        return None, "sched_time"
    if not isinstance(days, list) or not days or any(type(x) is not int or not 0 <= x <= 6 for x in days):
        return None, "sched_days"
    if not folder or not Path(folder).is_absolute() or not Path(folder).is_dir():
        return None, "no_folder"
    mode = d.get("mode") if d.get("mode") in MODES else "plan"
    return {"id": (old or {}).get("id") or uuid.uuid4().hex[:12], "name": name, "text": text, "time": hhmm,
            "days": sorted(set(days)), "folder": folder, "project": _short(d.get("project"), 40),
            "account": _short(d.get("account"), 48), "mode": mode, "on": d.get("on") is not False,
            # a schedule never runs for a time before it was made or changed
            "since": now or time.time()}, None


def slot(s, now):
    """The latest planned time not after now, as a timestamp (local time), or None."""
    h, m = map(int, s["time"].split(":"))
    day = datetime.fromtimestamp(now)
    for back in range(8):
        d = (day - timedelta(days=back)).replace(hour=h, minute=m, second=0, microsecond=0)
        if d.weekday() in s["days"] and d.timestamp() <= now:
            return d.timestamp()
    return None


def due(s, now, last):
    """(planned time, late) for a run not made yet, or (None, False). late: missed by more than LATE."""
    t = slot(s, now)
    if not s.get("on") or t is None or t <= max(last or 0, s.get("since", 0)):
        return None, False
    return t, now - t > LATE


def next_run(s, now):
    for ahead in range(1, 8 * 24 * 60 + 1, 60):        # hour steps are enough: slot() finds the exact minute
        t = slot(s, now + ahead * 60)
        if t and t > now and t > s.get("since", 0):
            return t
    return None


def pick(s, profiles, rows):
    """(profile, row) to start on, or (None, reason). Auto: the account with the most limit left; one whose limit is
    unknown comes after every account with a known limit."""
    ok = []
    for p in profiles:
        if s.get("account") and p["name"] != s["account"]:
            continue
        r = rows.get(p["name"])
        if not r or not bridge_start.startable(p) or bridge_start._refused(r):
            continue
        ok.append((p, r))
    if not ok:
        if s.get("account") and not any(p["name"] == s["account"] for p in profiles):
            return None, f"the account “{s['account']}” no longer exists"
        return None, "no account can start it now (paused, no limit left, or Codex outside its main account)"
    return max(ok, key=lambda pr: (pr[1]["left"] is not None, pr[1]["left"] or 0)), None


def run(s, claude, new_agent, is_signed=None):
    """Starts the agent now. Returns {"ok", "msg", "id"?, "account"?}."""
    now = time.time()
    if (s.get("account") or "").startswith("@"):         # one of the other programs, with its own sign-in
        engine = s["account"][1:]
        if engine not in engines.ENGINES or not engines.exe(engine):
            return {"ok": False, "msg": "its program is no longer installed", "account": engine}
        ok, code, params = new_agent(
            {"name": f"⏰ {s['name']}"[:60], "folder": s["folder"], "text": s["text"], "engine": engine, "background": True,
             "project": s.get("project") or "", "look": s["mode"] != "acceptEdits"}, "en", window=False)
        return {"ok": ok, "msg": "started" if ok else f"{code} {params.get('err') or ''}".strip(), "id": params.get("id"),
                "account": engines.name(engine)}
    profiles = bridge_start._profiles()
    try:
        rows = {p["name"]: routing.inspect_profile(p, now) for p in profiles
                if not s.get("account") or p["name"] == s["account"]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"ok": False, "msg": "the accounts could not be read"}
    p, why = pick(s, profiles, rows)
    if not p:
        return {"ok": False, "msg": why}
    p, row = p
    signed = is_signed or (lambda prof: accounts.read(prof, claude).get("kind") in ("signed", "api"))
    try:
        if not signed(p):
            return {"ok": False, "msg": f"the account “{p['name']}” is not signed in", "account": p["name"]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"ok": False, "msg": f"the account “{p['name']}” did not answer", "account": p["name"]}
    cx = p["engine"] == "codex"
    home = None if cx or p["home"] == bridge_start.moving.MAIN.resolve() else str(p["home"])
    ok, code, params = new_agent(
        {"name": f"⏰ {s['name']}"[:60], "folder": s["folder"], "text": s["text"], "engine": p["engine"],
         "background": True, "project": s.get("project") or ""},
        "en", home, [] if cx else ["--permission-mode", s["mode"]], window=False,
        sandbox=bridge_start.sandbox_for(s["mode"]))
    if not ok:
        return {"ok": False, "msg": bridge_start.WHY.get(code, code), "account": p["name"]}
    return {"ok": True, "msg": "started", "id": params.get("id"), "account": p["name"]}


# ---------------------------------------------------------------- what ran
def read_state():
    try:
        raw = json.loads(STATE.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except (OSError, ValueError):
        return {}


def _remember(sid, planned, result):
    st = read_state()
    e = st.setdefault(sid, {"last": 0, "runs": []})
    e["last"] = max(e.get("last", 0), planned or 0)
    if result is not None:
        e["runs"] = (e.get("runs", []) + [dict(result, t=time.time(), planned=planned)])[-KEEP:]
    try:
        STATE.parent.mkdir(exist_ok=True)
        tmp = STATE.with_suffix(".tmp")
        tmp.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
        tmp.replace(STATE)
    except OSError:
        pass


def tick(cfg, claude, new_agent, busy, now=None):
    """Runs what is due. busy(session id): the agent of the previous run is still working (then this run waits:
    two copies of the same job must not work in the same folder)."""
    now = now or time.time()
    with _lock:
        st = read_state()
        for s in (cfg.get("schedules") or [])[:MAX]:
            e = st.get(s["id"], {})
            t, late = due(s, now, e.get("last", 0))
            if t is None:
                continue
            if late:
                _remember(s["id"], t, {"ok": False, "msg": "missed: BuzzzHub was closed at that time"})
                continue
            prev = next((r.get("id") for r in reversed(e.get("runs", [])) if r.get("ok")), None)
            if prev and busy(prev):
                continue                              # tried again at the next tick, until LATE
            _remember(s["id"], t, None)               # first: a run that fails is not repeated every tick
            _remember(s["id"], t, run(s, claude, new_agent))


def snapshot(cfg, now=None):
    now = now or time.time()
    st = read_state()
    return [dict(s, next=next_run(s, now) if s.get("on") else None, runs=st.get(s["id"], {}).get("runs", []))
            for s in (cfg.get("schedules") or [])[:MAX]]


def save(cfg, d):
    """sched_save: add or change one schedule. Returns (ok, code, params)."""
    lst = cfg.setdefault("schedules", [])
    old = next((s for s in lst if s["id"] == d.get("id")), None)
    if d.get("id") and not old:
        return False, "not_found", {}
    if not old and len(lst) >= MAX:
        return False, "sched_many", {"n": MAX}
    s, err = clean(d, old)
    if not s:
        return False, err, {"dir": str(d.get("folder") or "")}
    if old:
        lst[lst.index(old)] = s
    else:
        lst.append(s)
    return True, "sched_saved", {"name": s["name"]}


def delete(cfg, sid):
    lst = cfg.get("schedules") or []
    s = next((x for x in lst if x["id"] == sid), None)
    if not s:
        return False, "not_found", {}
    lst.remove(s)
    return True, "sched_deleted", {"name": s["name"]}


def run_now(cfg, sid, claude, new_agent):
    s = next((x for x in cfg.get("schedules") or [] if x["id"] == sid), None)
    if not s:
        return False, "not_found", {}
    with _lock:
        r = run(s, claude, new_agent)
        _remember(sid, None, r)
    return (True, "sched_ran", {"name": s["name"], "account": r.get("account", "")}) if r["ok"] else \
        (False, "sched_failed", {"why": r["msg"]})


def start(load_config, claude, new_agent, busy, port_ok=lambda: True):
    def loop():
        while port_ok():
            try:
                tick(load_config(), claude, new_agent, busy)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                pass
            time.sleep(30)
    threading.Thread(target=loop, daemon=True).start()
