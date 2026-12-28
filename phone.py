"""📱 BuzzzHub on the phone, through the user's own private network (Tailscale).

BuzzzHub still listens on 127.0.0.1 only. `tailscale serve` on this computer passes the requests of the user's other
devices to it, under one private name (….ts.net). A request that came that way must carry the key of a paired phone,
and may do only what is listed in PATHS and OPS: nothing that opens a window here, deletes, signs in or changes who
has access. Off by default. The pairing code is shown only on the computer."""
import hashlib
import hmac
import json
import re
import secrets
import shutil
import subprocess
import threading
import time
from http.cookies import CookieError, SimpleCookie
from pathlib import Path

STATE = Path(__file__).resolve().parent / "cache" / "phone.json"
COOKIE = "__Host-buzzzhub"
KEEP = 90 * 86400               # s: a paired phone stays signed in
CODE_LIFE = 600                 # s
TRIES = 5                       # wrong codes, then a new one is needed
MAX_DEVICES = 5
MAX_BODY = 512 * 1024
NAME = re.compile(r"(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.){2,}ts\.net")
LOCAL = re.compile(r"(127\.0\.0\.1|localhost)(:\d+)?")
# what a proxy adds: a request with one of these is not from this computer, whatever name it gives
PROXIED = ("X-Forwarded-For", "X-Forwarded-Host", "X-Forwarded-Proto", "Forwarded", "Tailscale-User-Login",
           "Tailscale-Funnel-Request")
PATHS = {"/api/assign", "/api/move", "/api/send", "/api/sleep", "/api/compact", "/api/model"}
OPS = {"ask_answer", "board", "refresh_limits", "agent_new", "agent_edit", "sched_save", "sched_delete", "sched_run",
       "push_key", "push_on", "push_off", "push_test", "restart", "proj_create", "review", "review_send", "review_close",
       "btw", "btw_forget", "task_start", "agent_mark",
       "git_commit", "git_push", "git_pull", "git_pr", "git_merge", "git_remove"}
_lock = threading.Lock()
_code = {"hash": "", "until": 0, "tries": 0}


