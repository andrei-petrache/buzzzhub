"""Local MCP inventory, switches and bounded metadata, never tool payloads."""
import json
from contextlib import closing
import sqlite3
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
DB = BASE / "cache" / "mcp.sqlite"
ROOT = Path.home() / ".buzzzhub-tools"
SERVERS = ("chrome-devtools", "github", "n8n-local")
CLIENTS = ("codex","claude","claude-personal")
TOOLS = {
    "github": frozenset("list_issues issue_read list_pull_requests pull_request_read actions_list actions_get get_job_logs get_file_contents search_code".split()),
    "chrome-devtools": frozenset("list_pages new_page navigate_page select_page close_page take_snapshot take_screenshot list_console_messages get_console_message list_network_requests get_network_request performance_start_trace performance_stop_trace performance_analyze_insight lighthouse_audit".split()),
    "n8n-local": frozenset(("health","recent_events")),
}


def connect():
    DB.parent.mkdir(exist_ok=True)
    conn=sqlite3.connect(DB,timeout=2)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS switches(client TEXT,server TEXT,enabled INTEGER,PRIMARY KEY(client,server));
    CREATE TABLE IF NOT EXISTS events(ts INTEGER,client TEXT,server TEXT,tool TEXT,ok INTEGER,ms INTEGER,chars INTEGER);
    CREATE TABLE IF NOT EXISTS checks(client TEXT,server TEXT,ts INTEGER,ok INTEGER,tools TEXT,PRIMARY KEY(client,server));
    """)
    return conn


def enabled(client,server):
    if client not in CLIENTS or server not in SERVERS:
        return False
    try:
        with closing(connect()) as db, db:
            row=db.execute("SELECT enabled FROM switches WHERE client=? AND server=?",(client,server)).fetchone()
            return row is None or bool(row[0])
    except (OSError,sqlite3.Error):     # the switch cannot be read: off for this request, the gateway goes on
        return False


def toggle(d):
    client,server,on=d.get("client"),d.get("server"),d.get("enabled")
    if client not in CLIENTS or server not in SERVERS or type(on) is not bool:
        return {"ok":False}
    with closing(connect()) as db, db:
        db.execute("INSERT OR REPLACE INTO switches VALUES(?,?,?)",(client,server,on))
    return {"ok":True}


def log(client,server,tool,ok,ms=0,chars=0,tools=None):
    if client not in CLIENTS or server not in SERVERS:
        return
    try:
        with closing(connect()) as db, db:
            now=int(time.time())
            if tool=="check":
                names=sorted(TOOLS[server].intersection(tools or []))
                db.execute("INSERT OR REPLACE INTO checks VALUES(?,?,?,?,?)",(client,server,now,ok,json.dumps(names)))
            elif tool in TOOLS[server]:
                db.execute("INSERT INTO events VALUES(?,?,?,?,?,?,?)",(now,client,server,tool,ok,ms,chars))
                db.execute("DELETE FROM events WHERE rowid <= (SELECT max(rowid)-5000 FROM events) OR ts<?",(now-7*86400,))
    except (OSError,sqlite3.Error):
        pass


def snapshot():
    try:
        with closing(connect()) as db, db:
            cutoff=int(time.time())-86400
            rows=[]
            for client in CLIENTS:
                for server in SERVERS:
                    key=(client,server)
                    mode=db.execute("SELECT enabled FROM switches WHERE client=? AND server=?",key).fetchone()
                    check=db.execute("SELECT ts,ok,tools FROM checks WHERE client=? AND server=?",key).fetchone()
                    calls,errors,ms,chars=db.execute("""SELECT count(*),sum(1-ok),avg(ms),sum(chars)
                        FROM events WHERE client=? AND server=? AND ts>=?""",(*key,cutoff)).fetchone()
                    rows.append(dict(client=client,server=server,enabled=mode is None or bool(mode[0]),
                        checked=check[0] if check else None,ok=bool(check[1]) if check else None,
                        tools=json.loads(check[2]) if check else [],calls=calls,errors=errors or 0,
                        ms=round(ms or 0),chars=chars or 0))
            return rows
    except (sqlite3.Error,OSError,ValueError):
        return []
