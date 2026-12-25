"""🔊 The progress of an agent, or of all of them, as something to listen to: in the car, on a walk.

The words come from what BuzzzHub already shows (status, open requests, each agent's own last answer), so no tokens are
used. The sound is made on this computer by a voice of Windows; nothing is sent anywhere. Without such a voice the page
lets the phone or the browser read the text itself.
"""
import hashlib
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

DIR = Path(__file__).resolve().parent / "cache" / "speech"
KEEP = 86400
LONG, BRIEF, EACH = 4000, 260, 5      # characters of one agent's answer, of each in the overview; agents of a kind
_lock = threading.Lock()

_RO = re.compile(r"[ăâîșțşţ]|\b(?:și|si|sunt|este|pentru|care|acum|gata|nu|dar|din|cu|la|am|ai|fost|după|dupa)\b", re.I)
_EN = re.compile(r"\b(?:the|and|is|are|for|with|now|not|this|that|was|to|of|it|done|you)\b", re.I)


def language(text, default="en"):
    """ro or en, by the words of the text: agents often do not write in the language of the page."""
    ro, en = len(_RO.findall(text)), len(_EN.findall(text))
    return default if ro == en else "ro" if ro > en else "en"


# ---------------------------------------------------------------- Markdown -> words
_PIC = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u2300-\u23FF\uFE0F\u200D\u20E3]")