def _hash(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _read():
    try:
        d = json.loads(STATE.read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("devices"), list):
            return {"on": d.get("on") is True, "host": str(d.get("host") or ""),
                    "devices": [x for x in d["devices"] if isinstance(x, dict) and x.get("id") and x.get("hash")]}
    except (OSError, ValueError):
        pass
    return {"on": False, "host": "", "devices": []}


def _write(d):
    STATE.parent.mkdir(exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    tmp.replace(STATE)


# ---------------------------------------------------------------- who is asking
def origin(headers):
    """"local" (this computer), "phone" (the private name, through Tailscale) or None (refused)."""
    host = (headers.get("Host") or "").lower()
    proxied = any(headers.get(h) is not None for h in PROXIED)
    if LOCAL.fullmatch(host):
        return None if proxied else "local"
    if not proxied or headers.get("Tailscale-Funnel-Request") is not None:     # Funnel = the public internet
        return None
    d = _read()
    return "phone" if d["on"] and d["host"] and host in (d["host"], d["host"] + ":443") else None


def same_page(headers):
    """The request was made by BuzzzHub's own page, not by another site open on the phone."""
    return headers.get("Origin") == "https://" + _read()["host"]


def device(headers, now=None):
    """The paired phone this request comes from, or None."""
    try:
        got = SimpleCookie(headers.get("Cookie") or "").get(COOKIE)
    except CookieError:
        return None
    if not got or not got.value:
        return None
    now, h = now or time.time(), _hash(got.value)
    with _lock:
        d = _read()
        x = next((x for x in d["devices"] if hmac.compare_digest(str(x["hash"]), h)), None)
        if not x or now - x.get("created", 0) > KEEP:
            return None
        if now - x.get("seen", 0) > 300:
            x["seen"] = now
            try:
                _write(d)
            except OSError:
                pass
    return x


def allowed(path, body):
    return path in PATHS or path == "/api/manage" and str(body.get("op") or "") in OPS


# ---------------------------------------------------------------- pairing
def new_code(now=None):
    code = f"{secrets.randbelow(10 ** 8):08d}"
    with _lock:
        _code.update(hash=_hash(code), until=(now or time.time()) + CODE_LIFE, tries=0)
    return code


def pair(code, name, now=None):
    """Exchanges the one-time code for the key of a new phone: (key, None) or (None, error)."""
    now = now or time.time()
    code = re.sub(r"\D", "", code) if isinstance(code, str) else ""
    with _lock:
        if not _code["hash"] or now > _code["until"] or _code["tries"] >= TRIES:
            return None, "expired"
        _code["tries"] += 1
        if not hmac.compare_digest(_code["hash"], _hash(code)):
            return None, "wrong"
        _code["hash"] = ""
        d = _read()
        d["devices"] = [x for x in d["devices"] if now - x.get("created", 0) <= KEEP]
        if len(d["devices"]) >= MAX_DEVICES:
            return None, "many"
        key = secrets.token_urlsafe(32)
        d["devices"].append({"id": secrets.token_hex(6), "hash": _hash(key), "created": now, "seen": now,
                             "name": " ".join(str(name or "").split())[:40] or "telefon"})
        _write(d)
    return key, None


def cookie(key):
    return f"{COOKIE}={key}; Path=/; Max-Age={KEEP}; Secure; HttpOnly; SameSite=Lax"


# ---------------------------------------------------------------- settings, only from this computer
def snapshot():
    d = _read()
    return {"on": d["on"], "host": d["host"],
            "devices": [{k: x.get(k) for k in ("id", "name", "created", "seen")} for x in d["devices"]]}


def find_host():
    """This computer's private name, as Tailscale gives it: {"installed", "running", "host"}."""
    exe = shutil.which("tailscale") or r"C:\Program Files\Tailscale\tailscale.exe"
    if not Path(exe).is_file():
        return {"installed": False, "running": False, "host": ""}
    try:
        r = subprocess.run([exe, "status", "--json"], capture_output=True, timeout=10,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        s = json.loads(r.stdout.decode("utf-8", "replace"))
        host = str((s.get("Self") or {}).get("DNSName") or "").rstrip(".").lower()
        return {"installed": True, "running": s.get("BackendState") == "Running",
                "host": host if NAME.fullmatch(host) else ""}
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        return {"installed": True, "running": False, "host": ""}


def manage(d):
    op = d.get("op")
    if op == "phone_find":
        return dict(find_host(), ok=True)
    if op == "phone_code":
        return {"ok": True, "code": new_code()} if _read()["on"] else {"ok": False}
    with _lock:
        s = _read()
        if op == "phone_set":
            host = str(d.get("host") or "").strip().lower().removeprefix("https://").rstrip("/.")
            on = d.get("on") is True
            if on and not NAME.fullmatch(host):
                return {"ok": False, "error": "host"}
            s["on"] = on
            if on:
                s["host"] = host
            else:
                _code["hash"] = ""
        elif op == "phone_remove":
            s["devices"] = [x for x in s["devices"] if x["id"] != d.get("id")]
        else:
            return {"ok": False}
        try:
            _write(s)
        except OSError:
            return {"ok": False}
    return {"ok": True}


# ---------------------------------------------------------------- what an unpaired phone sees
MANIFEST = {"name": "BuzzzHub", "short_name": "BuzzzHub", "start_url": "/", "display": "standalone",
            "background_color": "#101116", "theme_color": "#101116",
            "icons": [{"src": "/buzzzhub.png", "sizes": "256x256", "type": "image/png"}]}
LOGIN = """<!doctype html><html lang="ro"><head><meta charset="utf-8"><title>BuzzzHub</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="theme-color" content="#101116">
<link rel="manifest" href="/manifest.json"><link rel="apple-touch-icon" href="/buzzzhub.png">
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#101116;color:#eee;font:16px system-ui}
form{width:min(320px,86vw);display:grid;gap:12px}input,button{font:inherit;padding:13px;border-radius:11px;border:1px solid #444;background:#191b22;color:#fff;box-sizing:border-box;width:100%}
#c{font-size:26px;letter-spacing:5px;text-align:center}button{background:#b5a2ff;color:#17121f;font-weight:700;border:0}p{color:#aaa;margin:0;line-height:1.45}#e{color:#ff9d9d;min-height:1.4em}</style></head>
<body><form><h1 style="margin:0">BuzzzHub</h1>
<p>Pe calculator: Automatizări → Telefon → „Cod nou”.<br>On the computer: Automations → Phone → “New code”.</p>
<input id="c" inputmode="numeric" autocomplete="one-time-code" maxlength="9" placeholder="00000000" aria-label="Cod / Code" required>
<input id="n" maxlength="40" value="Telefon" aria-label="Nume / Name"><button>Conectează / Connect</button><p id="e" role="alert"></p></form>
<script>document.querySelector('form').onsubmit=async ev=>{ev.preventDefault();const e=document.querySelector('#e');e.textContent='';
try{const r=await(await fetch('/api/pair',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code:document.querySelector('#c').value,name:document.querySelector('#n').value})})).json();
if(r.ok)return location.replace('/');
e.textContent={wrong:'Cod greșit. / Wrong code.',many:'Prea multe telefoane: deconectează unul. / Too many phones: remove one.'}[r.error]||'Codul a expirat: cere altul. / The code expired: get a new one.';}
catch(x){e.textContent='BuzzzHub nu răspunde. / BuzzzHub does not answer.';}};</script></body></html>"""
