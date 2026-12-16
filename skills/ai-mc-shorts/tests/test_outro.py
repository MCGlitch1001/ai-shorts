"""The outro: filmed once, said twice (YouTube / Instagram), faded to black over the last words."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from helpers import example, retention, tone_wav

import outro
import publish
import storyboard

try:
    from PIL import Image
except ImportError:
    Image = None


def say(folder, variant, seconds):
    """A stand-in outro voice and its word timings (one word per 0.3 s)."""
    names = outro.voice_names(variant)
    words = outro.line(variant, "noob").split()
    step = seconds / len(words)
    rows = [{"w": w, "t0": round(i * step, 3), "t1": round(i * step + step * 0.9, 3)} for i, w in enumerate(words)]
    tone_wav(folder / names["voice"], [(r["t0"], r["t1"]) for r in rows], seconds + 0.2)
    (folder / names["words"]).write_text(json.dumps(rows))


class OutroLineTest(unittest.TestCase):
    def test_one_line_per_platform(self):
        self.assertEqual(outro.line("yt", "your noob friend"), "Like, subscribe, and send this to your noob friend who also plays Minecraft!")
        self.assertEqual(outro.line("ig", "a creeper-scared mate"), "Like, follow, and send this to a creeper-scared mate who also plays Minecraft!")

    def test_the_adjective(self):
        for good in ("your noob friend", "creeper-scared", "AFK farm", "can't-sleep", "a lag-hating mate"):
            self.assertEqual(outro.adjective_issues(good), [], good)
        for bad in ("", "   ", "a very long way too many words", "noob 2", "minecraft",
                    "your subscribe friend", "x" * 40):
            self.assertTrue(outro.adjective_issues(bad), bad)

    def test_the_project_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.assertTrue(outro.folder_issues(folder))                      # no outro.json yet
            (folder / outro.FILE).write_text(json.dumps({"adjective": "minecraft noob"}))
            self.assertTrue(outro.folder_issues(folder))
            (folder / outro.FILE).write_text(json.dumps({"adjective": "your noob friend"}))
            self.assertEqual(outro.folder_issues(folder), [])
            self.assertFalse(outro.voices_current(folder))                    # nothing spoken yet
            say(folder, "yt", 4.5)
            say(folder, "ig", 4.2)
            info = outro.write_info(folder)
            self.assertEqual(info["adjective"], "your noob friend")
            self.assertAlmostEqual(info["yt"]["seconds"], 4.5, delta=0.1)
            self.assertTrue(outro.voices_current(folder))
            (folder / outro.FILE).write_text(json.dumps({"adjective": "lag-hating"}))   # a new adjective: voices are stale
            self.assertFalse(outro.voices_current(folder))

    def test_old_scripts_lose_the_one_line_outro(self):
        script = "One line.\nTwo lines."
        old = script + "\n\n" + outro.LEGACY_LINE + "\n"
        self.assertTrue(outro.has(old))
        self.assertEqual(outro.strip(old).strip(), script)
        self.assertEqual(outro.strip(script), script)
        self.assertEqual(outro.strip("Done now. " + outro.LEGACY_LINE).strip(), "Done now.")

    def test_writing_rules_ignore_an_old_outro(self):
        script = example("exploit_compact")
        plain = retention.lint_script(script, "exploit_compact")
        result = retention.lint_script(script + "\n" + outro.LEGACY_LINE + "\n", "exploit_compact")
        self.assertEqual(result["issues"], plain["issues"])
        self.assertFalse(outro.has(result["revised"]))


class TimelineTest(unittest.TestCase):
    def test_the_fade_starts_before_the_last_word_and_ends_just_after_it(self):
        clock = outro.timeline(50.0, {"yt": 4.8, "ig": 4.4})
        self.assertAlmostEqual(clock["at"], 50.0 + outro.GAP)
        self.assertAlmostEqual(clock["end"]["yt"], clock["at"] + 4.8)
        # the last 0.3 s of the words, then 0.5 s of fade: the video ends 0.2 s after the last word
        self.assertAlmostEqual(clock["length"]["yt"] - clock["end"]["yt"], 0.2)
        self.assertAlmostEqual(outro.FADE_LEAD, 0.3)
        self.assertAlmostEqual(outro.FADE, 0.5)
        self.assertLess(clock["length"]["ig"], clock["length"]["yt"])
        self.assertEqual(clock["total"], clock["length"]["yt"])               # the master covers the longer one

    def test_footage_covers_the_longest_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / outro.FILE).write_text(json.dumps({"adjective": "your noob friend"}))
            say(folder, "yt", 5.0)
            say(folder, "ig", 4.0)
            ticks = outro.footage_ticks(folder)
            self.assertGreaterEqual(ticks, int((5.0 * 0.9 + outro.END_PAD) * 20))
            data = outro.plan("x-outro", "short", 1080, 1920, ticks)
            self.assertEqual(outro.plan_issues([("outro", data)], ticks), [])
            data["length"] = 60
            self.assertTrue(outro.plan_issues([("outro", data)], ticks))


class StoryboardTest(unittest.TestCase):
    def board(self):
        return storyboard.generate(example("exploit_compact"), "exploit_compact", outro_spoken={"yt": 4.8, "ig": 4.4})

    def test_ends_on_one_outro_shot_after_the_voice(self):
        board = self.board()
        last = board["shots"][-1]
        self.assertEqual([s["src"] for s in board["shots"]].count("outro/outro"), 1)
        self.assertEqual(last["beat"], "outro")
        self.assertEqual(board["beats"][-2]["name"], "closer")
        self.assertGreater(last["t0"], board["beats"][-2]["t1"])              # after the last word, not inside the script
        self.assertAlmostEqual(last["t1"] - last["t0"], 4.8 + outro.END_PAD, places=1)
        self.assertEqual([i for i in storyboard.validate(board) if i["level"] == "FAIL"], [])

    def test_the_outro_is_never_split_or_capped(self):
        cfg = storyboard.compile_edit(self.board())
        self.assertTrue(cfg["outro"])
        self.assertTrue(cfg["shots"][-1]["outro"])
        shots = [{"t": 0.0, "camera": "moving"}, {"t": 10.0, "camera": "moving", "outro": True}]
        out, notes = storyboard.enforce_pacing(shots, [{"w": "a", "t0": 12.0, "t1": 12.5}], 20.0)
        self.assertEqual(sum(1 for s in out if s.get("outro")), 1)
        self.assertEqual(out[-1]["t"], 10.0)

    def test_a_script_without_outro_voices_has_no_outro_shot(self):
        board = storyboard.generate(example("exploit_compact"), "exploit_compact")
        self.assertNotIn("outro/outro", [s["src"] for s in board["shots"]])

    def test_publish_pack_ignores_the_old_line(self):
        script = example("exploit_compact")
        self.assertEqual(publish.spoiler_terms(script + "\n" + outro.LEGACY_LINE), publish.spoiler_terms(script))

    def test_plan_keeps_the_jumping_and_punching(self):
        data = outro.plan("x-outro", "short", 1080, 1920)
        self.assertEqual(outro.plan_issues([("outro", data)]), [])
        self.assertTrue(outro.plan_issues([("hook", data)]))
        data["actions"] = []
        self.assertTrue(outro.plan_issues([("outro", data)]))


def ff(*args):
    return subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True, capture_output=True)


def level(video, t0, t1):
    """Mean volume (dB) of an audio slice."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-ss", f"{t0}", "-t", f"{t1 - t0}", "-i", str(video), "-vn", "-af",
                        "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
    for line in r.stderr.splitlines():
        if "mean_volume" in line:
            return float(line.split("mean_volume:")[1].split("dB")[0])
    return -91.0