def _line(s):
    s = re.sub(r"\[([^\]\n]+)\]\([^)\s]+\)", r"\1", s)
    s = re.sub(r"https?://\S+", "link", s)
    # of a path only its last name: C:\a\b\file.py, src/app/file.py
    s = re.sub(r"(?:[A-Za-z]:|~|\.{1,2})?(?:[\\/][\w.@+-]+){2,}[\\/]?|\b[\w.-]+(?:[\\/][\w.-]+){2,}[\\/]?",
               lambda m: re.split(r"[\\/]", m[0].rstrip("\\/"))[-1], s)
    s = re.sub(r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b", "", s)      # commits
    s = re.sub(r"\s*(?:->|→|⇒)\s*", ", ", s)
    s = _PIC.sub("", re.sub(r"[*`#|>]+|(?<!\w)_+|_+(?!\w)", "", s))
    return re.sub(r"\s+", " ", re.sub(r"\(\s*\)", "", s)).strip()


def plain(text, tables=True):
    """What is worth hearing of an answer: no code blocks, tables row by row (or not at all), every item a sentence."""
    text = re.sub(r"^[ \t]*```.*?(?:^[ \t]*```[ \t]*$|\Z)", "", str(text or ""), flags=re.S | re.M)
    out = []
    for ln in text.split("\n"):
        ln = ln.strip()
        if re.fullmatch(r"\|[\s:|-]+\|", ln) or re.fullmatch(r"[-*_]{3,}", ln):
            continue
        if ln.startswith("|") and not tables:
            continue
        if ln.startswith("|"):
            ln = ", ".join(c for c in (x.strip() for x in ln.strip("|").split("|")) if c)
        ln = _line(re.sub(r"^(?:[-*•]|#{1,6})\s+", "", ln))
        if ln:
            out.append(ln if ln[-1] in ".!?:;…" else ln + ".")
    return "\n".join(out)


def cut(text, n):
    """The beginning, up to the end of a sentence."""
    if len(text) <= n:
        return text
    head = text[:n]
    ends = [m.end() for m in re.finditer(r"[.!?…](?=\s)", head) if not re.search(r"(?:^|\n)\d+\.$", head[:m.end()])]
    return head[:ends[-1]] if ends and ends[-1] > n // 4 else head.rsplit(" ", 1)[0] + "…"


# ---------------------------------------------------------------- what is said
def ago(sec, ro):
    m = max(0, int(sec // 60))
    if m < 1:
        return "chiar acum" if ro else "just now"
    n, one, many = (m, ("un minut", "a minute"), ("minute", "minutes")) if m < 60 else \
        (m // 60, ("o oră", "an hour"), ("ore", "hours")) if m < 1440 else (m // 1440, ("o zi", "a day"), ("zile", "days"))
    if not ro:
        return (one[1] if n == 1 else f"{n} {many[1]}") + " ago"
    return "acum " + (one[0] if n == 1 else f"{n} de {many[0]}" if n % 100 > 19 or n % 100 == 0 else f"{n} {many[0]}")


def _waits(r, ro):
    if r["kind"] == "approval":
        return ("Îți cere permisiunea pentru " if ro else "It asks your permission for ") + str(r.get("tool") or "?") + "."
    qs = " ".join(plain(q.get("question")) for q in r.get("questions") or [] if isinstance(q, dict))
    return ("Te întreabă: " if ro else "It asks you: ") + cut(qs, 400) if qs else "Te întreabă ceva." if ro else "It asks you something."


def one(a, answer, asks, now, default="en"):
    """(text, language) for one agent: how it stands, what it waits for, its last answer."""
    body = plain(answer[1]) if answer else ""
    lang = language(body, default)
    ro = lang == "ro"
    say = [_line(a["title"]) + "."]
    mine = [r for r in asks if r["sid"] == a["id"]]
    if mine:
        say += [_waits(r, ro) for r in mine[:3]]
    elif a.get("asks"):
        say.append("Te așteaptă în fereastra lui de pe calculator." if ro else "It waits for you in its window on the computer.")
    else:
        say.append({"working": ("Lucrează acum.", "It is working now."), "stuck": ("Pare blocat.", "It seems stuck."),
                    }.get(a["status"], ("Nu lucrează acum.", "It is not working now."))[not ro])
    if body:
        say.append((f"Ultimul mesaj, {ago(now - answer[0], ro)}." if ro else f"Its last message, {ago(now - answer[0], ro)}."))
        short = cut(body, LONG)
        say.append(short)
        if len(short) < len(body):
            say.append("Restul e în conversație." if ro else "The rest is in the conversation.")
    else:
        say.append("Nu a scris încă niciun răspuns." if ro else "It has not written an answer yet.")
    return "\n".join(say), lang


def everyone(agents, asks, now, default="en", name=None):
    """(text, language) for all agents, or those of a project: who waits for you, who works, who finished."""
    by = {a["id"]: a for a in agents}
    waits = [(by[r["sid"]], r) for r in asks if r["sid"] in by]
    own = {a["id"] for a, _ in waits}
    waits += [(a, None) for a in agents if a.get("asks") and a["id"] not in own]
    held = {a["id"] for a, _ in waits}
    recent = sorted((a for a in agents if a["id"] not in held), key=lambda a: a["age"])
    works = [a for a in recent if a["status"] in ("working", "stuck")]
    ended = [a for a in recent if a["status"] in ("waiting", "sleeping") and a.get("last_text") and a["age"] < 43200]
    lang = language(" ".join(str(a.get("last_text") or "") for a in works[:EACH] + ended[:EACH]), default)
    ro = lang == "ro"
    n = len(held)

    def count(k, one_, many):
        return one_ if k == 1 else many.format("Niciun" if ro and not k else "No" if not k else k)
    say = [("Progres" if ro else "Progress") + (f", {_line(name)}" if name else "") + "."]
    say.append(count(n, "Un agent te așteaptă." if ro else "One agent waits for you.",
                     ("{} agenți te așteaptă." if n else "{} agent nu te așteaptă.") if ro else
                     "{} agents wait for you." if n else "{} agent waits for you."))
    say.append(count(len(works), "Unul lucrează." if ro else "One is working.",
                     ("{} lucrează." if works else "{} agent nu lucrează.") if ro else
                     "{} are working." if works else "{} agent is working."))

    def who(a):
        return _line(a["title"]) + ("" if name or a.get("project") in (None, "@other") or a["project"] in a["title"]
                                    else (", la " if ro else ", on ") + _line(a["project"]))
    for a, r in waits[:EACH]:
        say.append(who(a) + ". " + (_waits(r, ro) if r else "Te așteaptă pe calculator." if ro else "It waits for you on the computer."))
    for a in works[:EACH]:
        t = cut(plain(a.get("last_text"), False), BRIEF)
        say.append(who(a) + ((" pare blocat. " if ro else " seems stuck. ") if a["status"] == "stuck" else " lucrează. " if ro else " is working. ") + t)
    if ended:
        say.append("Au terminat de curând:" if ro else "Finished recently:")
    for a in ended[:EACH]:
        say.append(f"{who(a)}, {ago(a['age'], ro)}. {cut(plain(a['last_text'], False), BRIEF)}")
    return "\n".join(s.strip() for s in say), lang


# ---------------------------------------------------------------- the sound
_PS = r"""$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]
$v=[Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.Language -like ($env:BUZZ_LANG+'-*') } | Select-Object -First 1
if(-not $v){ exit 3 }
$s=New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer; $s.Voice=$v
$op=$s.SynthesizeTextToStreamAsync([IO.File]::ReadAllText($env:BUZZ_IN))
$m=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
$k=$m.MakeGenericMethod([Windows.Media.SpeechSynthesis.SpeechSynthesisStream]).Invoke($null,@($op)); $k.Wait()
$f=[IO.File]::Create($env:BUZZ_OUT); [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($k.Result).CopyTo($f); $f.Close()
"""


def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=60,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), **kw).returncode == 0


def path(ref):
    """The sound with this name, or None. A name is only what make() gives out."""
    if not re.fullmatch(r"[0-9a-f]{24}\.(?:mp3|wav)", str(ref or "")):
        return None
    f = DIR / ref
    return f if f.is_file() else None


def make(text, lang):
    """The name of the sound file, or None when this computer has no voice for the language."""
    if os.name != "nt" or not text:
        return None
    key = hashlib.sha256(f"{lang}\n{text}".encode("utf-8")).hexdigest()[:24]
    with _lock:
        for ext in (".mp3", ".wav"):
            if path(key + ext):
                return key + ext
        words, wav, mp3 = DIR / (key + ".txt"), DIR / (key + ".part.wav"), DIR / (key + ".part.mp3")
        try:
            DIR.mkdir(parents=True, exist_ok=True)
            for f in DIR.iterdir():
                if time.time() - f.stat().st_mtime > KEEP:
                    f.unlink()
            words.write_text(text, encoding="utf-8")
            if not _run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _PS],
                        env=dict(os.environ, BUZZ_LANG=lang, BUZZ_IN=str(words), BUZZ_OUT=str(wav))) or not wav.is_file():
                return None
            ff, got = shutil.which("ffmpeg"), wav              # ten times smaller for the phone, when ffmpeg is there
            try:
                if ff and _run([ff, "-v", "error", "-y", "-i", str(wav), "-ac", "1", "-b:a", "48k", str(mp3)]):
                    got = mp3
            except (OSError, subprocess.SubprocessError):
                pass
            os.replace(got, DIR / (key + got.suffix))
            return key + got.suffix
        except (OSError, subprocess.SubprocessError):
            return None
        finally:
            for f in (words, wav, mp3):
                try:
                    f.unlink(missing_ok=True)
                except OSError:
                    pass
