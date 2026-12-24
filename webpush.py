"""Notifications on the phone. A push carries no text at all: it only wakes BuzzzHub's page on the phone, which then
asks this computer, over the private network, what happened. The notification service of the phone's browser (Google,
Apple, Mozilla or Microsoft) learns that something came, never what. Off until you turn it on, on the phone."""
import base64
import hashlib
import json
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import phone

FILE = Path(__file__).resolve().parent / "cache" / "push.json"
SERVICES = ("fcm.googleapis.com", "push.apple.com", "push.services.mozilla.com", "notify.windows.com")
KEEP = 900                      # s: news older than this is not shown
_lock = threading.Lock()
_news = []                      # the last events: {"n", "at", "key", "title", "body", "sid"}
_read_to = {}                   # device id -> the last n it was given
_n = 0

# ---------------------------------------------------------------- ECDSA on P-256, for the signature push services want
P = 2 ** 256 - 2 ** 224 + 2 ** 192 + 2 ** 96 - 1
N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
     0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)


def _add(a, b):
    if a is None or b is None:
        return a or b
    if a[0] == b[0]:
        if (a[1] + b[1]) % P == 0:
            return None
        m = (3 * a[0] * a[0] - 3) * pow(2 * a[1], -1, P)
    else:
        m = (b[1] - a[1]) * pow(b[0] - a[0], -1, P)
    x = (m * m - a[0] - b[0]) % P
    return x, (m * (a[0] - x) - a[1]) % P


def _mul(k, point=G):
    out = None
    while k:
        if k & 1:
            out = _add(out, point)
        point, k = _add(point, point), k >> 1
    return out


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def public(d):
    x, y = _mul(d)
    return _b64(b"\x04" + x.to_bytes(32, "big") + y.to_bytes(32, "big"))


def sign(d, data):
    z = int.from_bytes(hashlib.sha256(data).digest(), "big")
    while True:
        k = secrets.randbelow(N - 1) + 1
        r = _mul(k)[0] % N
        s = pow(k, -1, N) * (z + r * d) % N
        if r and s:
            return r.to_bytes(32, "big") + s.to_bytes(32, "big")


def token(d, endpoint, now=None):
    u = urllib.parse.urlsplit(endpoint)
    part = lambda o: _b64(json.dumps(o, separators=(",", ":")).encode())
    body = part({"typ": "JWT", "alg": "ES256"}) + "." + part(
        {"aud": f"{u.scheme}://{u.netloc}", "exp": int(now or time.time()) + 6 * 3600, "sub": "mailto:buzzzhub@example.com"})
    return body + "." + _b64(sign(d, body.encode()))


# ---------------------------------------------------------------- who gets them
def _load():
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
        if isinstance(d, dict) and 0 < int(d["key"], 16) < N and isinstance(d.get("subs"), list):
            return d
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return {"key": f"{secrets.randbelow(N - 1) + 1:064x}", "subs": []}


def _save(d):
    FILE.parent.mkdir(exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d), encoding="utf-8")
    tmp.replace(FILE)


def valid(endpoint):
    """Only the push services of the known browsers: a phone cannot make this computer call another address."""
    try:
        u = urllib.parse.urlsplit(endpoint if isinstance(endpoint, str) and len(endpoint) < 2000 else "")
        return (u.scheme == "https" and u.port in (None, 443) and u.username is None
                and any(u.hostname == s or (u.hostname or "").endswith("." + s) for s in SERVICES))
    except ValueError:
        return False


