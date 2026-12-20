"""One-time, in-memory Telegram buttons. The gateway authenticates the private chat.
Stop and move accept no agent identifiers from the transport. Steering (/task @remote) accepts only an
id prefix and a prompt, matched against allowlisted agents and sent after a separate confirmation.
"""
import re
import secrets
import threading
import time


def visible(name, allowed, key="projects"):
    return bool(name and name in allowed.get(key, []) and "zf" not in name.casefold())


def listed(a, allowed):
    return (a.get("engine") in ("claude","codex") and not a.get("wsl")
            and visible(a.get("project"),allowed) and visible(a.get("profile"),allowed,"profiles"))


def steerable(a, allowed):
    if (not listed(a,allowed) or a.get("status") not in ("waiting","sleeping") or a.get("asks")
            or a.get("desktop") or a.get("app")=="claude-desktop"
            or (a.get("compact") or {}).get("state")=="running"):
        return False
    # A running Claude can only be reached by name (else send would fork it); a running Codex is busy.
    return not a.get("running") or (a["engine"]=="claude" and bool(a.get("live_name")))


def eligible(a, allowed):
    return (a.get("running") and a.get("mode") == "background" and not a.get("wsl")
            and not a.get("desktop") and a.get("app") != "claude-desktop"
            and (a.get("job") or a.get("pid")) and visible(a.get("project"),allowed)
            and visible(a.get("profile"),allowed,"profiles"))


def targets(a, profiles, allowed):
    if a.get("engine") != "claude":
        return []
    return [p["name"] for p in profiles if p.get("engine")=="claude" and p["name"]!=a["profile"]
            and visible(p["name"],allowed,"profiles") and not p.get("paused")
            and (p.get("account") or {}).get("kind")=="signed" and p.get("left") is not None
            and p["left"]>p.get("reserve",10) and not p.get("busy") and p.get("windows")
            and all(not w.get("stale") for w in (p.get("windows") or {}).values())]


def signature(a):
    return tuple(a.get(k) for k in ("id","project","profile","engine","pid","job","cwd","status"))


def fresh_signature(a):
    """For steering: any new activity or restart since the confirmation was shown invalidates it."""
    return signature(a)+tuple(a.get(k) for k in ("running","mode","live_name","home","mtime","model","effort"))


def label(a):
    return f'{a["project"]} · {a["profile"]} · #{a["id"][:6]}'


REDACT = [(re.compile(p,f),r) for p,r,f in [
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|\Z)", "[secret]", re.S),
    (r"\b[a-z][a-z0-9+.-]*://\S+", "[link]", re.I),
    (r"(password|passwd|parol[aă]|secret|token|api[_-]?key|access[_-]?key|authorization|cookie)"
     r"[\w-]*[\"'`*]*\s*[:=][^\n]*", "[secret]", re.I),
    (r"\bbearer\s+\S+", "[secret]", re.I),
    (r"\b(sk-|gh[pousr]_|github_pat_|xox[abprs]-|AKIA|AIza|eyJ)[\w.-]{8,}", "[secret]", 0),
    (r"\b\d{6,}:[\w-]{30,}", "[secret]", 0),
    (r"[\w.+-]+@[\w-]+\.[\w.-]+", "[email]", 0),
    # Absolute paths may contain spaces: drop the rest of the line.
    (r"(\b[a-z]:[\\/]|\\\\|~[\\/]|(?<![\w.<])/(?=[\w.]))[^\n\"'`<>|]*", "[cale]", re.I),
    (r"[A-Za-z0-9+_=-]{32,}", "[secret]", 0),
]]


def sanitize(text):
    """Best effort: hides common secret shapes, addresses and absolute paths."""
    for pattern,repl in REDACT:
        text=pattern.sub(repl,text)
    return text


