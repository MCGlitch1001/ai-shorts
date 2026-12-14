"""python3 -m unittest discover -s tests   (from skills/ai-roblox-shorts)"""
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
TEMPLATE = SKILL / "template"
SCRIPTS = TEMPLATE / "scripts"
EXAMPLES = SKILL / "references" / "examples"
STUBS = Path(__file__).resolve().parent / "stubs"
sys.path.insert(0, str(SCRIPTS))

import publish  # noqa: E402
import retention  # noqa: E402

try:
    import numpy  # noqa: F401
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False


def example(name="exploit_compact"):
    return (EXAMPLES / f"{name}.txt").read_text(encoding="utf-8")


def cfg(**over):
    c = json.loads(json.dumps(retention.DEFAULTS))
    c.update(over)
    return c


def story_and_final(shot_frames=54, shots=12, hook=True, vfx=()):
    """Close and wide shots in turn, each pushing in."""
    cams, story = [], []
    for i in range(shots):
        dist = 7 if i % 2 == 0 else 30
        cams.append({"frames": shot_frames, "look": "DAY_SUN", "camera": {"keys": [
            {"f": 0, "pos": [0, 4, dist], "target": [0, 4, 0]}, {"f": shot_frames - 1, "pos": [0, 4, dist * 0.93],
                                                                 "target": [0, 4, 0]}]}})
        story.append({"id": str(i), "vfx": (list(vfx) or [{"type": "label", "text": "12"}]) if i < 3 else []})
    data = {"shots": story}
    if hook:
        data["frame_0_hook_shot"] = {"kind": "anomaly", "payoff_by_s": 0.5, "description": "a house is dragged past"}
    return data, {"shots": {"fps": 30, "width": 720, "height": 960, "shots": cams}}


def codes(issues):
    return {i["code"] for i in issues if i["level"] == "FAIL"}


class LintTest(unittest.TestCase):
    def test_every_archetype_example_passes(self):
        for name in retention.ARCHETYPES:
            result = retention.lint_script(example(name), name)
            self.assertTrue(result["ok"], (name, result["issues"]))

    def test_banned_opener_is_removed(self):
        result = retention.lint_script("Hey guys, " + example(), "exploit_compact")
        self.assertTrue(result["ok"], result["issues"])
        self.assertIn("banned opener", " ".join(result["changes"]))

    def test_missing_reset_fails_with_a_brief(self):
        paras = retention.split_beats(example())
        result = retention.lint_script("\n\n".join(paras[:2] + paras[3:]), "exploit_compact")
        self.assertFalse(result["ok"])
        self.assertIn("beats", codes(result["issues"]))
        self.assertIn("reset", result["brief"])

    def test_minecraft_only_catalyst_is_rejected(self):
        with self.assertRaises(ValueError):
            retention.lint_script(example(), "exploit_compact", "edition_reveal")

    def test_signature_is_never_said(self):
        gag = {"enabled": True, "name": "golden goose", "banned_words": ["goose"]}
        self.assertIn("gag_spoken", codes(retention.check_script_text(example(), gag=gag)))

    def test_config_layers(self):
        with tempfile.TemporaryDirectory() as tmp:
            studio, project = Path(tmp), Path(tmp) / "p"
            (studio / "lab").mkdir()
            project.mkdir()
            (studio / "lab" / "config.json").write_text(json.dumps({"retention": {"archetype": "two_in_one_hack", "wpm": 170}}))
            (project / "retention.json").write_text(json.dumps({"archetype": "update_news"}))
            c = retention.load_config(project, studio)
            self.assertEqual((c["archetype"], c["wpm"]), ("update_news", 170))

    def test_script_check_uses_the_retention_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            (project / "script.txt").write_text(example())
            (project / "retention.json").write_text("{}")
            r = subprocess.run([sys.executable, str(SCRIPTS / "script_check.py"), str(project / "script.txt")],
                               capture_output=True, text=True)
            self.assertIn("retention rules pass, nothing copied", r.stdout, r.stdout + r.stderr)


class StoryCheckTest(unittest.TestCase):
    def test_good_story_passes(self):
        story, final = story_and_final()
        self.assertEqual(codes(retention.check_story(story, final, cfg())), set())

    def test_hook_shot_is_required(self):
        story, final = story_and_final(hook=False)
        self.assertIn("hook_shot", codes(retention.check_story(story, final, cfg())))

    def test_slow_pacing_fails(self):
        story, final = story_and_final(shot_frames=135)
        self.assertIn("pacing", codes(retention.check_story(story, final, cfg())))

    def test_static_shots_have_a_tighter_cap(self):
        story, final = story_and_final()
        shot = final["shots"]["shots"][0]
        shot["frames"] = 105                                     # 3.5 s: fine while moving
        self.assertNotIn("shot 1", str(retention.check_story(story, final, cfg())))
        shot["camera"]["keys"][1] = dict(shot["camera"]["keys"][0], f=104)
        self.assertIn("shot 1", str(retention.check_story(story, final, cfg())))

    def test_overlays_and_signature(self):
        story, final = story_and_final()
        story["shots"][4]["overlays"] = [{"kind": "cutaway_timelapse"}, {"kind": "hud_flash"}]
        on = cfg(signature_gag={"enabled": True, "name": "duck", "banned_words": []})
        self.assertEqual(codes(retention.check_story(story, final, on)), {"overlay", "signature"})
        story, final = story_and_final(vfx=[{"type": "props", "signature": True}])
        self.assertEqual(codes(retention.check_story(story, final, on)), set())


