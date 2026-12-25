import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server
import speech

NOW = 1_000_000


def agent(n, title, status, text="", age=60, **more):
    return dict(id=n, title=title, project="Shop", status=status, last_text=text, age=age, mtime=NOW - age, asks=None, **more)


class Words(unittest.TestCase):
    def test_markdown_becomes_sentences(self):
        t = speech.plain("## Gata ✅\n\n**Am pus** `C:\\work\\app\\file.py` pe [GitHub](https://x.y/z), commit 571c6f8\n\n```py\nsecret()\n```\n"
                         "| Ce | Unde |\n|---|---|\n| teste | trec |\n- src/app/main.js -> snake_case\n---\nVezi https://a.b/c")
        self.assertEqual(t, "Gata.\nAm pus file.py pe GitHub, commit.\nCe, Unde.\nteste, trec.\nmain.js, snake_case.\nVezi link.")

    def test_an_unclosed_code_block_and_numbers_stay_safe(self):
        self.assertEqual(speech.plain("Sunt 1234567 rânduri\n```\nrm x"), "Sunt 1234567 rânduri.")
        self.assertEqual(speech.plain(None), "")

    def test_language_and_cut(self):
        self.assertEqual(speech.language("Am reparat testul și merge", "en"), "ro")
        self.assertEqual(speech.language("The test is fixed and it works", "ro"), "en")
        self.assertEqual(speech.language("", "ro"), "ro")
        self.assertEqual(speech.cut("Unu doi. Trei patru cinci", 15), "Unu doi.")
        self.assertEqual(speech.cut("There is work to do.\nThree things:\n1. Take the disk out now", 40), "There is work to do.")
        self.assertEqual(speech.plain("Done.\n| a | b |\n|---|---|\n| c | d |", False), "Done.")

    def test_ago(self):
        self.assertEqual([speech.ago(x, True) for x in (5, 60, 300, 1500, 3600, 7200, 86400)],
                         ["chiar acum", "acum un minut", "acum 5 minute", "acum 25 de minute", "acum o oră", "acum 2 ore", "acum o zi"])
        self.assertEqual(speech.ago(7200, False), "2 hours ago")


class Said(unittest.TestCase):
    def test_one_agent(self):
        a = agent("a", "👑 Lider", "waiting")
        text, lang = speech.one(a, (NOW - 300, "**Am terminat** și este gata."), [], NOW)
        self.assertEqual(lang, "ro")
        self.assertEqual(text, "Lider.\nNu lucrează acum.\nUltimul mesaj, acum 5 minute.\nAm terminat și este gata.")

    def test_a_request_names_the_tool_never_the_command(self):
        r = {"sid": "a", "kind": "approval", "tool": "Bash", "input": {"command": "secret-thing"}}
        for text, _ in (speech.one(agent("a", "x", "stuck"), None, [r], NOW), speech.everyone([agent("a", "x", "stuck")], [r], NOW)):
            self.assertIn("permission for Bash", text)
            self.assertNotIn("secret", text)

    def test_a_long_answer_is_cut_and_says_so(self):
        text, _ = speech.one(agent("a", "x", "working"), (NOW, "This is done. " * 900), [], NOW)
        self.assertLess(len(text), speech.LONG + 200)
        self.assertTrue(text.endswith("The rest is in the conversation."))

    def test_everyone(self):
        q = {"sid": "a", "kind": "question", "questions": [{"question": "Which color?"}]}
        text, lang = speech.everyone([agent("a", "design", "stuck"), agent("b", "backend", "working", "The tests are running."),
                                      agent("c", "review", "sleeping", "It is done.", 7200), agent("d", "old", "sleeping", "The end.", 90000)], [q], NOW)
        self.assertEqual(lang, "en")
        self.assertIn("One agent waits for you.\nOne is working.\ndesign, on Shop. It asks you: Which color?", text)
        self.assertIn("backend, on Shop is working. The tests are running.", text)
        self.assertIn("review, on Shop, 2 hours ago. It is done.", text)
        self.assertNotIn("old", text)

    def test_nobody(self):
        self.assertEqual(speech.everyone([], [], NOW, "ro")[0], "Progres.\nNiciun agent nu te așteaptă.\nNiciun agent nu lucrează.")


class Sound(unittest.TestCase):
    def test_only_its_own_files_can_be_asked_for(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(speech, "DIR", Path(t) / "speech"):
            (Path(t) / "speech").mkdir()
            good = "a" * 24 + ".mp3"
            (Path(t) / "speech" / good).write_bytes(b"x")
            self.assertTrue(speech.path(good))
            for bad in ("../config.json", good + "/..", "a" * 24 + ".txt", "", None, "b" * 24 + ".wav"):
                self.assertIsNone(speech.path(bad))

    def test_no_voice_leaves_no_files(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(speech, "DIR", Path(t)), mock.patch.object(speech, "_run", return_value=False):
            self.assertIsNone(speech.make("hello", "en"))
            self.assertEqual(list(Path(t).iterdir()), [])

    def test_the_answer_of_the_server(self):
        chat = lambda sid: {"items": [{"k": "agent", "t": NOW, "text": "The first."}, {"k": "me", "t": NOW, "text": "and?"}, {"k": "steps", "t": NOW, "steps": []}]}
        with mock.patch.object(speech, "make", return_value=None):
            r = server.listen([agent("a", "x", "working")], [], chat, {"sid": "a"})
            self.assertTrue(r["ok"] and "The first." in r["text"] and r["ref"] is None)
            self.assertEqual(server.listen([], [], chat, {"sid": "a"}), {"ok": False})
            self.assertNotIn("x,", server.listen([agent("a", "x", "working")], [], chat, {"project": "Other"})["text"])


if __name__ == "__main__":
    unittest.main()