class Controls:
    def __init__(self, execute):
        self.execute = execute
        self.pending = {}
        self.lock = threading.Lock()

    def issue(self, title, a, dest="", confirm=False, kind="", data=None):
        token="bh:"+secrets.token_hex(16)
        with self.lock:
            now=time.monotonic()
            self.pending={k:v for k,v in self.pending.items() if v[0]>now}
            if len(self.pending)>=512:
                self.pending.pop(next(iter(self.pending)))
            sig=fresh_signature(a) if kind=="steer" else signature(a)
            self.pending[token]=(now+(60 if confirm else 600),sig,dest,confirm,kind,data)
        return {"text":title[:60],"callback_data":token}

    def buttons(self, a, profiles, allowed):
        if not eligible(a,allowed):
            return []
        short=a["id"][:6]
        rows=[[self.issue("Oprește · #"+short,a)]]
        for dest in targets(a,profiles,allowed)[:3]:
            rows.append([self.issue(f"#{short} → {dest}",a,dest)])
        return rows

    def remote(self, text, projects, allowed):
        """text: "@remote" (list) or "@remote SHORTID prompt" (ask to confirm)."""
        parts=text.split(maxsplit=2)
        every=[a for p in projects for a in p["agents"]]
        agents=[a for a in every if listed(a,allowed)]
        if len(parts)==1:
            lines,rows=["Agenți · /task @remote ID cerere"],[]
            agents.sort(key=lambda a:(not steerable(a,allowed),a.get("age",0)))
            for a in agents[:8]:
                # Codex ids start with a timestamp: lengthen the prefix until it is unique.
                n=6
                while n<len(a["id"]) and sum(b["id"].startswith(a["id"][:n]) for b in agents)>1:
                    n+=1
                short=a["id"][:n]
                lines.append(" · ".join([a["engine"],a["project"],a["profile"],"#"+short,
                    a.get("model") or "model ?",a.get("effort") or "efort ?",a.get("status") or "?"]))
                rows.append([self.issue("Ultimul răspuns · #"+short,a,kind="reply")])
            if len(agents)>8:
                lines.append(f"Afișez 8 din {len(agents)} sesiuni.")
            if not agents:
                return True,"Nu există agenți în proiectele și profilurile autorizate.",[]
            return True,"\n".join(lines)[:3400],rows
        prompt=parts[2].strip() if len(parts)==3 else ""
        short=parts[1].lstrip("#").lower()
        if len(short)<6 or not prompt:
            return False,"Folosește /task @remote ID cerere.",[]
        # "/" and "!" are client commands; a leading "-" would be read as a command line option.
        if prompt[0] in "/!-" or "\0" in prompt:
            return False,"Cererea nu poate începe cu /, ! sau -. Comenzile directe nu sunt permise.",[]
        found=[a for a in agents if a["id"].lower().startswith(short)]
        if len(found)!=1:
            return False,"ID necunoscut sau ambiguu. Trimite /task @remote.",[]
        a=found[0]
        if not steerable(a,allowed):
            return False,"Agentul nu este liber sau nu poate primi cereri de la distanță.",[]
        ok=self.issue("Trimite cererea",a,confirm=True,kind="steer",data=prompt)
        cancel=self.issue("Anulează",a,confirm=True,kind="cancel",data=ok["callback_data"])
        return True,(f"Trimit cererea de mai sus ({len(prompt)} caractere)?\n{label(a)}\n"
                     "Poate porni lucrul agentului. Confirmarea expiră în 60 s."),[[ok],[cancel]]

    def action(self, token, projects, profiles, allowed):
        with self.lock:
            entry=self.pending.pop(token,None)
        if not entry or entry[0]<=time.monotonic():
            return False,"Buton expirat sau folosit. Cere /status.",[]
        _,sig,dest,confirm,kind,data=entry
        if kind=="cancel":
            with self.lock:
                self.pending.pop(data,None)
            return True,"Anulat. Nu am trimis nimic.",[]
        every=[a for p in projects for a in p["agents"]]
        if kind=="reply":
            a=next((a for a in every if a["id"]==sig[0]),None)
            if not a or not listed(a,allowed):
                return False,"Sesiunea nu mai este disponibilă.",[]
            text=sanitize(a.get("last_text") or "") or "Nu există încă un răspuns."
            return True,label(a)+"\n"+text[:3000],[]
        steer=kind=="steer"
        current=fresh_signature if steer else signature
        a=next((a for a in every if current(a)==sig),None)
        if (not a or not (steerable if steer else eligible)(a,allowed)
                or (dest and dest not in targets(a,profiles,allowed))):
            return False,"Sesiunea sau contul s-a schimbat. Cere /status.",[]
        if not confirm:
            verb=("Mută conversația completă pe "+dest+" și permite reluarea lucrului") if dest else "Oprește agentul"
            return True,verb+"?\n"+label(a)+"\nOperația poate întrerupe lucrul. Confirmarea expiră în 60 s.",[
                [self.issue("Confirm mutarea" if dest else "Confirm oprirea",a,dest,True)]]
        with self.lock:
            self.pending={k:v for k,v in self.pending.items() if v[1][0]!=a["id"]}
        if steer:
            ok=self.execute(a,"",data)
            return ok,"Cerere trimisă." if ok else "Cererea nu a fost trimisă. Verifică în Studio.",[]
        ok=self.execute(a,dest)
        return ok,("Agent mutat." if dest else "Agent oprit.") if ok else "Operație nereușită. Verifică în Studio.",[]
