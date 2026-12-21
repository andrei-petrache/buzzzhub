"""Local n8n health and redacted event log. Never return the webhook URL to the browser."""
import json
import threading
import time
import urllib.parse
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path

import watch
import board
import remote_actions as remote

ROOT = Path(__file__).resolve().parent / "automation.local"
PRIVATE = ROOT.with_name("automation.private.json")
COMMANDS = {"status", "limite", "raport", "proiecte", "task", "action"}
controls = None
_lock = threading.Lock()
_health = {}


def record(kind, ok):
    with _lock:
        try:
            ROOT.mkdir(exist_ok=True)
            events = history()
            events.insert(0, dict(kind=kind, ok=bool(ok), at=int(time.time())))
            tmp = ROOT / "events.tmp"
            tmp.write_text(json.dumps(events[:40]), encoding="utf-8")
            tmp.replace(ROOT / "events.json")
        except OSError:
            pass


def history():
    try:
        rows = json.loads((ROOT / "events.json").read_text(encoding="utf-8"))
        return [dict(at=r["at"],kind=r["kind"],ok=r["ok"]) for r in rows
                if isinstance(r,dict) and isinstance(r.get('at'),int) and isinstance(r.get('kind'),str)
                and r["kind"] in COMMANDS|{"invalid","burn","loop","quota","ask"} and isinstance(r.get('ok'),bool)][:40]
    except (OSError,ValueError,TypeError):
        return []


def probe(cfg):
    url = watch.webhook(cfg)
    online = False
    if url:
        try:
            u = urllib.parse.urlsplit(url)
            with watch.local_opener().open(f"http://{u.netloc}/healthz",timeout=2) as res:
                online = res.status == 200 and json.loads(res.read(512)).get("status") == "ok"
        except (OSError,ValueError,AttributeError):
            pass
    with _lock:
        _health.update(configured=bool(url),online=online,checked=int(time.time()))


def snapshot():
    try:
        heart = json.loads((ROOT / "heartbeat.json").read_text(encoding="utf-8"))
        online = heart.get("online") is True and -5 <= time.time()-heart["ts"] <= 120
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        online = False
    with _lock:
        return dict(_health, events=history(), bot=online, enabled=PRIVATE.is_file())


def start(load_config, read, execute, port=None):
    global controls
    controls = remote.Controls(execute)
    def run():
        while True:
            try:
                probe(load_config())
            except Exception:
                with _lock:
                    _health.clear()
            time.sleep(30)
    threading.Thread(target=run, daemon=True).start()
    threading.Thread(target=worker, args=(read,board.update,port), daemon=True).start()


def report(command, projects, profiles, allowed):
    """Only allowlisted labels and aggregates. No paths, prompts, titles or addresses."""
    def visible(name, key):
        return name in allowed.get(key, []) and "zf" not in name.casefold()

    if command == "limite":
        lines = ["Limite consumate · 5 ore / 7 zile"]
        for p in profiles:
            if not visible(p["name"], "profiles"):
                continue
            def quota(slot):
                w = (p.get("windows") or {}).get(slot)
                if not w or w.get("stale") or w.get("used") is None:
                    return "—"
                reset = datetime.fromtimestamp(w["reset"]).strftime("%d.%m %H:%M") if w.get("reset") else ""
                return f'{w["used"]:.0f}%' + (" ↻ "+reset if reset else "")
            lines.append(p["name"]+" · "+quota("primary")+" / "+quota("secondary"))
        return "\n".join(lines+["— date indisponibile sau vechi"])
    lines = [{"status":"Starea agenților · sesiuni recente", "proiecte":"Proiecte personale",
              "raport":"Consum · ultimele 24 h, inclusiv cache"}[command]]
    for p in projects:
        if not visible(p["name"], "projects"):
            continue
        agents = p["agents"]
        active = sum(a.get("status")=="working" for a in agents)
        stuck = sum(a.get("status")=="stuck" for a in agents)
        usage = [a.get("usage") or {} for a in agents]
        if command == "raport":
            day = [u["day"] for u in usage if u.get("day")]
            if not day:
                continue
            count = sum(d["tok"] for d in day)
            info = f"{count:,} tokeni"
            if all("fresh" in d for d in day):
                info += f' · {sum(d["fresh"] for d in day):,} noi'
        elif command == "status":
            if not agents:
                continue
            loops = sum(bool((u.get("minute") or {}).get("loop")) for u in usage)
            info = f"{active} activi · {stuck} blocați · {loops} în buclă"
        else:
            info = f"{len(agents)} agenți · {active} activi"
        lines.append(p["name"]+" · "+info)
    return "\n".join(lines) if len(lines)>1 else "Nu există date disponibile în proiectele autorizate."


