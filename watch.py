"""Alerts that also work with the BuzzzHub window minimised: an agent that burns tokens fast or meets the same error
again and again, an account at its reserve.

Reads the same local numbers as the dashboard, so it costs no tokens. It never stops an agent: that stays your choice.
"""
import json
import os
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

import repeats

FILE = Path(__file__).resolve().parent / "cache" / "alerts.json"
EVERY = 15                  # s between two checks
QUIET = 3600                # s before the same agent is reported again at the same level
KEEP = 20
DEFAULTS = {"limit": 50_000, "notify": True, "lang": "en"}
_lock = threading.Lock()
_history = None


def settings(cfg):
    got = cfg.get("alerts") if isinstance(cfg.get("alerts"), dict) else {}
    out = dict(DEFAULTS)
    if type(got.get("limit")) is int and got["limit"] > 0:
        out["limit"] = got["limit"]
    if type(got.get("notify")) is bool:
        out["notify"] = got["notify"]
    if got.get("lang") in ("ro", "en"):
        out["lang"] = got["lang"]
    return out


def history():
    global _history
    with _lock:
        if _history is None:
            try:
                rows = json.loads(FILE.read_text(encoding="utf-8"))
                _history = [r for r in rows if isinstance(r, dict) and r.get("key") and r.get("at")]
            except (OSError, ValueError, TypeError):
                _history = []
        return list(_history)


def _store(rows):
    global _history
    with _lock:
        _history = rows[:KEEP]
        try:
            FILE.parent.mkdir(exist_ok=True)
            FILE.write_text(json.dumps(_history, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass


def clear():
    """Empties the list, but remembers accounts already reported for the current window."""
    _store([dict(r, hidden=True) for r in history() if r.get("until", 0) > time.time()])


def find(projects, profiles, limit, now):
    """What is wrong right now: a list of alerts (no texts from conversations, only names and numbers)."""
    out, known = [], []
    for project in projects:
        rates = [((a.get("usage") or {}).get("minute") or {}).get("burn",0) for a in project["agents"]]
        name = project.get("name")
        if name and name!="@other" and sum(rates)>=limit and max(rates,default=0)<limit:
            critical = sum(rates)>=2*limit
            out.append(dict(kind="burn",scope="project",name=name,value=sum(rates),critical=critical,
                            key=f"team:{name}:{critical}",until=now+QUIET))
    rows = []
    for a in (a for p in projects for a in p["agents"]):
        m = (a.get("usage") or {}).get("minute") or {}
        known.append(a["id"])
        rows.append((a["id"], a["title"], m))
    for p in profiles or []:
        for m in p["agents"]:
            if not any(sid.endswith(m["session"]) for sid in known):
                rows.append((p["name"] + m["session"], p["name"] + " · " + m["session"], m))
        for slot, w in p["windows"].items():
            if not w["stale"] and 100 - w["used"] <= p["reserve"]:
                out.append({"key": f"quota:{p['name']}:{slot}:{int(w['reset'])}", "kind": "quota", "name": p["name"],
                            "slot": slot, "value": round(w["used"]), "until": w["reset"], "critical": w["used"] >= 100})
    for sid, name, m in rows:
        loop = m.get("loop")
        if loop:
            critical = loop["n"] >= 2 * repeats.WARN
            out.append({"key": f"loop:{sid}:{loop['key']}:{'critical' if critical else 'warning'}", "kind": "loop",
                        "name": name, "value": loop["n"], "tool": loop["tool"], "critical": critical,
                        "until": loop["at"] + repeats.WINDOW + 60})
        burn = m.get("burn", 0)
        if burn >= limit:
            critical = burn >= 2 * limit
            out.append({"key": f"burn:{sid}:{'critical' if critical else 'warning'}", "kind": "burn", "name": name,
                        "value": burn, "until": now + QUIET, "critical": critical})
    return out


def check(projects, profiles, cfg, now=None):
    """Adds what is new to the history and returns it. The same alert comes back only after its time is over."""
    now = now or time.time()
    old = history()
    fine = {f"quota:{p['name']}:{slot}:{int(w['reset'])}" for p in profiles or [] for slot, w in p["windows"].items()
            if w["reset"] and not w["stale"] and 100 - w["used"] > p["reserve"]}
    if any(r["key"] in fine and r.get("until", 0) > now for r in old):      # reset by hand: warn again next time
        old = [dict(r, until=now) if r["key"] in fine else r for r in old]
        _store(old)
    active = {r["key"] for r in old if r.get("until", 0) > now}
    worse = {k.replace(":critical", ":warning").replace(":True", ":False") for k in active}
    new = [dict(a, at=now) for a in find(projects, profiles, settings(cfg)["limit"], now)
           if a["key"] not in active | worse]       # after a critical alert, "still high" is no news
    if new:
        # an account alert must survive until its reset, even when many agents are reported after it
        rows = new + old
        rows.sort(key=lambda r: not (r["kind"] == "quota" and r["until"] > now))
        _store(sorted(rows[:KEEP], key=lambda r: -r["at"]))
    return new


def text(a, lang):
    ro = lang == "ro"
    if a["kind"] == "ask":                          # made in server.py, in the user's language
        return a["name"], a["detail"]
    if a["kind"] == "quota":
        slot = {"primary": "5 ore" if ro else "5 hours", "secondary": "7 zile" if ro else "7 days",
                "monthly": "30 de zile" if ro else "30 days"}.get(
            a["slot"], "cheltuieli" if ro else "spend")
        return a["name"], (f"Limita de {slot}: {a['value']}% consumat" if ro else f"{slot} limit: {a['value']}% used")
    if a["kind"] == "loop":
        return a["name"], (f"Aceeași eroare de {a['value']} ori ({a['tool']}). Verifică agentul." if ro
                           else f"The same error {a['value']} times ({a['tool']}). Check the agent.")
    n = f"{a['value']:,}".replace(",", "." if ro else ",")
    if a.get("scope")=="project":
        return a["name"], (f"{n} tokeni/min cumulat pe proiect. Verifică agenții în paralel." if ro
                           else f"{n} tokens/min across the project. Check concurrent agents.")
    return a["name"], (f"{n} tokeni noi în ultimul minut. Verifică agentul." if ro
                       else f"{n} new tokens in the last minute. Check the agent.")


TOAST = r"""
[void][Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$x = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent('ToastText02')
$t = $x.GetElementsByTagName('text')
[void]$t.Item(0).AppendChild($x.CreateTextNode($env:BUZZ_TITLE))
[void]$t.Item(1).AppendChild($x.CreateTextNode($env:BUZZ_BODY))
$id = '{1AC14E77-02E7-4E5D-B744-2E3D78CE3C1A}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show(
    (New-Object Windows.UI.Notifications.ToastNotification $x))
"""


def toast(title, body):
    """A Windows notification. The texts travel as environment variables: nothing in them can run."""
    if os.name != "nt":
        return False
    clean = lambda s: "".join(c for c in str(s) if c.isprintable())[:200]
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", TOAST], capture_output=True,
                           timeout=30, creationflags=subprocess.CREATE_NO_WINDOW,
                           env=dict(os.environ, BUZZ_TITLE="🐝 " + clean(title), BUZZ_BODY=clean(body)))
        return r.returncode == 0 and not r.stderr.strip()
    except (OSError, subprocess.SubprocessError):
        return False


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def local_opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())