class PublishTest(unittest.TestCase):
    def test_no_spoilers_in_any_archetype(self):
        for name in retention.ARCHETYPES:
            script = example(name)
            pack = publish.build(script, name, "understated_claim")
            self.assertEqual(publish.validate(pack, script), [], name)
            self.assertLess(len(pack["youtube"]["title"]), 55)
            self.assertIn("#roblox", pack["instagram"]["hashtags"])


class ShowItIn3DTest(unittest.TestCase):
    def test_graphs_and_too_many_popups_fail(self):
        story, final = story_and_final()
        story["shots"][0]["overlays"] = [{"kind": "graphic_diagram", "items": [{"label": "a", "value": 1},
                                                                             {"label": "b", "value": 2}]}]
        for s in story["shots"][1:5]:
            s["overlays"] = [{"kind": "hud_flash", "text": "+1"}]
        found = codes(retention.check_story(story, final, retention.DEFAULTS))
        self.assertTrue({"graph", "popups"} <= found, found)

    def test_something_must_be_built(self):
        story, final = story_and_final()
        for s in story["shots"]:
            s["vfx"] = []
        self.assertIn("visuals", codes(retention.check_story(story, final, retention.DEFAULTS)))


@unittest.skipUnless(shutil.which("node"), "needs node")
class OverlayModuleTest(unittest.TestCase):
    def test_overlays_and_blocky_captions(self):
        r = subprocess.run(["node", str(Path(__file__).parent / "overlay_module.mjs")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


@unittest.skipUnless(HAS_NUMPY and shutil.which("ffmpeg"), "needs numpy and ffmpeg")
class AudioTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.env = dict(os.environ, PYTHONPATH=str(STUBS))
        # 40 tones as words: every fifth ends a sentence, with long gaps everywhere
        rate, samples, words, t = 48000, [], [], 0.0
        for i in range(40):
            gap = 0.8 if i % 5 == 4 else 0.5
            words.append({"w": f"w{i}." if i % 5 == 4 else f"w{i}", "t": t, "end": t + 0.4})
            samples += [int(9000 * math.sin(2 * math.pi * 220 * n / rate)) for n in range(int(0.4 * rate))]
            samples += [0] * int(gap * rate)
            t += 0.4 + gap
        with wave.open(str(self.dir / "voice.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(struct.pack(f"<{len(samples)}h", *samples))
        (self.dir / "words.json").write_text(json.dumps({"speech_end": words[-1]["end"], "words": words}))
        self.speech = 40 * 0.4

    def tearDown(self):
        self.tmp.cleanup()

    def run_script(self, *args):
        r = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, env=self.env,
                           cwd=str(self.dir))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def seconds(self, name):
        with wave.open(str(self.dir / name), "rb") as w:
            return w.getnframes() / w.getframerate()

    def test_pauses_are_capped(self):
        self.run_script(SCRIPTS / "tighten_pauses.py", "voice.wav", "words.json", "tight.wav", "--retention", "--wpm", "0")
        inside, after = 32, 8                                    # gaps after word 0..38, plus the trailing one
        expected = self.speech + inside * 0.18 + (after - 1) * 0.30 + 0.8
        self.assertAlmostEqual(self.seconds("tight.wav"), expected, delta=0.6)

    def test_pace_is_set_after_the_pauses_are_cut(self):
        out = self.run_script(SCRIPTS / "tighten_pauses.py", "voice.wav", "words.json", "tight.wav", "--retention",
                              "--wpm", "110")                    # about 100 once the gaps are cut
        self.assertIn("paced:", out)
        seconds = self.seconds("tight.wav") - 0.7                # the trailing gap is not speech
        # each capped pause comes out a few hundredths long on these tones, so the pace lands just under
        self.assertTrue(103 <= 40 / seconds * 60 <= 113, (40 / seconds * 60, out))

    def test_mix_is_at_minus_14_lufs(self):
        import bgm
        out = self.run_script(SCRIPTS / "mix_audio.py", "voice.wav", "words.json", "mix.wav", "--retention")
        self.assertIn("lo-fi loop", out)
        self.assertAlmostEqual(bgm.lufs(self.dir / "mix.wav"), -14.0, delta=1.0)

    def test_audit_reads_final_json(self):
        story, final = story_and_final(shots=32)
        (self.dir / "final.json").write_text(json.dumps(final))
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=gray:s=720x960:r=30:d=57.6",
                        "-f", "lavfi", "-i", "sine=d=57.6", "-shortest", str(self.dir / "v.mp4")], check=True)
        self.run_script(SCRIPTS / "qa_audit.py", "v.mp4", "--final", "final.json")
        report = json.loads((self.dir / "v_audit.json").read_text())
        found = codes(report["issues"])
        self.assertNotIn("safe_zone", found)
        self.assertNotIn("duration", found)
        self.assertTrue((self.dir / "v_safezone.png").exists())


if __name__ == "__main__":
    unittest.main()
