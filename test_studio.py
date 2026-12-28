"""Offline Studio checks using fabricated sessions and a temporary task board."""
import json
import re
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import subprocess
import board
import demo

BASE = Path(__file__).resolve().parent


class Relay(unittest.TestCase):
    def test_a_message_loads_only_what_it_needs(self):
        import server
        a = dict(id="s", title="Lead", engine="claude", wsl=False, running=True, live_name="Lead", asks=None)
        done = subprocess.CompletedProcess([], 0, json.dumps(dict(result="OK", usage=dict(input_tokens=9))).encode(), b"")
        with patch.dict(server._latest, {"s": a}), patch.object(server, "CLAUDE", "claude"), \
                patch.object(server, "load_config", return_value={}), patch.object(server, "_env", return_value={}), \
                patch.object(server, "RELAY_DIR", Path(tempfile.gettempdir())), \
                patch.object(server, "log_message") as log, patch.object(server.subprocess, "run", return_value=done) as run:
            self.assertEqual(server.send("s", "salut")[:2], (True, "relayed"))
        cmd = run.call_args.args[0]
        self.assertIn("--strict-mcp-config", cmd)
        self.assertEqual(cmd[cmd.index("--tools") + 1], "SendMessage,ListAgents")
        self.assertIn("salut", run.call_args.kwargs["input"].decode("utf-8"))
        self.assertEqual(log.call_args.kwargs["relay_tok"], 9)


class Speed(unittest.TestCase):
    def test_each_sub_agent_has_its_speed(self):
        import usage
        def s(*rows):
            return dict(usage._new_state(), recent=[list(r) for r in rows])
        own, one, two = s((995, 900, 0, 0)), s((990, 5000, 0, 3000), (995, 1000, 0, 400)), s((100, 7000, 0, 0))
        m = usage.minute(own, [("agent-1", one), ("agent-2", two)], 1000)
        self.assertEqual((m["burn"], m["speed"], m["subs"]), (6900, 6900, {"agent-1": 6000}))

    def test_a_long_step_does_not_stop_the_needle(self):
        import usage
        s = dict(usage._new_state(), recent=[[760, 4000, 90_000, 3000], [880, 6000, 95_000, 5000]])
        m = usage.minute(s, [], 1000)                       # nothing in the last minute, 10k in the last 4
        self.assertEqual((m["burn"], m["speed"], m["steps"], m["again"], m["reread"]), (0, 2500, 2, 0, 185_000))
        self.assertEqual(usage.minute(s, [], 1200)["speed"], 0)
        s["recent"].append([990, 200_500, 15_000, 200_000])  # it woke up: the whole context again, once
        m = usage.minute(s, [], 1000)
        self.assertEqual((m["burn"], m["speed"], m["again"]), (500, 2625, 200_000))

    def test_all_sub_agents_are_counted(self):
        import server
        with tempfile.TemporaryDirectory() as td:
            sd = Path(td) / "s" / "subagents"
            sd.mkdir(parents=True)
            for i in range(35):
                (sd / f"agent-{i}.meta.json").write_text(json.dumps({"description": f"d{i}", "finished": i % 2}), encoding="utf-8")
            for _ in range(2):                      # the second time from the cache
                self.assertEqual(len(server.subagents_of(Path(td) / "s.jsonl", 0)), server.SUBS_SHOWN)


