"""python3 -m unittest discover tests    (all data here is invented)"""
import importlib.util
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("recent", os.path.join(HERE, "../scripts/claude-recent.py"))
recent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recent)
NOW = datetime(2030, 1, 2, 12, 0, tzinfo=timezone.utc)
HUMAN = {"kind": "human"}


def user(text, mins, **extra):
    stamp = (NOW - timedelta(minutes=mins)).isoformat().replace("+00:00", "Z")
    return {"type": "user", "uuid": f"{text}-{mins}", "timestamp": stamp, "cwd": "/srv/bakery",
            "entrypoint": "cli", "origin": HUMAN, "message": {"content": text}, **extra}


def claude(text, stop="end_turn"):
    return {"type": "assistant", "message": {"stop_reason": stop, "content": [{"type": "text", "text": text}]}}


class Recent(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, rows, project="-srv-bakery"):
        path = os.path.join(self.tmp.name, project, name + ".jsonl")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r) + "\n" for r in rows)
        last = max((recent.when(r["timestamp"]).timestamp() for r in rows if "timestamp" in r), default=0)
        os.utime(path, (last, last))

    def show(self, count=15, per=3, cols=80):
        return recent.render(recent.collect(self.tmp.name, count, per), cols, False, NOW)

    def test_summary_block_is_the_answer(self):
        self.write("a", [user("fix the oven page", 5), claude("Looking.", "tool_use"),
                         claude("Long story.\n\n**📌 Summary:** Oven page fixed.")])
        out = self.show()
        self.assertIn("▌ BAKERY", out)
        self.assertIn("5 min ago", out)
        self.assertIn("You:    fix the oven page", out)
        self.assertIn("Claude: Oven page fixed.", out)
        self.assertNotIn("Long story", out)

    def test_first_paragraph_without_summary(self):
        self.write("a", [user("price?", 5), claude("Bread is 3.\n\nMore detail.")])
        self.assertIn("Claude: Bread is 3.\n", self.show())

    def test_unfinished_turn_says_so(self):
        self.write("a", [user("bake", 5), claude("Mixing.", "tool_use")])
        self.assertIn("(no final answer) Mixing.", self.show())

    def test_only_what_the_person_typed(self):
        self.write("a", [
            user("real question", 9), claude("Real answer."),
            user("side", 8, isSidechain=True), user("meta", 7, isMeta=True), user("cron job", 6, entrypoint="sdk-cli"),
            user("agent finished", 5, origin={"kind": "task-notification"}),
            user("<command-name>/clear</command-name>", 4, origin=None), user("/model opus", 3),
            user([{"type": "tool_result", "content": "tool output"}], 2, origin=None)])
        out = self.show()
        self.assertEqual(out.count("You:"), 1)
        self.assertIn("real question", out)

    def test_message_sent_mid_turn_shares_the_answer(self):
        queued = user("", 4)
        queued.update(type="attachment", attachment={"type": "queued_command", "commandMode": "prompt",
                                                     "origin": HUMAN, "prompt": "and rye"})
        self.write("a", [user("bake wheat", 5), queued, claude("Both baked.")])
        out = self.show()
        self.assertIn("bake wheat + and rye", out)
        self.assertEqual(out.count("You:"), 1)

    def test_newest_first_with_limits_and_topic(self):
        rows = []
        for i in range(5):
            rows += [user(f"bread {i}", 100 - i), claude(f"Done {i}.")]
        self.write("a", rows)
        self.write("b", [user("cake", 10), claude("Cake done.")], "-srv-cakes")
        out = self.show(count=3, per=2)
        self.assertLess(out.index("cake"), out.index("bread 4"))
        self.assertLess(out.index("bread 4"), out.index("bread 3"))
        self.assertNotIn("bread 2", out)
        self.assertIn("Topic: bread 0", out)
        self.assertIn("+ 3 earlier", out)
        self.assertEqual(self.show(count=1).count("You:"), 1)

    def test_same_conversation_in_two_files_counts_once(self):
        rows = [user("bake", 5), claude("Baked.")]
        self.write("a", rows)
        self.write("a", rows, "-srv-link")
        self.write("resumed", rows)
        self.assertEqual(self.show().count("You:"), 1)

    def test_secrets_and_escapes_are_removed(self):
        fake = "Ab1" * 12
        for text in ("mail joe@example.com", "password: hunter2", "senha é abc123!", "sk-" + fake, "key " + fake,
                     "https://joe:hunter2@example.com/x", "Bearer " + fake):
            got = recent.clean(text)
            self.assertRegex(got, r"\[(hidden|e-mail)\]", text)
            for leak in ("joe", "hunter2", "abc123", fake):
                self.assertNotIn(leak, got)
        self.assertEqual(recent.clean("a\x1b]0;x\x07b /srv/some-long-folder-name/2030/file-name.txt"),
                         "a ]0;x b /srv/some-long-folder-name/2030/file-name.txt")

    def test_fits_a_phone(self):
        self.write("a", [user("bolo de cenoura 🥕 " * 30, 5), claude("https://example.com/" + "long/" * 40)])
        for cols in (30, 45, 80):
            for line in self.show(cols=cols).split("\n"):
                self.assertLessEqual(recent.width(line), cols)

    def test_empty(self):
        self.assertIn("No conversations", self.show())


if __name__ == "__main__":
    unittest.main()
