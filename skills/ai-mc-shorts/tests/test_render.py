"""Overlay composition, captions, the QA audit, and one full render of a retention Short from synthetic footage."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import SKILL, TOOLS, example, fake_project

import captions
import overlays
import qa_audit
import storyboard

try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = None

READY = Image is not None and shutil.which("ffmpeg")


def fake_text(string, color, scale):
    img = Image.new("RGBA", (max(1, len(string) * 6 * scale), 8 * scale))
    ImageDraw.Draw(img).rectangle((0, 0, img.width - 1, img.height - 1), fill=(*overlays.COLORS[color], 255))
    return img


def fake_sheet():
    sheet = Image.new("RGBA", (128, 128))
    draw = ImageDraw.Draw(sheet)
    for code in range(33, 127):
        x, y = (code % 16) * 8, (code // 16) * 8
        draw.rectangle((x, y, x + 4, y + 6), fill=(255, 255, 255, 255))
    return sheet


SPECS = [
    {"kind": "hud_flash", "text": "+64"},
    {"kind": "prohibited_badge", "label": "NO"},
    {"kind": "graphic_diagram", "items": [{"label": "COAL", "value": 8}, {"label": "LAVA", "value": 100}]},
    {"kind": "graphic_diagram", "style": "flow", "items": [{"label": "HOPPER"}, {"label": "CHEST"}]},
    {"kind": "cutaway_timelapse", "src": "proof/wide", "factor": 8},
    {"kind": "day_night_timelapse", "days": 3},
]


@unittest.skipUnless(Image, "needs Pillow")
class OverlayTest(unittest.TestCase):
    def test_every_primitive_draws(self):
        for spec in SPECS:
            with self.subTest(spec["kind"]):
                self.assertEqual(overlays.validate(spec), [])
                frame = overlays.draw(spec, 0.3, 1.5, (1080, 1920), fake_text)
                self.assertEqual(frame.size, (1080, 1920))
                self.assertIsNotNone(frame.getchannel("A").getbbox())

    def test_they_compose(self):
        stack = Image.new("RGBA", (1080, 1920))
        for spec in SPECS:
            stack.alpha_composite(overlays.draw(spec, 0.6, 1.5, (1080, 1920), fake_text))
        self.assertIsNotNone(stack.getbbox())

    def test_validation(self):
        self.assertTrue(overlays.validate({"kind": "hud_flash"}))
        self.assertTrue(overlays.validate({"kind": "graphic_diagram", "items": [{"label": "a"}]}))
        self.assertTrue(overlays.validate({"kind": "cutaway_timelapse", "src": "x"}))


@unittest.skipUnless(Image, "needs Pillow")
class CaptionTest(unittest.TestCase):
    def test_one_or_two_words_with_one_accent(self):
        words = storyboard.estimate_words(example())
        caps = captions.timed(words, words[-1]["t1"])
        self.assertLessEqual(max(len(c["words"]) for c in caps), 2)
        self.assertTrue(all(sum(c != "w" for _, c in cap["words"]) <= 1 for cap in caps))
        self.assertIn(("TWELVE", "y"), [w for c in caps for w in c["words"]])

    def test_track_sits_at_63_percent_inside_the_safe_zone(self):
        with tempfile.TemporaryDirectory() as tmp:
            caps = [{"t0": 0.0, "t1": 0.5, "words": [("LAVA", "w")]}]
            listing, top, manifest = captions.build_track(
                caps, 1.0, (1080, 1920), Path(tmp), lambda w, s: captions.blocky(fake_sheet(), w, s), "@me")
            x, y, w, h = manifest[0]["box"]
            self.assertAlmostEqual((y + h / 2) / 1920, 0.63, delta=0.01)
            self.assertLess((y + h) / 1920, qa_audit.SAFE[3])
            self.assertIn("duration", listing.read_text())
            strip = Image.open(Path(tmp) / "blank.png")
            self.assertGreater(strip.getbbox()[1], h)   # the watermark alone, below the caption


class AuditLogicTest(unittest.TestCase):
    def test_find_cuts(self):
        changes = [1.0] * 90
        changes[30], changes[60] = 40.0, 4.0
        self.assertEqual(qa_audit.find_cuts(changes), [1.0])
        self.assertEqual(qa_audit.find_cuts(changes, [2.0]), [1.0, 2.0])
        self.assertEqual(qa_audit.find_cuts([0.0] * 90, [2.0]), [])   # a planned cut the picture doesn't show

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_bad_video_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "bad.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=gray:s=270x480:r=30:d=10",
                            "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest", str(video)], check=True)
            report = qa_audit.audit(video)
            found = {i["code"] for i in report["issues"] if i["level"] == "FAIL"}
            self.assertFalse(report["ok"])
            self.assertTrue({"duration", "dead_zone", "loudness", "silence", "captions"} <= found, found)


@unittest.skipUnless(READY, "needs Pillow and ffmpeg")
class RenderTest(unittest.TestCase):
    """The real editor and audit, end to end. Takes a few minutes."""

    def test_full_render_passes_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            script = example()
            board = storyboard.generate(script, "exploit_compact")
            for n, spec in zip((3, 7, 11, 15, 19, 23), SPECS):
                board["shots"][n]["overlays"] = [dict(spec)]
            fake_project(folder, script, board)
            cfg = storyboard.compile_edit(board)
            cfg["handle"] = "@testhandle"
            (folder / "edit.json").write_text(json.dumps(cfg))
            r = subprocess.run([sys.executable, str(TOOLS / "edit.py"), str(folder / "edit.json")],
                               capture_output=True, text=True, cwd=str(SKILL))
            self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])
            report = json.loads((folder / "short_audit.json").read_text())
            self.assertTrue(report["ok"], report["issues"])
            self.assertTrue((folder / "short_safezone.png").exists())
            legacy = json.loads((folder / "short_qa.json").read_text())
            self.assertEqual([i for i in legacy["issues"] if i["level"] == "FAIL"], [])
            keep = __import__("os").environ.get("KEEP_RENDER")
            if keep:
                Path(keep).mkdir(parents=True, exist_ok=True)
                for name in ("short.mp4", "short_safezone.png", "short_cuts.png", "short_audit.json"):
                    shutil.copy(folder / name, Path(keep) / name)
                Path(keep, "log.txt").write_text(r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
