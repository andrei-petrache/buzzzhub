import json
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

import automation as auto
import board
import usage
import watch
import remote_actions as remote


class AutomationTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"gateway"
        self.root.mkdir()
        (self.root/"inbox").mkdir()
        for module, key, value in [(auto,"ROOT",self.root),(auto,"PRIVATE",self.root.parent/"allowed.json"),
                                   (board,"FILE",self.root.parent/"tasks.json")]:
            p = patch.object(module,key,value)
            p.start()
            self.addCleanup(p.stop)
        auto.PRIVATE.write_text(json.dumps(dict(projects=["Shop","ZF"],profiles=["Claude"])))
        self.projects=[dict(name=n,agents=[dict(title="SECRET",status="working",
                       usage=dict(day=dict(tok=100,fresh=20)))]) for n in ["Shop","Private","ZF"]]
        self.profiles=[dict(name="Claude",email="SECRET",windows=dict(primary=dict(used=10),
                       secondary=dict(used=98,stale=True)))]
    def request(self, cmd, text="", delta=0):
        name=str(uuid.uuid4())+".json"
        p=self.root/"inbox"/name
        p.write_text(json.dumps(dict(command=cmd,text=text,ts=int(time.time())+delta)))
        auto.tick(lambda:(self.projects,self.profiles),board.update)
        self.assertFalse(p.exists())
        return json.loads((self.root/"outbox"/name).read_text())
    def test_scoped_reports(self):
        for cmd in ["status","proiecte","raport","limite"]:
            r=self.request(cmd)
            self.assertTrue(r["ok"])
            self.assertIn("10%" if cmd=="limite" else "Shop",r["text"])
            for private in ["SECRET","Private","ZF","98%"]:
                self.assertNotIn(private,r["text"])
        self.assertIn("20 noi",self.request("raport")["text"])
    def test_task(self):
        self.assertTrue(self.request("task","Verifică SECRET")["ok"])
        auto.tick(None,None)
        self.assertEqual(len(board.read()),1)
        self.assertEqual(board.read()[0]["state"],"review")
        self.assertEqual(board.read()[0]["agent"],"")
        self.assertNotIn("SECRET",json.dumps(auto.snapshot()))
    def test_denied(self):
        for args in [("stop",),("shell","test"),("task"," "),("task","a",-25),("task","b",90)]:
            self.assertFalse(self.request(*args)["ok"])
        self.assertEqual(board.read(),[])
    def test_heartbeat(self):
        for age in [0,500]:
            (self.root/"heartbeat.json").write_text(json.dumps(dict(ts=int(time.time())-age,online=True)))
            self.assertEqual(auto.snapshot()["bot"],age==0)
    def test_local(self):
        for u in ["http://localhost:bad","http://user@localhost:5678","http://example.org"]:
            self.assertFalse(watch.webhook(dict(alert_webhook=u)))
    def test_day(self):
        own=usage._new_state()
        now=int(time.time())
        own["hours"]={str(now//3600):dict(tok=80,cost=0)}
        own["slots"]={str(now//usage.SLOT):dict(tok=80,cr=50)}
        day=usage.summarize(own,[])["day"]
        self.assertEqual((day["fresh"],day["cached"]),(30,50))
        own["slots"]={}
        self.assertNotIn("fresh",usage.summarize(own,[])["day"])

    def test_confirm_once(self):
        executed=[]
        ctrl=remote.Controls(lambda a,dest: not executed.append(dest))
        allowed={"projects":["Shop"],"profiles":["A","B"]}
        a=dict(id="abcdef",running=True,mode="background",job="job1",project="Shop",profile="A",engine="claude")
        ctx=([dict(agents=[a])],[dict(engine="claude",account=dict(kind="signed"),windows={"primary":{}},
             name="B",left=60)],allowed)
        def choices():
            return ctrl.buttons(a,ctx[1],allowed)
        def click(row):
            return ctrl.action(row[0]["callback_data"],*ctx)
        stop,move=choices()
        ok,_,rows=click(move)
        self.assertTrue(ok)
        self.assertEqual(executed,[])
        self.assertFalse(click(move)[0])
        self.assertTrue(click(rows[0])[0])
        self.assertEqual(executed,["B"])
        self.assertFalse(click(rows[0])[0])
        self.assertFalse(click(stop)[0])
        stop,move=choices()
        confirm=click(stop)[2][0]
        a["job"]="job2"
        self.assertFalse(click(confirm)[0])
        stop=choices()[0]
        with patch("remote_actions.time.monotonic",return_value=10**14):
            self.assertFalse(click(stop)[0])
        confirm=click(choices()[0])[2][0]
        self.assertTrue(click(confirm)[0])
        self.assertEqual(executed,["B",""])
        a["mode"]="app"
        self.assertFalse(choices())

    def test_alert_privacy(self):
        a={"id":"abc","project":"Shop","title":"private prompt"}
        alert=dict(kind="burn",key="burn:abc:warning",name=a["title"])
        self.assertNotIn(a["title"],str(auto.outgoing(alert,[dict(agents=[a])],[])))
        a["project"]="ZF"
        self.assertIsNone(auto.outgoing(alert,[dict(agents=[a])],[]))

    def test_gateway_confirmation(self):
        agent=self.projects[0]["agents"][0]
        agent.update(id="a1b2c3",running=True,mode="background",job="job1",
                     project="Shop",profile="Claude",engine="claude")
        calls=[]
        with patch.object(auto,"controls",remote.Controls(lambda a,dest:not calls.append(a["id"]))):
            status=self.request("status")
            self.assertNotIn("SECRET",json.dumps(status))
            first=status["buttons"][0][0]["callback_data"]
            self.assertRegex(first,r"^bh:[0-9a-f]{32}$")
            confirmation=self.request("action",first)
            self.assertTrue(confirmation["ok"])
            self.assertEqual(calls,[])
            second=confirmation["buttons"][0][0]["callback_data"]
            self.assertTrue(self.request("action",second)["ok"])
            self.assertFalse(self.request("action",second)["ok"])
            self.assertEqual(calls,["a1b2c3"])
            self.assertNotIn("bh:",json.dumps(auto.history()))

    def test_fail_closed(self):
        auto.PRIVATE.unlink()
        auto.tick(None,None)
        self.assertFalse(auto.snapshot()["enabled"])
        self.assertIsNone(auto.outgoing(dict(kind="burn",name="secret"),[],[]))

    def test_gateway_row_limit(self):
        self.projects[0]["agents"]=[dict(id=str(n),project="Shop",profile="Claude",engine="claude",
            running=True,mode="background",job=str(n),usage=dict(minute=dict(burn=n))) for n in range(10)]
        with patch.object(auto,"controls",remote.Controls(None)):
            rows=self.request("status")["buttons"]
            self.assertEqual(len(rows),8)
            self.assertIn("#9",rows[0][0]["text"])

    def test_project_burn(self):
        agents=[dict(id=str(n),title="Agent",usage=dict(minute=dict(burn=30000))) for n in range(2)]
        project=dict(name="Shop",agents=agents)
        alert,=watch.find([project],[],50000,1000)
        self.assertEqual((alert["scope"],alert["value"]),("project",60000))
        self.assertEqual(auto.outgoing(alert,[project],[]),alert)
        agents[0]["usage"]["minute"]["burn"]=55000
        individual,=watch.find([project],[],50000,1000)
        self.assertNotIn("scope",individual)
