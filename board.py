"""Local task board. Concurrent edits are rejected, never silently overwritten."""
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


def update(d):
    with LOCK:
        tasks = read()
        if tasks is None:
            return dict(ok=False,error="storage")
        task = next((t for t in tasks if t["id"] == d.get("id")),None)
        if d.get("id") and (not task or task["revision"] != d.get("revision")):
            return dict(ok=False,error="conflict")
        if not task:
            task = dict(id=uuid.uuid4().hex, revision=0, state="todo", priority="normal",body="",agent="",project="")
            tasks.append(task)
        for key, n in {"title":140,"body":20000,"project":150,"agent":100,"state":10,"priority":10}.items():
            value=d.get(key,task.get(key))
            if not isinstance(value,str) or len(value)>n:
                return dict(ok=False,error="invalid")
            task[key]=value.strip()
        if not task["title"] or task["state"] not in STATES or task["priority"] not in ("normal","high"):
            return dict(ok=False,error="invalid")
        task.update(revision=task["revision"]+1,updated=int(time.time()))
        try:
            tmp=FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(tasks,ensure_ascii=False,indent=2),encoding="utf-8")
            tmp.replace(FILE)
        except OSError:
            return dict(ok=False,error="storage")
        return dict(ok=True,task=task)
