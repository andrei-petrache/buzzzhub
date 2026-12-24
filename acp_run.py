"""One message to OpenCode, Gemini CLI, Qwen Code or GitHub Copilot in the background, over the Agent Client Protocol
(their own --acp mode), so that what they ask permission for can be answered in BuzzzHub.

engines.py starts this file and writes a job on its standard input. It is a process of its own: when BuzzzHub is
closed or restarted the agent goes on, and a request waits until BuzzzHub is back. With no answer the request is
refused. Prints the conversation's id, and at the end an error if there was one."""
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
WAIT = 25 * 60                  # s: how long a request waits for you
START = 90                      # s: for the program to start and open the conversation
KINDS = {"execute": "Bash", "edit": "Edit", "delete": "Delete", "move": "Move", "read": "Read", "fetch": "WebFetch", "search": "Search"}


class Failed(Exception):
    pass


def request(call):
    """(tool, input) of a permission request, in the form the page shows."""
    raw = call.get("rawInput") if isinstance(call.get("rawInput"), dict) else {}
    kind, title = call.get("kind"), str(call.get("title") or "")
    tool = KINDS.get(kind) or "Access"
    if kind == "execute":
        inp = {"command": str(raw.get("command") or title)}
        if raw.get("description"):
            inp["description"] = str(raw["description"])
    else:
        inp = {"what": title} if title else {}
        inp.update({k: v for k, v in raw.items() if v not in (None, "", [], {})})
    for c in call.get("content") or []:
        if not isinstance(c, dict):
            continue
        if c.get("type") == "diff":
            inp.update(file_path=c.get("path"), old_string=c.get("oldText") or "", new_string=c.get("newText") or "")
        elif c.get("type") == "content" and isinstance(c.get("content"), dict) and c["content"].get("text"):
            inp["note"] = str(c["content"]["text"])
    places = [x["path"] for x in call.get("locations") or [] if isinstance(x, dict) and x.get("path")]
    if places and "file_path" not in inp:
        inp["file_path"] = ", ".join(places)
    return tool, inp


def inside(call, cwd):
    """Is this a change of files in the agent's own folder, and of nothing else?"""
    paths = [x.get("path") for x in (call.get("locations") or []) + (call.get("content") or []) if isinstance(x, dict) and x.get("path")]
    root = Path(cwd).resolve()
    try:
        return call.get("kind") == "edit" and bool(paths) and all((root / p).resolve().is_relative_to(root) for p in paths)
    except (OSError, TypeError, ValueError):
        return False


class Keep:
    """Gemini CLI 0.74 can delete the conversation it opens this way: its clean-up at the start takes the empty file it
    makes for a moment, and with it every file whose name ends the same. So the conversation is held here and put back."""
    def __init__(self, path):
        self.path, self.data = Path(path) if path else None, b""
        if self.path:
            self.data = self.path.read_bytes()

    def check(self):
        """True when it had to be put back."""
        if not self.data:
            return False
        try:
            now = self.path.read_bytes()
        except FileNotFoundError:
            now = b""
        except OSError:
            return False
        if now.startswith(self.data[:self.data.find(b"\n") + 1 or None]):
            return False
        try:                                            # gone, or begun again without its past
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_bytes(self.data + now)
            return True
        except OSError:
            return False


def ask(sid, tool, inp, always, wait=WAIT):
    """(allow | always | deny, your message). BuzzzHub being closed is no answer: it is asked again when it is back."""
    body = json.dumps({"hook_event_name": "PermissionRequest", "session_id": sid, "tool_name": tool, "tool_input": inp,
                       "permission_suggestions": [{"always": True}] if always else []}).encode("utf-8")
    end = time.time() + wait
    while time.time() < end:
        try:
            port = int((HERE / "cache" / "port.txt").read_text(encoding="utf-8").strip())
            key = (HERE / "cache" / "ask.key").read_text(encoding="utf-8").strip()
            with urllib.request.urlopen(urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/ask", body, {"Content-Type": "application/json", "X-BuzzzHub-Key": key}),
                    timeout=max(5, end - time.time())) as r:
                d = ((json.loads(r.read().decode("utf-8")) or {}).get("hookSpecificOutput") or {}).get("decision")
            if not isinstance(d, dict):                 # nobody answered; before the end: BuzzzHub was closing
                time.sleep(3)
                continue
            if d.get("behavior") != "allow":
                return "deny", str(d.get("message") or "")
            return ("always" if d.get("updatedPermissions") else "allow"), ""
        except (OSError, ValueError, AttributeError):
            time.sleep(3)
    return "deny", ""