class Tasks(unittest.TestCase):
    def test_manual_limits(self):
        import accounts, routing, time
        rows = [dict(engine=engine, home=Path(engine)) for engine in ("claude", "codex")]
        reset = int(time.time()) + 600

        def routing_keep(home, got):            # nothing written on the disk
            routing.reported[home] = got
        rate = {"rateLimits": {"primary": {"usedPercent": 19, "resetsAt": reset, "windowDurationMins": 300}}}
        with patch.object(routing, "profiles", return_value=rows), patch.object(routing, "reported", {}), patch.object(accounts, "keep", routing_keep), \
                patch.object(routing, "client", return_value=("codex", {})), \
                patch.object(accounts, "codex_status", return_value=rate), \
                patch.object(accounts, "read_limits", side_effect=OSError):
            self.assertEqual(accounts.refresh_limits(None), dict(ok=True, updated=1, total=2))
            self.assertEqual(routing.reported["codex"]["primary"]["used_percent"], 19)
            with accounts._manual:
                self.assertTrue(accounts.refresh_limits(None)["busy"])

    def test_http_board(self):
        import server
        import threading
        from http.server import ThreadingHTTPServer
        from http.client import HTTPConnection
        with ThreadingHTTPServer(("127.0.0.1",0),server.H) as srv, tempfile.TemporaryDirectory() as td, \
                patch.object(board,"FILE",Path(td)/"test.json"), patch.object(server,"PORT",srv.server_port):
            worker=threading.Thread(target=srv.serve_forever,args=(0.05,),daemon=True)
            worker.start()
            conn=HTTPConnection(*srv.server_address,timeout=4)
            try:
                for asset in ["studio.js","studio.css","hive.js","hive-gl.js","hive.css","chat.js","chat.css","code.js","desk.js","board.js","repo.js","roster.js","desk.css"]:
                    conn.request("GET","/"+asset)
                    self.assertEqual(conn.getresponse().read(),(BASE/asset).read_bytes())
                for origin,status in [("https://example.org",403),(f"http://127.0.0.1:{srv.server_port}",200)]:
                    conn.request("POST","/api/manage",json.dumps(dict(op="board",title="Test")),
                                 {"Origin":origin,"Content-Type":"application/json"})
                    response=conn.getresponse()
                    self.assertEqual(response.status,status)
                    body=response.read()
                self.assertEqual([json.loads(body)["task"]],board.read())
            finally:
                conn.close()
                srv.shutdown()
                worker.join()

    def test_revision_and_preservation(self):
        with tempfile.TemporaryDirectory() as td, patch.object(board,"FILE",Path(td)/"test.json"):
            self.assertFalse(board.update({"title":"  "})["ok"])
            row = board.update({"title":"Revizuire","body":"Test","project":"Store"})["task"]
            change = dict(id=row["id"],revision=1,state="review")
            self.assertTrue(board.update(change)["ok"])
            self.assertEqual(board.update(change)["error"],"conflict")
            self.assertEqual(board.read()[0]["body"],"Test")
            board.FILE.write_text("invalid")
            self.assertFalse(board.update({"title":"A"})["ok"])
            self.assertEqual(board.FILE.read_text(),"invalid")


