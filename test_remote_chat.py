"""Offline: /task @remote with a fake gateway folder and a mocked send."""
import json
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import Mock, patch

import automation as auto
import remote_actions as remote


class RemoteChatTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)/"gateway"
        (root/"inbox").mkdir(parents=True)
        self.root = root
        self.execute = Mock(return_value=True)
        for key, value in [("ROOT",root),("PRIVATE",root.parent/"allowed.json"),
                           ("controls",remote.Controls(self.execute))]:
            p = patch.object(auto,key,value)
            p.start()
            self.addCleanup(p.stop)
        auto.PRIVATE.write_text(json.dumps(dict(projects=["Shop"],profiles=["Main"])))
        self.agent = dict(id="abc12345",engine="claude",project="Shop",profile="Main",status="sleeping",
                          running=False,mtime=1,model="m1",effort="high",title="PRIVATE-TITLE",
                          last_text="Gata. token=hunter2 in C:\\Users\\Some One\\app.py")
        self.agents = [self.agent, dict(self.agent,id="zzz99999",profile="Other")]
        self.save = Mock(return_value=dict(ok=True))

    def request(self, command, text):
        name = str(uuid.uuid4())+".json"
        (self.root/"inbox"/name).write_text(json.dumps(dict(command=command,text=text,ts=int(time.time()))))
        auto.tick(lambda:([dict(agents=self.agents)],[]),self.save)
        return json.loads((self.root/"outbox"/name).read_text())

    def click(self, button):
        return self.request("action",button["callback_data"])

    def ask(self, prompt="continuă testele"):
        return self.request("task","@remote abc123 "+prompt)

    def test_list_and_reply(self):
        r = self.request("task","@remote")
        for part in ["claude","Shop","Main","#abc123","m1","high","sleeping"]:
            self.assertIn(part,r["text"])
        for private in ["zzz999","PRIVATE-TITLE"]:
            self.assertNotIn(private,r["text"])
        reply = self.click(r["buttons"][0][0])["text"]
        self.assertIn("Gata.",reply)
        for private in ["hunter2","Some One","app.py"]:
            self.assertNotIn(private,reply)
        self.save.assert_not_called()

    def test_confirm_once(self):
        r = self.ask("linia 1\nlinia 2")
        self.execute.assert_not_called()
        send = r["buttons"][0][0]
        self.assertRegex(send["callback_data"],r"^bh:[0-9a-f]{32}$")
        self.assertTrue(self.click(send)["ok"])
        self.assertFalse(self.click(send)["ok"])
        self.execute.assert_called_once_with(self.agent,"","linia 1\nlinia 2")
        self.assertNotIn("linia",json.dumps(auto.history()))

    def test_cancel_expiry_and_change(self):
        send, cancel = [row[0] for row in self.ask()["buttons"]]
        self.assertTrue(self.click(cancel)["ok"])
        self.assertFalse(self.click(send)["ok"])
        send = self.ask()["buttons"][0][0]
        with patch("remote_actions.time.monotonic",return_value=time.monotonic()+61):
            self.assertFalse(self.click(send)["ok"])
        for change in [dict(mtime=2),dict(status="working"),dict(profile="Other")]:
            before = dict(self.agent)
            send = self.ask()["buttons"][0][0]
            self.agent.update(change)
            self.assertFalse(self.click(send)["ok"])
            self.agent.update(before)
        self.execute.assert_not_called()

    def test_refused(self):
        for text in ["/compact","!dir","--dangerously-skip-permissions",""]:
            self.assertFalse(self.ask(text)["ok"])
        self.assertFalse(self.request("task","@remote zzz999 salut")["ok"])
        for change in [dict(status="stuck"),dict(running=True),dict(project="ZF"),dict(wsl=True),
                       dict(engine="codex",running=True)]:
            before = dict(self.agent)
            self.agent.update(change)
            self.assertFalse(self.ask()["ok"])
            self.agent.clear()
            self.agent.update(before)
        self.agent["engine"] = "codex"
        self.assertTrue(self.ask()["ok"])
        self.execute.assert_not_called()
        self.save.assert_not_called()

    def test_normal_task(self):
        self.assertTrue(self.request("task","Verifică @remote")["ok"])
        self.save.assert_called_once()


if __name__ == "__main__":
    unittest.main()
