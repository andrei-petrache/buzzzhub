"""Local task board. Concurrent edits are rejected, never silently overwritten.

A task given to an agent moves by itself: "doing" while the agent works, "review" when it has stopped. Only the user
says that it is done. What moves by itself does not count as an edit, so it never refuses what the user is writing."""
import json
import threading
import time
import uuid
from pathlib import Path

FILE = Path(__file__).with_name("tasks.local.json")
LOCK = threading.Lock()
STATES = ("todo","doing","review","done")


def read():
    try:
        if not FILE.exists():
            return []
        rows = json.loads(FILE.read_text(encoding="utf-8"))
        if isinstance(rows,list) and all(isinstance(t,dict) and t.get("state") in STATES and
                isinstance(t.get("revision"),int) and all(isinstance(t.get(k),str)
                for k in ("id","title","body","project","agent","priority")) for t in rows):
            return rows
    except (OSError,ValueError):
        pass
    return None


def _save(tasks):
    try:
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(FILE)
        return True
    except OSError:
        return False


def get(tid):
    return next((t for t in read() or [] if t["id"] == tid), None)


def update(d):
    with LOCK:
        tasks = read()
        if tasks is None:
            return dict(ok=False, error="storage")
        task = next((t for t in tasks if t["id"] == d.get("id")), None)
        if d.get("id") and (not task or task["revision"] != d.get("revision")):
            return dict(ok=False, error="conflict")
        if d.get("delete") is True:
            if not task:
                return dict(ok=False, error="invalid")
            return dict(ok=True, deleted=task["id"]) if _save([t for t in tasks if t is not task]) else dict(ok=False, error="storage")
        if not task:
            task = dict(id=uuid.uuid4().hex, revision=0, state="todo", priority="normal", body="", agent="", project="",
                        created=int(time.time()))
            tasks.append(task)
        before = task["state"], task["agent"]
        for key, n in {"title": 140, "body": 20000, "project": 150, "agent": 100, "state": 10, "priority": 10}.items():
            value = d.get(key, task.get(key))
            if not isinstance(value, str) or len(value) > n:
                return dict(ok=False, error="invalid")
            task[key] = value.strip()
        if not task["title"] or task["state"] not in STATES or task["priority"] not in ("normal", "high"):
            return dict(ok=False, error="invalid")
        now = time.time()
        if (task["state"], task["agent"]) != before:    # moved by the user: what the agent did until now no longer counts
            task.update(sent=now, auto=False)
        if task["agent"] != before[1]:
            task.pop("branch", None)
        task.update(revision=task["revision"] + 1, updated=int(now))
        return dict(ok=True, task=task) if _save(tasks) else dict(ok=False, error="storage")


def given(tid, sid, sent, branch=""):
    """The agent has the task: it is being worked on from now."""
    with LOCK:
        tasks = read() or []
        task = next((t for t in tasks if t["id"] == tid), None)
        if not task:
            return False
        task.pop("branch", None)
        task.update(agent=sid, state="doing", sent=sent, auto=True, revision=task["revision"] + 1, updated=int(time.time()),
                    **({"branch": branch} if branch else {}))
        return _save(tasks)


def renamed(old, new):
    """The project has another name now: its tasks stay with it."""
    with LOCK:
        tasks = read() or []
        mine = [t for t in tasks if t["project"] == old]
        for t in mine:
            t["project"] = new
        return _save(tasks) if mine else True


QUIET = 8               # s without a word before an agent counts as finished: right after a start it is not busy yet


def follow(agents, copied=None, now=None):
    """The tasks, moved to where their agents are. agents: as in the page; copied: {id: the id it goes on under}."""
    if not any(t["agent"] and t["state"] in ("doing", "review") for t in read() or []):
        return read()
    now, by, copied = now or time.time(), {a["id"]: a for a in agents}, copied or {}
    with LOCK:
        tasks, changed = read(), False
        for t in tasks or []:
            for _ in range(20):
                if t["agent"] in by or t["agent"] not in copied:
                    break
                t["agent"], changed = copied[t["agent"]], True
            a = by.get(t["agent"])
            if not a or t["state"] not in ("doing", "review"):
                continue
            busy = a["status"] == "working" or any(not s.get("done") for s in a.get("subagents") or [])
            waits = a["status"] == "stuck" or a.get("asks") or a.get("ask")
            wrote = a.get("mtime", 0)
            if t["state"] == "doing" and not busy and not waits and wrote > t.get("sent", t.get("updated", 0)) + 1 and now - wrote >= QUIET:
                t.update(state="review", auto=True, back=wrote)
                changed = True
            elif t["state"] == "review" and t.get("auto") and (busy or waits) and wrote > t.get("back", 0):
                t.update(state="doing")
                changed = True
        if changed:
            _save(tasks)
        return tasks