def webhook(cfg):
    """`alert_webhook` in config.json: where alerts are also sent, e.g. a local n8n. Only an address on this computer."""
    url = cfg.get("alert_webhook")
    try:
        parts = urllib.parse.urlsplit(url) if isinstance(url, str) else None
        return url if (parts and parts.scheme == "http" and parts.hostname in ("127.0.0.1", "localhost")
                       and parts.username is None and parts.port != 0 and not parts.fragment) else ""
    except ValueError:
        return ""


def push(url, a, lang):
    """Sends one alert as JSON; like the list, it holds only names and numbers."""
    title, body = text(a, lang)
    data = json.dumps({"title": title, "text": body, "kind": a["kind"], "critical": bool(a.get("critical")),
                       **({"buttons":a["buttons"]} if a.get("buttons") else {})}).encode()
    try:
        if not webhook({"alert_webhook": url}):
            return False
        opener = local_opener()
        with opener.open(urllib.request.Request(url, data, {"Content-Type": "application/json"}), timeout=5) as r:
            return r.status < 300
    except (OSError, ValueError):
        return False


def start(read, load_config, on_delivery=None, prepare=None):
    """read() -> (projects, profiles)."""
    def run():
        while True:
            try:
                projects, profiles = read()
                cfg = load_config()
                new = check(projects, profiles, cfg)
                s = settings(cfg)
                if s["notify"]:
                    for a in new[:3]:
                        toast(*text(a, s["lang"]))
                url = webhook(cfg)
                if url:
                    for a in new[:3]:
                        payload = prepare(a,projects,profiles) if prepare else a
                        if not payload:
                            continue
                        ok = push(url, payload, s["lang"])
                        if on_delivery:
                            on_delivery(a["kind"], ok)
            except Exception:       # one bad read must not end the watch
                pass
            time.sleep(EVERY)
    threading.Thread(target=run, daemon=True).start()
