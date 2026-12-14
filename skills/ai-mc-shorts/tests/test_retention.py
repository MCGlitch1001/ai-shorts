"""Script linter, storyboard schema, publish pack, plan transforms and audio pacing. Standard library (+ ffmpeg)."""
import json
import shutil
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path

from helpers import audio, example, retention, tone_wav

import mcs
import publish
import storyboard

ARCHETYPES = list(retention.ARCHETYPES)


def codes(result, level="FAIL"):
    return {i["code"] for i in result["issues"] if i["level"] == level}


class LinterTest(unittest.TestCase):
    def test_examples_pass(self):
        for name in ARCHETYPES:
            with self.subTest(name):
                r = retention.lint_script(example(name), name)
                self.assertTrue(r["ok"], r["issues"])
                self.assertEqual(r["changes"], [])

    def test_word_count(self):
        r = retention.lint_script("One trick.\n\nTwo.\n\nBut three.\n\nFour.\n\nFive.\n\nSix.")
        self.assertIn("word_count", codes(r))
        self.assertIn("word_count", r["brief"] and codes(r))

    def test_banned_openers(self):
        for opener in ("If you want to smelt fast, ", "Did you know ", "Hey guys, ", "Today, "):
            with self.subTest(opener):
                text = opener + example()
                self.assertIn("banned_opener", codes(retention.lint_script(text, revise=False)))

    def test_auto_revise_removes_opener(self):
        r = retention.lint_script("Hey guys, " + example())
        self.assertTrue(r["ok"], r["issues"])
        self.assertTrue(r["changes"])
        self.assertTrue(r["revised"].startswith("One lava bucket"))

    def test_hook_over_16_words(self):
        text = example().replace("One lava bucket beats twelve coal.",
                                 "Here is a number that nobody in this game ever seems to bother checking about 12 coal and lava.")
        self.assertIn("hook_length", codes(retention.lint_script(text, revise=False)))

    def test_missing_beats_and_reset(self):
        self.assertIn("beats", codes(retention.lint_script(example().replace("\n\n", "\n"), revise=False)))
        paras = retention.split_beats(example())
        paras[2] = paras[1].split("\n")[0]   # repeats old information, no turn
        self.assertIn("reset_missing", codes(retention.lint_script("\n\n".join(paras), revise=False)))

    def test_reset_too_early(self):
        paras = retention.split_beats(example())
        paras[1] = "It is fast."
        self.assertIn("reset_timing", codes(retention.lint_script("\n\n".join(paras), revise=False)))

    def test_flat_walkthrough(self):
        paras = retention.split_beats(example())
        paras[3] = "You place a block.\n" * 10
        self.assertIn("flat_walkthrough", codes(retention.lint_script("\n\n".join(paras), revise=False)))

    def test_signature_gag_never_spoken(self):
        gag = retention.load_config(Path("/nonexistent"), {"signature_gag": True})["signature_gag"]
        text = example().replace("It's a decent furnace.", "It's a decent furnace.\nLove the smooth quartz.")
        self.assertIn("gag_spoken", codes(retention.lint_script(text, gag=gag, revise=False)))
        r = retention.lint_script(text, gag=gag)
        self.assertTrue(r["ok"], r["issues"])
        self.assertNotIn("quartz", r["revised"])

    def test_catalysts(self):
        self.assertIn("catalyst", codes(retention.lint_script(example(), catalyst="edition_reveal", revise=False)))
        text = example().replace("It's a decent furnace.", "Java only, sorry.")
        self.assertTrue(retention.lint_script(text, catalyst="edition_reveal")["ok"])
        with self.assertRaises(ValueError):
            retention.lint_script(text, catalyst="nope")


