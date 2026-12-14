"""The fixed outro: added to the script, left out of the writing rules, one shot of the jumping player."""
import unittest

from helpers import example, retention

import outro
import publish
import storyboard


class OutroTest(unittest.TestCase):
    def test_append_and_strip(self):
        script = "One line.\nTwo lines."
        with_outro = outro.append(script)
        self.assertTrue(outro.has(with_outro))
        self.assertEqual(outro.append(with_outro), with_outro)
        self.assertEqual(outro.strip(with_outro).strip(), script)
        self.assertEqual(outro.strip(script), script)
        self.assertEqual(outro.strip("Done now. " + outro.LINE).strip(), "Done now.")

    def test_writing_rules_ignore_it(self):
        script = example("exploit_compact")
        plain = retention.lint_script(script, "exploit_compact")
        result = retention.lint_script(outro.append(script), "exploit_compact")
        self.assertEqual(result["issues"], plain["issues"])
        self.assertTrue(outro.has(result["revised"]))

    def test_storyboard_ends_on_one_outro_shot(self):
        script = outro.append(example("exploit_compact"))
        board = storyboard.generate(script, "exploit_compact")
        last = board["shots"][-1]
        self.assertEqual([s["src"] for s in board["shots"]].count("outro/outro"), 1)
        self.assertEqual((last["src"], last["words"]), ("outro/outro", outro.LINE))
        self.assertEqual(board["beats"][-2]["name"], "closer")
        self.assertEqual([i for i in storyboard.validate(board) if i["level"] == "FAIL"], [])

    def test_publish_pack_ignores_it(self):
        script = example("exploit_compact")
        self.assertEqual(publish.spoiler_terms(outro.append(script)), publish.spoiler_terms(script))

    def test_plan_keeps_the_jumping_and_punching(self):
        data = outro.plan("x-outro", "short", 1080, 1920)
        self.assertEqual(outro.plan_issues([("outro", data)]), [])
        self.assertTrue(outro.plan_issues([("hook", data)]))
        data["actions"] = []
        self.assertTrue(outro.plan_issues([("outro", data)]))


if __name__ == "__main__":
    unittest.main()
