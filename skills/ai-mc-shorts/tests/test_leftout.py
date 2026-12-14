"""The left-out answer: the record, the claim and hint checks, and that the left-out thing appears nowhere."""
import json
import tempfile
import unittest
from pathlib import Path

from helpers import EXAMPLES, example

import leftout


def project(folder, record=None, script="A hay bale takes most of that damage.\n", **files):
    folder = Path(folder)
    if record is not False:
        (folder / leftout.FILE).write_text(json.dumps({**leftout.EXAMPLE, **(record or {})}))
    (folder / "script.txt").write_text(script)
    for name, text in files.items():
        path = folder / name.replace("__", "/").replace("_json", ".json").replace("_md", ".md")
        path.parent.mkdir(exist_ok=True)
        path.write_text(text if isinstance(text, str) else json.dumps(text))
    return folder


class LeftOutTest(unittest.TestCase):
    def run_check(self, parts=leftout.PARTS, **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            return " ".join(leftout.check(project(tmp, **kwargs), parts))

    def test_a_good_project_passes(self):
        self.assertEqual(self.run_check(), "")

    def test_the_record_is_required(self):
        self.assertIn("BEFORE the script", self.run_check(record=False))

    def test_obscure_or_technical_answers_fail(self):
        for bad, expect in (({"left_out": "slime block", "comment": "use a slime block"}, "1st or 2nd"),
                            ({"left_out": "twisting vines"}, "1st or 2nd"),
                            ({"casual_answers": ["sneak 2 ticks early", "hay", "slime"], "left_out": "sneak 2 ticks early",
                              "comment": "sneak 2 ticks early"}, "no numbers or technical"),
                            ({"known_from": "wiki"}, "known_from"),
                            ({"comment": "you can also place water just before you hit the floor"}, "6 words"),
                            ({"casual_answers": ["water bucket"]}, "3 or more")):
            with self.subTest(bad):
                self.assertIn(expect, self.run_check(("record",), record=bad))

    def test_false_claims_fail(self):
        for line in ("A hay bale is the only way.", "Slime is the best landing.", "Nothing else works.",
                     "There are three ways to survive.", "It saves you every time.", "This is the only way.",
                     "This is the way to live.", "You can't survive it without a bale.", "Nothing can stop it.",
                     "The perfect way to land.", "Just one trick saves you."):
            with self.subTest(line):
                self.assertIn("wrong information", self.run_check(script=line + "\n"))
        self.assertIn("publish_pack.json says", self.run_check(publish_pack_json={"title": "The best way down"}))
        self.assertIn("edit.json says", self.run_check(edit_json={"graphics": [{"text": "ONLY WAY"}]}))

    def test_claims_are_checked_without_a_left_out_record(self):
        self.assertIn("wrong information", self.run_check(("script",), record=False, script="It is the only way.\n"))
        self.assertEqual(self.run_check(("script",), record=False, script="Comment your base size.\n"), "")

    def test_words_that_may_overstate_only_warn(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = project(tmp, script="A creeper never climbs.\n")
            self.assertEqual(leftout.check(folder), [])
            self.assertIn('"never"', " ".join(leftout.warnings(folder)))

    def test_hints_fail(self):
        for line in ("Did I miss one?", "There is another way.", "Or is it?"):
            with self.subTest(line):
                self.assertIn("hints", self.run_check(script=line + "\n"))

    def test_the_left_out_thing_appears_nowhere(self):
        for where, files in (("script.txt", {"script": "Keep water buckets handy.\n"}),
                             ("plans", {"plans__proof_json": {"setup": ["give @p minecraft:water_bucket"]}}),
                             ("edit.json", {"edit_json": {"graphics": [{"label": "MLG"}]}}),
                             ("publish_pack.json", {"publish_pack_json": {"hashtags": ["#water-bucket"]}})):
            with self.subTest(where):
                self.assertIn("names or shows", self.run_check(**files))

    def test_similar_words_are_not_the_thing(self):
        record = {"casual_answers": ["bed", "torch", "door"], "left_out": "bed", "also_called": ["beds"],
                  "comment": "just use a bed"}
        self.assertEqual(self.run_check(record=record, script="Bedrock is below you.\n"), "")

    def test_the_example_scripts_make_no_claims(self):
        for path in sorted(EXAMPLES.glob("*.txt")):
            with self.subTest(path.stem):
                self.assertEqual(self.run_check(("script",), script=example(path.stem)), "")


if __name__ == "__main__":
    unittest.main()