class Agent:
    def __init__(self, job):
        self.job, self.sid, self.results, self.n, self.closed = job, "", {}, 0, False
        self.notes, self.trusted = [], True
        self.keep = Keep(job["keep"])                    # before the program starts
        self.news, self.out = threading.Condition(), threading.Lock()
        self.pr = subprocess.Popen(job["args"], cwd=job["cwd"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        threading.Thread(target=self._read, daemon=True).start()

    def send(self, d):
        try:
            with self.out:
                self.pr.stdin.write((json.dumps(dict(d, jsonrpc="2.0")) + "\n").encode("utf-8"))
                self.pr.stdin.flush()
        except (OSError, ValueError):
            pass

    def _read(self):
        for line in self.pr.stdout:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            if "method" not in d:
                with self.news:
                    self.results[d.get("id")] = d
                    self.news.notify_all()
            elif "id" in d and d["method"] == "session/request_permission":
                threading.Thread(target=self._permission, args=(d,), daemon=True).start()
            elif "id" in d:
                self.send({"id": d["id"], "error": {"code": -32601, "message": "not supported"}})
        with self.news:
            self.closed = True
            self.news.notify_all()

    def call(self, method, params, timeout=None):
        self.n += 1
        n = self.n
        self.send({"id": n, "method": method, "params": params})
        with self.news:
            self.news.wait_for(lambda: n in self.results or self.closed, timeout)
            d = self.results.pop(n, None)
        if d is None:
            raise Failed("the program closed" if self.closed else "no answer")
        if "error" in d:
            e = d["error"] if isinstance(d["error"], dict) else {}
            more = e.get("data") if isinstance(e.get("data"), dict) else {}
            raise Failed(str(more.get("details") or more.get("message") or e.get("message") or "error"))
        return d.get("result") if isinstance(d.get("result"), dict) else {}

    def known(self):
        """The id BuzzzHub gives this conversation: OpenCode's own are no uuids (engines.sid_of)."""
        return str(uuid.uuid5(uuid.UUID(self.job["space"]), self.sid)) if self.job.get("space") else self.sid

    def _permission(self, d):
        p = d.get("params") if isinstance(d.get("params"), dict) else {}
        call = p.get("toolCall") if isinstance(p.get("toolCall"), dict) else {}
        by = {}
        for o in p.get("options") or []:
            if isinstance(o, dict):
                by.setdefault(o.get("kind"), o.get("optionId"))
        choice, note = "deny", ""
        meta = call.get("_meta") if isinstance(call.get("_meta"), dict) else {}
        if meta.get("toolName") == "ask_user_question":
            pass                                        # its questions have no place here: it asks in its answer
        elif self.job["commands"] == "deny":
            pass
        elif self.job["inside"] and inside(call, self.job["cwd"]):
            choice = "allow"
        elif self.job["commands"] == "allow" and call.get("kind") == "execute" and self.trusted:
            choice = "allow"
        else:
            tool, inp = request(call)
            choice, note = ask(self.known(), tool, inp, "allow_always" in by)
        want = {"always": ("allow_always", "allow_once"), "allow": ("allow_once",), "deny": ("reject_once", "reject_always")}[choice]
        pick = next((by[k] for k in want if by.get(k)), None)
        if note and choice == "deny" and note != "The user said no, from BuzzzHub.":
            self.notes.append(note)
        self.send({"id": d["id"], "result": {"outcome": {"outcome": "selected", "optionId": pick} if pick else {"outcome": "cancelled"}}})

    def run(self):
        j = self.job
        self.call("initialize", {"protocolVersion": 1, "clientInfo": {"name": "buzzzhub", "version": "1"}, "clientCapabilities": {
            "fs": {"readTextFile": False, "writeTextFile": False}, "terminal": False}}, START)
        where = {"cwd": j["cwd"], "mcpServers": []}
        if j["native"]:
            self.sid = j["native"]
            try:
                self.call("session/load", dict(where, sessionId=self.sid), START)
            except Failed:
                if not self.keep.check():
                    raise
                self.call("session/load", dict(where, sessionId=self.sid), START)
            self.keep.check()
            for s in (2, 10):                           # that clean-up may still be going on
                t = threading.Timer(s, self.keep.check)
                t.daemon = True
                t.start()
        else:
            self.sid = str(self.call("session/new", where, START).get("sessionId") or "")
            if not self.sid:
                raise Failed("no conversation")
        if j["model"]:
            self.call("session/set_config_option", {"sessionId": self.sid, "configId": "model", "value": j["model"]}, START)
        if j["mode"]:
            try:
                self.call("session/set_mode", {"sessionId": self.sid, "modeId": j["mode"]}, START)
            except Failed:
                self.trusted = False                    # Gemini in a folder you have not trusted: it asks for everything
        print(json.dumps({"sessionID": self.sid}), flush=True)
        text = j["text"]
        while text:
            self.call("session/prompt", {"sessionId": self.sid, "prompt": [{"type": "text", "text": text}]})
            text = "\n".join(self.notes)                # what you wrote when you said no
            self.notes = []

    def close(self):
        try:
            self.pr.stdin.close()
        except OSError:
            pass
        try:
            self.pr.wait(4)
        except subprocess.TimeoutExpired:
            if os.name == "nt":                         # an npm program is a .cmd with the real one under it
                subprocess.run(["taskkill", "/PID", str(self.pr.pid), "/T", "/F"], capture_output=True, timeout=20,
                               creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                self.pr.terminate()


def main():
    job = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    err, a = None, None
    try:
        a = Agent(job)
        a.run()
    except (Failed, OSError) as e:
        err = str(e)
    if a:
        a.close()
        a.keep.check()
    if err:
        print("\n" + json.dumps({"error": err}), flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
