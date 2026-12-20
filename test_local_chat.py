import json
import unittest
from unittest.mock import patch
from pathlib import Path
import local_chat as chat


class LocalChatTests(unittest.TestCase):
    def setUp(self):
        self.agent = dict(project="Project",cwd=str(Path.cwd()),title="Tester",engine="codex",status="working",
                          usage={"minute":{"fresh":1000,"requests":2,"burn":60}},last_prompt="PRIVATE")
        self.request = dict(model="qwen3.5:9b",project="Project",text="status",history=[])

    def test_isolation(self):
        data = chat.facts(self.request,[self.agent,dict(self.agent,project="Other",title="PRIVATE")],[])
        self.assertNotIn("PRIVATE", json.dumps(data))
        self.assertEqual(len(data["agents"]),1)
        self.assertEqual(chat.facts({},[self.agent],[]),{})
        with self.assertRaises(ValueError):
            chat.facts(dict(self.request,folder="unknown"),[self.agent],[])

    def test_short_prompt_never_loads_ollama(self):
        with patch("local_chat.installed") as installed:
            for text in ("pregateste taskuri","Pregătește task-uri!", "plan tasks"):
                d=dict(self.request,project="",text=text,style="strict")
                answer=chat.chat(d,[],[])
                self.assertEqual(answer["reply"],"Ce vrei să obții?")
                self.assertEqual(answer["tokens"],0)
                self.assertEqual(chat.chat(dict(d,replyLang="en"),[],[])["reply"],"What do you want to achieve?")
            installed.assert_not_called()

    def test_response_options(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp, patch.object(chat,"PREFS",Path(tmp)/"preferences.json"),patch("local_chat.installed",return_value=[]):
            d=dict(op="profile_local_preferences",replyLang="en",style="professional")
            self.assertTrue(chat.chat(d,[],[])["ok"])
            self.assertFalse(chat.chat(dict(d,replyLang="sq"),[],[])["ok"])
            self.assertFalse(chat.chat(dict(d,style="other"),[],[])["ok"])
            prefs=chat.chat(dict(op="profile_local_models"),[],[])["preferences"]
            self.assertEqual(prefs,dict(replyLang="en",style="professional"))

    def test_check_without_model(self):
        with patch("local_chat.git_summary",return_value={"status_entries":1}):
            data=chat.facts(dict(self.request,folder=str(Path.cwd())),[self.agent],[])
            self.assertEqual(data["git"]["status_entries"],1)

    def test_eligibility_is_computed_locally(self):
        profile=dict(name="PRIVATE",engine="codex",folder=self.agent["cwd"],tasks=["code"],reserve=10,
                     left=4,busy=False,paused=False)
        choices=chat.facts(self.request,[self.agent],[],[profile,dict(profile,left=72),
                          dict(profile,left=98,paused=True),dict(profile,folder="other")])["routing"]
        self.assertNotIn("PRIVATE",json.dumps(choices))
        self.assertEqual([x["eligible_roles"] for x in choices],[[],["code"],[]])

    def test_cloud_model_rejected(self):
        with patch("local_chat.http.client.HTTPConnection") as http:
            self.assertFalse(chat.chat(dict(self.request,model="other:cloud"),[],[])["ok"])
            http.assert_not_called()
            res=http.return_value.getresponse.return_value
            res.status=200
            res.read.return_value=b'{"models":[{"name":"qwen3.5:9b","size":7000000000,"remote_host":"cloud"}]}'
            self.assertFalse(chat.chat(self.request,[self.agent],[])["ok"])
            self.assertEqual(http.return_value.request.call_count,1)

    def test_chat_no_execution(self):
        with patch("local_chat.http.client.HTTPConnection") as http,patch("local_chat.subprocess.run") as shell:
            res=http.return_value.getresponse.return_value
            res.status=200
            res.read.side_effect=[b'{"models":[{"name":"qwen3.5:9b","size":6600000000}]}',
                                  b'{"message":{"content":"<script>test</script>"},"eval_count":9}']
            reply=chat.chat(self.request,[self.agent],[])
            self.assertEqual(reply["tokens"],9)
            shell.assert_not_called()
            self.assertNotIn("PRIVATE",http.return_value.request.call_args.args[2])
            body=json.loads(http.return_value.request.call_args.args[2])
            self.assertEqual(body["options"]["num_predict"],360)
            self.assertIn("exclusiv în română",body["messages"][0]["content"])
            self.assertEqual(http.call_args.args[0],"127.0.0.1")
        self.assertFalse(chat.routing.LOCAL.locked())