class StoryboardTest(unittest.TestCase):
    def test_all_archetypes_generate_valid_boards(self):
        for name in ARCHETYPES:
            with self.subTest(name):
                board = storyboard.generate(example(name), name)
                self.assertEqual([i for i in storyboard.validate(board) if i["level"] == "FAIL"], [])
                lengths = [s["t1"] - s["t0"] for s in board["shots"]]
                self.assertTrue(1.6 <= sum(lengths) / len(lengths) <= 2.2)
                self.assertLessEqual(max(lengths), 3.2)
                self.assertEqual(board["shots"][0]["at"], 0)

    def test_schema_rejects(self):
        def fails(mutate):
            board = storyboard.generate(example(), "exploit_compact")
            mutate(board)
            return [i["msg"] for i in storyboard.validate(board) if i["level"] == "FAIL"]

        self.assertTrue(fails(lambda b: b.pop("frame_0_hook_shot")))
        self.assertTrue(fails(lambda b: b["frame_0_hook_shot"].update(payoff_by_s=3)))
        self.assertTrue(fails(lambda b: b["shots"][3].update(shot_type="drone")))
        self.assertTrue(fails(lambda b: b["shots"][3].update(t1=b["shots"][3]["t0"] + 3.5, camera="static")))
        self.assertTrue(fails(lambda b: b["shots"][3].update(overlays=[{"kind": "sparkles"}])))
        self.assertTrue(fails(lambda b: [s.update(shot_type="wide") for s in b["shots"]]))

    def test_phrases_resolve_to_their_words(self):
        import edit
        script = example("update_news")
        words = storyboard.estimate_words(script)
        board = storyboard.generate(script, "update_news")
        for shot in board["shots"][1:]:
            self.assertAlmostEqual(edit.phrase_time(words, shot["at"]), shot["t0"], places=2)

    def test_compile_edit(self):
        board = storyboard.generate(example(), "exploit_compact")
        board["shots"][5]["overlays"] = [{"kind": "prohibited_badge", "offset": 0.2}]
        cfg = storyboard.compile_edit(board)
        self.assertEqual(cfg["shots"][0]["src"], "hook/hook")
        badge = next(g for g in cfg["graphics"] if g["kind"] == "prohibited_badge")
        self.assertEqual(badge["at"], board["shots"][5]["at"])
        self.assertEqual(badge["offset"], 0.2)

    def test_enforce_pacing_splits_long_shots(self):
        words = [{"w": "a", "t0": i * 0.4, "t1": i * 0.4 + 0.3} for i in range(20)]
        shots, notes = storyboard.enforce_pacing([{"t": 0.0, "camera": "static"}], words, 8.0)
        edges = [s["t"] for s in shots] + [8.0]
        self.assertTrue(notes)
        self.assertLessEqual(max(b - a for a, b in zip(edges, edges[1:])), 3.2)
        self.assertEqual(shots[1]["zoom"], storyboard.PUNCH_ZOOM)
        self.assertAlmostEqual(shots[1]["resume"], shots[1]["t"])


class PublishTest(unittest.TestCase):
    def test_no_spoilers(self):
        for name in ARCHETYPES:
            for catalyst in retention.CATALYSTS:
                with self.subTest(name=name, catalyst=catalyst):
                    pack = publish.build(example(name), name, catalyst)
                    self.assertEqual(publish.validate(pack, example(name)), [])
                    self.assertLess(len(pack["youtube"]["title"]), 55)
                    self.assertTrue(3 <= len(pack["instagram"]["hashtags"]) <= 5)

    def test_spoiler_is_caught(self):
        pack = publish.build(example(), "exploit_compact", "understated_claim")
        pack["instagram"]["caption"] = "dripstone makes lava free"
        self.assertTrue(any("dripstone" in e for e in publish.validate(pack, example())))