def brightness(video, t):
    """Mean luma 0-255 of the frame at t."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t}", "-i", str(video), "-frames:v", "1", "-vf",
                        "scale=16:16,format=gray", "-f", "rawvideo", "-"], capture_output=True)
    return sum(r.stdout) / max(1, len(r.stdout))


@unittest.skipUnless(Image is not None and shutil.which("ffmpeg"), "needs Pillow and ffmpeg")
class EndingTest(unittest.TestCase):
    """The platform versions of one master: their own words, the handle, and the fade to black."""

    def setUp(self):
        import ending
        self.ending = ending
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        f = self.folder
        tone_wav(f / "voice.wav", [(0.2, 5.0)], 5.2)
        (f / "words.json").write_text(json.dumps([{"w": "word", "t0": 0.2, "t1": 5.0}]))
        (f / outro.FILE).write_text(json.dumps({"adjective": "your noob friend"}))
        say(f, "yt", 4.6)
        say(f, "ig", 4.0)
        outro.write_info(f)
        self.cfg = {"format": "short", "voice": "voice.wav", "out": "short.mp4", "outro": True,
                    "captions": {"style": "plain"}}
        (f / "edit.json").write_text(json.dumps(self.cfg))
        self.clock = outro.folder_timeline(f, 5.2, estimate=False)
        ff("-f", "lavfi", "-i", f"color=0x30a050:s=1080x1920:r=30:d={self.clock['total']:.2f}", "-f", "lavfi", "-i",
           f"sine=f=330:r=48000:d={self.clock['total']:.2f}", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-c:a", "aac", str(self.ending.master_path(f / "short.mp4")))

    def tearDown(self):
        self.tmp.cleanup()

    def test_each_platform_gets_its_own_length_and_fades_to_black(self):
        for variant in outro.VARIANTS:
            dst = self.ending.variant_path(self.folder / "short.mp4", variant)
            self.ending.render_variant(self.folder, self.cfg, variant, dst, timeline=self.clock)
            length, end = self.clock["length"][variant], self.clock["end"][variant]
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(dst)],
                               capture_output=True, text=True)
            self.assertAlmostEqual(float(r.stdout), length, delta=0.1)
            self.assertGreater(brightness(dst, end - outro.FADE_LEAD - 0.2), 40)    # full picture before the fade
            self.assertLess(brightness(dst, length - 0.05), 8)                     # black at the very end
            mid = brightness(dst, end - outro.FADE_LEAD + 0.25)
            self.assertTrue(8 < mid < brightness(dst, end - outro.FADE_LEAD - 0.2), mid)   # part way down in between
            self.assertLess(level(dst, length - 0.06, length - 0.01), -45)         # sound is gone too
            self.assertGreater(level(dst, self.clock["at"] + 0.2, end - outro.FADE_LEAD - 0.05), -40)

    def test_the_platforms_differ_only_in_their_words(self):
        yt = self.ending.variant_path(self.folder / "short.mp4", "yt")
        ig = self.ending.variant_path(self.folder / "short.mp4", "ig")
        self.assertEqual(yt.name, "short.mp4")
        self.assertEqual(ig.name, "short.ig.mp4")
        self.assertEqual(self.ending.master_path(yt).name, "short.master.mp4")
        for variant, dst in (("yt", yt), ("ig", ig)):
            self.ending.render_variant(self.folder, self.cfg, variant, dst, timeline=self.clock)
        a = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(yt)],
                           capture_output=True, text=True).stdout
        b = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(ig)],
                           capture_output=True, text=True).stdout
        self.assertGreater(float(a), float(b))                                      # the YouTube line is the longer one
        # the picture before the outro is the master's, in both
        self.assertAlmostEqual(brightness(yt, 2.0), brightness(ig, 2.0), delta=3)

    def test_an_overlay_is_burned_in_and_fades_with_the_video(self):
        png = self.folder / "handle.png"
        Image.new("RGBA", (400, 80), (255, 0, 0, 255)).save(png)
        dst = self.folder / "short.handle.mp4"
        self.ending.render_variant(self.folder, self.cfg, "yt", dst, timeline=self.clock, overlay=(png, 340, 100))
        shot = self.folder / "f.png"
        ff("-ss", "2", "-i", str(dst), "-frames:v", "1", str(shot))
        px = Image.open(shot).convert("RGB").getpixel((500, 140))
        self.assertGreater(px[0], 200)
        self.assertLess(px[1], 60)                                                  # the red box is on the picture
        self.assertLess(brightness(dst, self.clock["length"]["yt"] - 0.05), 8)      # and gone with the fade


if __name__ == "__main__":
    unittest.main()