def manage(d, device):
    """push_key, push_on, push_off, push_test: only from a paired phone, about itself."""
    op, me = d.get("op"), str((device or {}).get("id") or "")
    if not me:
        return {"ok": False}
    if op == "push_test":
        ro = d.get("lang") == "ro"
        return {"ok": notify(f"test:{me}", "BuzzzHub", "Notificările merg." if ro else "Notifications work.", only=me, wait=True) > 0}
    with _lock:
        s = _load()
        mine = next((x for x in s["subs"] if x["device"] == me), None)
        if op == "push_key":
            _save(s)
            return {"ok": True, "key": public(int(s["key"], 16)), "on": bool(mine), "done": bool(mine and mine.get("done"))}
        if op == "push_on" and valid(d.get("endpoint")):
            s["subs"] = [x for x in s["subs"] if x["device"] != me] + [
                {"device": me, "endpoint": d["endpoint"], "done": d.get("done") is True}]
        elif op == "push_off":
            s["subs"] = [x for x in s["subs"] if x["device"] != me]
        else:
            return {"ok": False}
        _save(s)
    return {"ok": True}


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _post(endpoint, key):
    """The status of one push: no body, so nothing about your agents leaves this computer."""
    req = urllib.request.Request(endpoint, b"", {"TTL": str(KEEP), "Urgency": "high", "Content-Length": "0", "User-Agent": "BuzzzHub",
                                                 "Authorization": f"vapid t={token(key, endpoint)}, k={public(key)}"})
    try:
        with urllib.request.build_opener(_Stay()).open(req, timeout=15) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except (OSError, ValueError):
        return 0


def _deliver(subs, key):
    good, gone = 0, []
    for x in subs:
        code = _post(x["endpoint"], key) if valid(x.get("endpoint")) else 410
        good += 200 <= code < 300
        if code in (404, 410):                      # the phone's browser ended it
            gone.append(x["endpoint"])
    if gone:
        with _lock:
            s = _load()
            s["subs"] = [x for x in s["subs"] if x["endpoint"] not in gone]
            _save(s)
    return good


def notify(key, title, body, sid="", done=False, only=None, wait=False):
    """Wakes the phones that asked for this kind. Returns how many were reached (or tried, without waiting)."""
    global _n
    if not FILE.is_file():
        return 0
    paired = {x["id"] for x in phone.snapshot()["devices"]} if phone.snapshot()["on"] else set()
    with _lock:
        s = _load()
        subs = [x for x in s["subs"] if x["device"] in paired and (not done or x.get("done")) and only in (None, x["device"])]
        if not subs:
            return 0
        _n += 1
        _news.append({"n": _n, "at": time.time(), "key": key, "title": title, "body": body, "sid": sid, "to": [x["device"] for x in subs]})
        del _news[:-20]
    if wait:
        return _deliver(subs, int(s["key"], 16))
    threading.Thread(target=_deliver, args=(subs, int(s["key"], 16)), daemon=True).start()
    return len(subs)


def news(device):
    """What this phone was not shown yet; if nothing, the last one again (a push must always show something)."""
    me = str((device or {}).get("id") or "")
    with _lock:
        mine = [x for x in _news if me in x["to"] and time.time() - x["at"] < KEEP]
        new = [x for x in mine if x["n"] > _read_to.get(me, 0)] or mine[-1:]
        if new:
            _read_to[me] = max(_read_to.get(me, 0), new[-1]["n"])
    return [{k: x[k] for k in ("key", "title", "body", "sid")} for x in new[-4:]]


# ---------------------------------------------------------------- "finished"
_was = {}
_stopped = {}                                        # agent id -> when BuzzzHub stopped it on purpose


def expected(sid):
    """BuzzzHub itself stops this agent, because you asked."""
    _stopped[sid] = time.time()


def watch(agents, ro):
    """Called every few seconds with all agents: one that worked and now waits for you has finished its turn."""
    for a in agents:
        old, now = _was.get(a["id"]), a.get("status")
        _was[a["id"]] = now
        if old == "working" and now == "waiting" and not a.get("asks"):
            notify(f"done:{a['id']}", a["title"] + (" · " + a["project"] if a.get("project") and a["project"][0] != "@" else ""),
                   "A terminat. Te așteaptă." if ro else "Finished. It waits for you.", a["id"], done=True)
        if old == "working" and now == "sleeping" and time.time() - _stopped.get(a["id"], 0) > 180:
            notify(f"off:{a['id']}", a["title"] + (" · " + a["project"] if a.get("project") and a["project"][0] != "@" else ""),
                   "S-a oprit în timp ce lucra." if ro else "It stopped while it was working.", a["id"])