def fixture():
    state=demo.state()
    state["automation"]=dict(checked=state["now"],online=True,enabled=True,bot=True,configured=True,
        events=[dict(kind=k,ok=True,at=state["now"]-30*(i+1)) for i,k in enumerate(["status","task","burn","limite"])])
    state["tasks"]=[dict(id=str(n),title=title,body="Verifică rezultatul și atașează un exemplu.",
        revision=1,priority="high" if n==0 else "normal",updated=state["now"],state=status,
        project=state["projects"][0]["name"],agent=state["projects"][0]["agents"][0]["id"])
        for n,(title,status) in enumerate([("Verifică autentificarea","todo"),("Testează pe mobil","todo"),
            ("Optimizează căutarea","doing"),("Verifică raportul de consum","review"),("Actualizează documentația","done")])]
    state["profiles"]=[]
    for name,engine,pct,week in [("Claude Max","claude",74,45),("ChatGPT Plus","codex",36,22),("Claude Pro","claude",91,68)]:
        state["profiles"].append(dict(name=name,engine=engine,account=dict(kind="signed",email="demo@example.com"),
            left=100-max(pct,week),reserve=10,folder="demo",tasks=["code"],agents=[],windows={
            "primary":dict(used=pct,reset=state["now"]+7200,observed=state["now"]),
            "secondary":dict(used=week,reset=state["now"]+72000,observed=state["now"])}))
    for p in state["projects"]:
        for k,a in enumerate(p["agents"]):
            a["profile"]=state["profiles"][k%2]["name"]
            day=(a.get("usage") or {}).get("day")
            if day:
                day.update(fresh=day["tok"]//4,cached=day["tok"]-day["tok"]//4)
            a["engine"]=state["profiles"][k%2]["engine"]
    return state


def preview():
    html=(BASE/"index.html").read_text(encoding="utf-8").split("load(); setInterval(")[0]
    html=html.replace('<link rel="stylesheet" href="studio.css">','<style>'+(BASE/'studio.css').read_text(encoding='utf-8')+'</style>')
    html=html.replace('<script src="studio.js"></script>','<script>'+(BASE/'studio.js').read_text(encoding='utf-8').replace("'Offline':'Live'","'Offline':'Demo'")+'</script>')
    html=html.replace('<link rel="stylesheet" href="hive.css">\n<script src="hive-gl.js"></script>\n<script src="hive.js"></script>\n','')
    html=html.replace('<link rel="stylesheet" href="chat.css">','<style>'+(BASE/'chat.css').read_text(encoding='utf-8')+'</style>')
    html=html.replace('<script src="chat.js"></script>','<script>'+(BASE/'chat.js').read_text(encoding='utf-8')+'</script>')
    html=html.replace('<link rel="stylesheet" href="desk.css">','<style>'+(BASE/'desk.css').read_text(encoding='utf-8')+'</style>')
    for f in ("code.js","desk.js","board.js","repo.js","roster.js"):
        html=html.replace(f'<script src="{f}"></script>','<script>'+(BASE/f).read_text(encoding='utf-8')+'</script>')
    html=html.replace('<head>',"""<head><meta http-equiv="Content-Security-Policy" content="connect-src 'none'; form-action 'none'; object-src 'none'">""")
    html=html.replace('let LANG = store.get', "let LANG = 'ro' || store.get")
    return html+"\nDATA="+json.dumps(fixture()).replace("</","<\\/")+";"+"""
    let serial=0;
    load=async()=>render();
    post=async(path,d)=>{
      if(path==='/api/manage'&&d.op==='board'){
        const old=DATA.tasks.find(t=>t.id===d.id);
        if(!old&&!d.title?.trim())return {ok:false};
        return {ok:true,task:{...old,...d,id:d.id||'demo'+(++serial),revision:(old?.revision||0)+1,updated:DATA.now}};
      }
      return {ok:false,info:'Demo · Acțiune disponibilă în aplicația desktop.'};
    };
    document.addEventListener('click',ev=>{
      if(ev.target.closest('[data-act^="classic"],[data-act="hive"],[data-act="router"],[data-act="local"],[data-act="ask"],a')){
        ev.preventDefault();ev.stopPropagation();
        toast({ok:false,info:'Demo · Acțiune disponibilă în aplicația desktop.'});
      }
    },true);
    render();
    toast({ok:true,info:'Demo · Date fictive. Sarcinile se resetează la reîncărcare.'});
    </script></body></html>"""


def run_chrome(test, width=1320, screenshot=None, height=860, offline=False):
    chrome=Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
    if not chrome.exists():
        raise unittest.SkipTest("Chrome unavailable")
    html=(BASE/"index.html").read_text(encoding="utf-8").split("load(); setInterval(")[0]
    html=html.replace('href="studio.css"', 'href="'+(BASE/"studio.css").as_uri()+'"')
    html=html.replace('src="studio.js"', 'src="'+(BASE/"studio.js").as_uri()+'"')
    for f in ("hive.js","hive-gl.js","hive.css","chat.js","chat.css","code.js","desk.js","board.js","repo.js","roster.js","desk.css"):
        html=html.replace('"'+f+'"', '"'+(BASE/f).as_uri()+'"')
    html=html.replace('let LANG = store.get', "let LANG = 'ro' || store.get")
    html+="\ntry{DATA="+json.dumps(fixture())+";render();"+test+"}catch(e){document.body.textContent='FAIL '+e.stack}</script></body></html>"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        if offline:
            html=preview().replace('</script></body>',test+'</script></body>')
        page=Path(td)/"preview.html"
        page.write_text(html,encoding="utf-8")
        args=[str(chrome),"--headless","--disable-background-networking","--no-first-run",
              "--user-data-dir="+str(Path(td)/"profile"),"--window-size=%d,%d"%(width,height)]
        args += ["--screenshot="+str(screenshot)] if screenshot else ["--dump-dom"]
        r=subprocess.run(args+[page.as_uri()],capture_output=True,timeout=50)
        if screenshot:
            assert screenshot.is_file(),r.stderr[-350:]
        return re.split(r"<body[^>]*>",r.stdout.decode("utf-8","replace"))[-1][:350]


class Studio(unittest.TestCase):
    def test_preview(self):
        body=run_chrome("""
        document.querySelector('[data-act="page:board"]').click();
        document.querySelector('[data-act="task-done:3"]').click();
        setTimeout(()=>{if(DATA.tasks.find(t=>t.id==='3').state==='done')document.body.textContent='PREVIEW_PASS'},0);
        """,offline=True)
        self.assertIn('PREVIEW_PASS',body,body)

    def test_hive(self):
        body=run_chrome("""
        $('.s-shell')?.remove();window.studio=startHive();
        if(!window.studio)document.body.textContent='HIVE_PASS no WebGL2';
        else{
          render();const act=k=>document.querySelector('#hive [data-do^="'+k+'"]');
          if(!act('go:')||!act('bee:'))throw Error('dock or stream');
          act('go:').click();if(!$('.h-crew'))throw Error('crew');
          $('.h-crew [data-do^="bee:"]').click();if(!SEL||!$('#panel.open')||!$('#hive.panel-on'))throw Error('panel');
          $('#h-text').value='@';$('#h-text').oninput();if($('#h-pick').hidden||!$('#h-pick button'))throw Error('picker');
          if(/[<>]img/.test($('#h-feed').textContent)&&$('#h-feed img'))throw Error('escaping');
          document.body.textContent='HIVE_PASS';
        }
        """)
        self.assertIn('HIVE_PASS',body,body)

    def test_navigation(self):
        for width in [1320,780]:
            body=run_chrome("""
            const click=k=>document.querySelector('[data-act="'+k+'"]').click();
            const act_n8n=()=>{click('options');$('.modal [data-act=n8n]').click();};
            const check=()=>{if(document.body.scrollWidth>innerWidth+3)throw Error('overflow')};
            if(!$('.s-chart')||!$('.s-gauge'))throw Error('home');
            if(!$('.s-refresh')||!$('.s-agent .s-model'))throw Error('overview controls');
            check();click('hour:23');if(!$('#s-list'))throw Error('hour');
            $('[data-x]').click();click('briefing');click('track');
            if(!$('#st-body').value)throw Error('briefing');
            $('[data-x]').click();click('page:agents');click('filter:working');check();
            if(!$('.s-agent'))throw Error('missing agent');
            $('#ro-q').value='zzz';$('#ro-q').oninput();if($('#ro-list .s-agent'))throw Error('agent search');
            $('#ro-q').value='';$('#ro-q').oninput();click('ro-mode');$('#ro-list .s-agent').click();
            if(!$('.s-arow.picked')||!$('[data-act="ro-many:away"]'))throw Error('select several');
            check();click('ro-mode');if($('.s-arow.picked'))throw Error('selection stays');
            $('.s-agent').click();
            if(innerWidth>=1000){
              if($('#desk').hidden||!$('.d-chat .chat.in')||layersOpen())throw Error('agent page');
              check();for(const k of ['changes','git','files','steps','chat'])click('desk-tab:'+k);
              if($('.d-chat').hidden||document.querySelectorAll('.d-pane').length!==5)throw Error('tabs');
              const first=$('.d-name h1').textContent;
              document.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',altKey:true,bubbles:true}));
              if($('.d-name h1').textContent===first)throw Error('next agent');
              click('desk-more');if(!$('#panel.open'))throw Error('settings');$('#close').click();
            }else{
              if(!$('body>.chat'))throw Error('chat');closeChat();
            }
            if(paintCode('a<b # <i>','x.py')!=='a&lt;b <span class="kc"># &lt;i&gt;</span>')throw Error('code colours');
            click('page:board');check();click('task-new');
            if(!$('#st-title'))throw Error('task');
            $('[data-x]').click();
            click('search');$('#s-list button').click();
            if(!$('#st-title'))throw Error('search');
            $('[data-x]').click();
            click('page:automation');check();
            if(!$('#s-body').textContent.includes('/status'))throw Error('automation');
            act_n8n();if($('#s-body').textContent.includes('/status'))throw Error('n8n hidden');act_n8n();
            click('page:inbox');click('page:route');click('page:chart');check();
            click('focus:0');click('theme');click('lang');check();
            click('project:0');click('all');click('page:home');check();
            document.body.textContent='STUDIO_PASS';
            """,width)
            self.assertIn('STUDIO_PASS',body,body)


if __name__=="__main__":
    (BASE/"docs/studio-preview.html").write_text(preview(),encoding="utf-8")
    run_chrome("",1320,BASE/"docs/studio.png",980)
    run_chrome("""document.querySelector('[data-act="page:automation"]').click();""",1320,BASE/"docs/automation.png")
    run_chrome("""document.querySelector('[data-act="page:chart"]').click();""",1320,BASE/"docs/efficiency.png",1000)
    run_chrome("""document.querySelector('[data-act="page:board"]').click();""",1320,BASE/"docs/board.png")
    run_chrome("document.querySelector('[data-act=theme]').click();",780,BASE/"cache/light-preview.png")