def handle(d, allowed, read, save, buttons):
    cmd = d.get("command")
    ts = d.get("ts")
    if not isinstance(cmd,str) or cmd not in COMMANDS or type(ts) is not int or not -5 <= time.time()-ts <= 18:
        return False, "Comandă necunoscută sau expirată."
    if cmd == "task":
        text = d.get("text")
        if not isinstance(text,str) or not text.strip() or len(text)>2000:
            return False, "Folosește /task urmat de o descriere de până la 2000 de caractere."
        if text.split()[0].casefold() == "@remote":
            if not controls:
                return False, "Controlul de la distanță nu este disponibil. Redeschide BuzzzHub."
            ok,reply,rows = controls.remote(text,read()[0],allowed)
            buttons.extend(rows)
            return ok,reply
        result = save(dict(title=" ".join(text.split())[:120],body=text.strip(),state="review"))
        if result.get("ok"):
            return True, "Sarcină creată în BuzzzHub → De verificat. Nu am pornit niciun agent."
        return False, "Nu am putut salva sarcina."
    projects,profiles=read()
    if cmd=="action":
        if not controls or not isinstance(d.get("text"),str):
            return False,"Redeschide BuzzzHub și cere /status."
        ok,text,rows=controls.action(d["text"],projects,profiles,allowed)
        buttons.extend(rows)
        return ok,text
    text=report(cmd,projects,profiles,allowed)
    if cmd=="status" and controls:
        eligible=[a for p in projects for a in p["agents"] if remote.eligible(a,allowed)]
        def priority(a):
            recent=(a.get("usage") or {}).get("minute") or {}
            return bool(recent.get("loop")), recent.get("burn",0)
        eligible.sort(key=priority,reverse=True)
        for a in eligible[:8]:
            text+="\n"+remote.label(a)
            buttons.append([row[0] for row in controls.buttons(a,profiles,allowed)])
        if len(eligible)>8:
            text+="\nButoanele acoperă primele 8 sesiuni după bucle și consum recent."
    return True,text[:3400]


def outgoing(alert, projects, profiles):
    if not PRIVATE.is_file():
        return None
    allowed=json.loads(PRIVATE.read_text(encoding="utf-8"))
    if alert.get("scope")=="project":
        return alert if remote.visible(alert["name"],allowed) else None
    if alert["kind"]=="quota":
        return alert if remote.visible(alert["name"],allowed,"profiles") else None
    sid=alert["key"].split(":")[1]
    a=next((a for p in projects for a in p["agents"] if a["id"]==sid),None)
    if not a or not remote.visible(a.get("project"),allowed):
        return None
    return dict(alert,name=a["project"]+" · #"+sid[:6],tool="instrument" if alert.get("kind")=="loop" else "",
                buttons=controls.buttons(a,profiles,allowed) if controls else [])


def process(path, read, save):
    try:
        if str(uuid.UUID(path.stem)) != path.stem or path.is_symlink():
            return
        claim = path.with_suffix(".processing")
        path.rename(claim)
    except (ValueError,OSError):
        return
    kind = "invalid"
    buttons=[]
    try:
        if claim.stat().st_size > 16384:
            raise ValueError()
        d = json.loads(claim.read_text(encoding="utf-8"))
        if isinstance(d,dict) and d.get("command") in COMMANDS:
            kind = d["command"]
        allowed = json.loads(PRIVATE.read_text(encoding="utf-8"))
        ok,text = handle(d,allowed,read,save,buttons)
    except Exception:
        ok,text = False,"Comanda nu a putut fi procesată."
    finally:
        claim.unlink(missing_ok=True)
    record(kind,ok)
    response = ROOT / "outbox" / path.name
    tmp = response.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(ok=ok,text=text,buttons=buttons)),encoding="utf-8")
    tmp.replace(response)


def tick(read, save):
    if not PRIVATE.is_file():
        return
    inbox = ROOT / "inbox"
    inbox.mkdir(parents=True,exist_ok=True)
    (ROOT/"outbox").mkdir(exist_ok=True)
    for path in list(inbox.glob("*.json"))[:20]:
        process(path,read,save)
    for folder,pattern in [(ROOT/"outbox","*.json"),(inbox,"*.processing")]:
        for old in folder.glob(pattern):
            if time.time()-old.stat().st_mtime>120:
                old.unlink(missing_ok=True)


def worker(read,save,port=None):
    while True:
        try:
            if port is not None and (ROOT.parent/"cache"/"port.txt").read_text().strip()!=str(port):
                return
            tick(read,save)
        except OSError:
            pass
        time.sleep(1)


if __name__ == "__main__":
    # Temporary compatibility worker. Exit when the desktop instance is upgraded or closed.
    port = int((ROOT.parent/"cache"/"port.txt").read_text())
    base = f"http://127.0.0.1:{port}"
    def request(endpoint, body=None):
        data = json.dumps(body).encode() if body else None
        req = urllib.request.Request(base+endpoint,data,{"Content-Type":"application/json","Origin":base})
        with watch.local_opener().open(req, timeout=8) as response:
            return json.load(response)
    def desktop():
        state = request("/api/state?days=1")
        return state["projects"],state["profiles"]
    def create(task):
        return request("/api/manage",dict(task,op="board"))
    while True:
        state = request("/api/state?days=1")
        if "automation" in state or "tasks" not in state:
            break
        del state
        for _ in range(60):
            tick(desktop,create)
            time.sleep(1)