class PlanTest(unittest.TestCase):
    def test_signature_gag_swaps_set_only(self):
        gag = retention.load_config(Path("/nonexistent"), {"signature_gag": True})["signature_gag"]
        plan = {"set": [{"floor": "stone"}], "setup": ["setblock ~ ~ ~ stone"]}
        self.assertTrue(retention.apply_signature_gag(plan, gag))
        self.assertEqual(plan["set"][0]["floor"], "smooth_quartz")
        self.assertEqual(plan["setup"], ["setblock ~ ~ ~ stone"])
        self.assertFalse(retention.apply_signature_gag({"set": [{"floor": "stone"}]}, {"enabled": False}))

    def test_lighting(self):
        plan = {"export": {}}
        retention.apply_lighting(plan)
        self.assertEqual(plan["export"]["timeOfDay"], 6000)
        nether = {"stage": {"dimension": "nether"}}
        retention.apply_lighting(nether)
        self.assertIn("light[level=15]", nether["setup"][0])
        lapse = {"events": [{"cmd": "!timelapse 0 24000 40"}]}
        retention.apply_lighting(lapse)
        self.assertNotIn("export", lapse)


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class AudioTest(unittest.TestCase):
    def test_tighten_caps_gaps_and_moves_words(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "v.wav"
            spans = [(0.0, 0.4), (1.2, 1.6), (2.8, 3.2)]
            tone_wav(wav, spans, 3.3)
            words = [{"w": w, "t0": a, "t1": b} for w, (a, b) in zip(["one", "two", "three"], spans)]
            moved, removed = audio.tighten(wav, words, "one two. three")
            self.assertAlmostEqual(moved[1]["t0"] - moved[0]["t1"], 0.18, delta=0.03)
            self.assertAlmostEqual(moved[2]["t0"] - moved[1]["t1"], 0.30, delta=0.03)
            self.assertAlmostEqual(removed, 0.62 + 0.90, delta=0.06)

    def test_pace_reaches_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "v.wav"
            spans = [(i * 0.4, i * 0.4 + 0.36) for i in range(30)]
            tone_wav(wav, spans, 12.0)
            words = [{"w": "w", "t0": a, "t1": b} for a, b in spans]
            _, stats = audio.pace_voice(wav, words, "w " * 30, 165)
            self.assertAlmostEqual(stats["wpm"], 165, delta=8)

    def test_bgm_lands_at_target_loudness(self):
        with tempfile.TemporaryDirectory() as tmp:
            loop = audio.bgm_source("auto", Path(tmp), Path(tmp))
            bed = audio.at_loudness(loop, Path(tmp) / "bed.wav", -22, seconds=30)
            self.assertAlmostEqual(audio.lufs(bed), -22, delta=1.5)


class ShowItIn3DTest(unittest.TestCase):
    def test_storyboard_rejects_graphs_and_too_many_popups(self):
        board = storyboard.generate(example(), "exploit_compact")
        self.assertEqual([o for shot in board["shots"] for o in shot["overlays"]], [])
        board["shots"][1]["overlays"] = [{"kind": "graphic_diagram", "items": [{"label": "A", "value": 1},
                                                                              {"label": "B", "value": 2}]}]
        for shot in board["shots"][2:6]:
            shot["overlays"] = [{"kind": "hud_flash", "text": "+1"}]
        msgs = " ".join(i["msg"] for i in storyboard.validate(board) if i["level"] == "FAIL")
        self.assertIn("no flat graphs", msgs)
        self.assertIn("screen pop-ups", msgs)

    def test_plans_need_in_world_visuals(self):
        def project(*visuals):
            plans = [(None, f"s{n}", {"visuals": [{"type": v}] if v else []}) for n, v in enumerate(visuals)]
            return SimpleNamespace(retention=True, plans=lambda: plans)
        self.assertEqual(mcs._visual_issues(project("measure", "counter", "tower", None)), [])
        self.assertIn("only 1 of 3", mcs._visual_issues(project("measure", None, None))[0])
        self.assertIn('"bars" is a graph', mcs._visual_issues(project("bars", "measure", "counter", "tower"))[0])


if __name__ == "__main__":
    unittest.main()
