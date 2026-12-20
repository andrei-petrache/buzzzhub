"""Small stdio MCP gateway. Only registered tools are forwarded. No raw messages in logs."""
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import mcp_manager as mgr

NODE = Path("C:/Program Files/nodejs/node.exe")
GH = Path("C:/Program Files/GitHub CLI/gh.exe")
CHROME = mgr.ROOT/"devtools/node_modules/chrome-devtools-mcp/out/Default/gen/src/bin/chrome-devtools-mcp.js"
GITHUB = mgr.ROOT/"github/v2.4.1/github-mcp-server.exe"
LOCAL = [
    dict(name="health",description="Check local n8n health and BuzzzHub Telegram heartbeat. No changes.",
         inputSchema={"type":"object","properties":{},"additionalProperties":False},annotations={"readOnlyHint":True}),
    dict(name="recent_events",description="Last 10 BuzzzHub automation outcomes. No message bodies or credentials.",
         inputSchema={"type":"object","properties":{},"additionalProperties":False},annotations={"readOnlyHint":True})]


def launch(server):
    env={k:v for k,v in os.environ.items() if k.upper() in {
        "SYSTEMROOT","WINDIR","TEMP","TMP","LOCALAPPDATA","APPDATA","PROGRAMFILES","PROGRAMFILES(X86)",
        "PATH","USERPROFILE","HOME","PATHEXT","COMSPEC","HOMEDRIVE","HOMEPATH","PROGRAMDATA","SYSTEMDRIVE"}}
    if server=="github":
        # Reuse the user's signed-in gh session only in this process and the official child.
        token=subprocess.run([str(GH),"auth","token","--hostname","github.com"],timeout=8,check=True,
                             stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env).stdout.decode().strip()
        if not token:
            raise RuntimeError("GitHub authentication unavailable")
        env["GITHUB_PERSONAL_ACCESS_TOKEN"]=token
        cmd=[str(GITHUB),"stdio","--read-only","--tools",",".join(sorted(mgr.TOOLS[server])),"--content-window-size","3500"]
    elif server=="chrome-devtools":
        cmd=[str(NODE),str(CHROME),"--headless","--isolated","--no-usage-statistics","--no-performance-crux",
             "--no-category-input","--no-category-emulation"]
    else:
        raise ValueError()
    return subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                            cwd=mgr.ROOT,env=env,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))


def local_call(tool):
    import automation
    import watch
    if tool=="health":
        cfg=json.loads((mgr.BASE/"config.json").read_text(encoding="utf-8"))
        automation.probe(cfg)
        state=automation.snapshot()
        return {k:state.get(k) for k in ("configured","checked","online","bot","enabled")}
    if tool=="recent_events":
        return automation.snapshot()["events"][:10]
    raise ValueError()


def permitted(server,tools):
    return [t for t in tools if t.get("name") in mgr.TOOLS[server]]


def serve(client,server):
    pending={}
    lock=threading.Lock()
    child=reader=None
    closing=threading.Event()
    def output(obj):
        with lock:
            sys.stdout.buffer.write(json.dumps(obj,ensure_ascii=False).encode()+b"\n")
            sys.stdout.buffer.flush()
    def result(mid,data):
        output(dict(jsonrpc="2.0",id=mid,result=data))
    def receive(proc):
        for raw in proc.stdout:
            try:
                reply=json.loads(raw)
            except ValueError:
                continue
            if reply.get("method"):
                if reply["method"] in ("notifications/progress","notifications/tools/list_changed"):
                    output(reply)
                continue
            mid=reply.get("id")
            request=pending.pop(mid,None)
            if not request:
                continue
            method,tool,started=request
            data=reply.get("result") or {}
            if method=="initialize" and data:
                data["capabilities"]={"tools":{}}
            elif method=="tools/list":
                selected=permitted(server,data.get("tools",[]))
                if data:
                    data["tools"]=selected
                mgr.log(client,server,"check",bool(selected),tools=[t["name"] for t in selected])
            elif method=="tools/call":
                size=sum(len(c.get("text","")) for c in data.get("content",[]))
                mgr.log(client,server,tool,"error" not in reply and not data.get("isError"),
                        int((time.monotonic()-started)*1000),size)
            output(reply)
        if not closing.is_set():
            # The server died: without this the client would wait forever for the replies it still owes.
            os._exit(1)
    try:
        for raw in sys.stdin.buffer:
            try:
                msg=json.loads(raw)
            except ValueError:
                continue
            mid,method=msg.get("id"),msg.get("method")
            params=msg.get("params") or {}
            tool=params.get("name")
            if method not in ("initialize","tools/list","tools/call","ping","notifications/initialized","notifications/cancelled"):
                if mid is not None:
                    output(dict(jsonrpc="2.0",id=mid,error=dict(code=-32601,message="Unsupported method")))
                continue
            if method in ("tools/list","tools/call","initialize"):
                on=mgr.enabled(client,server)
                if method=="tools/call" and (not on or tool not in mgr.TOOLS[server]):
                    result(mid,dict(isError=True,content=[dict(type="text",text="Tool disabled or unavailable.")]))
                    continue
                if method=="tools/list" and not on:
                    result(mid,{"tools":[]})
                    continue
            if method=="initialize" and server!="n8n-local" and on:
                if child is not None:
                    break
                child=launch(server)
                reader=threading.Thread(target=receive,args=(child,),daemon=True)
                reader.start()
                # Requests from the server are not passed on, so do not offer what it could ask for (e.g. roots).
                msg["params"]=dict(params,capabilities={})
            if child is not None:
                if mid is not None:
                    pending[mid]=(method,tool,time.monotonic())
                child.stdin.write(json.dumps(msg).encode()+b"\n")
                child.stdin.flush()
            elif method=="initialize":
                result(mid,dict(protocolVersion=params.get("protocolVersion","2025-06-18"),
                    capabilities={"tools":{}},serverInfo={"name":server,"version":"1.0"}))
            elif method=="ping":
                result(mid,{})
            elif method=="tools/list":
                names=LOCAL if server=="n8n-local" else []
                mgr.log(client,server,"check",bool(names),tools=[t["name"] for t in names])
                result(mid,{"tools":names})
            elif method=="tools/call":
                started=time.monotonic()
                try:
                    if server!="n8n-local":
                        raise RuntimeError()
                    text=json.dumps(local_call(tool),ensure_ascii=False)
                    ok=True
                except Exception:
                    text,ok="Local MCP unavailable. Reconnect in the client.",False
                mgr.log(client,server,tool,ok,int((time.monotonic()-started)*1000),len(text))
                result(mid,dict(isError=not ok,content=[dict(type="text",text=text)]))
    finally:
        if child:
            closing.set()
            try:
                child.stdin.close()
            except OSError:
                pass
            try:
                child.wait(timeout=4)
            except subprocess.TimeoutExpired:
                child.terminate()
            reader.join(timeout=2)


if __name__=="__main__":
    client,server=sys.argv[1:]
    if client not in mgr.CLIENTS or server not in mgr.SERVERS:
        sys.exit(2)
    try:
        serve(client,server)
    except Exception:
        mgr.log(client,server,"check",False)
        sys.exit(1)
