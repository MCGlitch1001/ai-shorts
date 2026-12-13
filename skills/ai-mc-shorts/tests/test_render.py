"""Overlay composition, the original captions, the QA audit, and one full render of a retention Short from synthetic footage."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import SKILL, TOOLS, example, fake_project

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


class CaptionTest(unittest.TestCase):
    def test_retention_shorts_use_the_original_captions(self):
        cfg = storyboard.compile_edit(storyboard.generate(example(), "exploit_compact"))
        self.assertEqual(cfg["captions"], {"style": "minecraft", "keywords": {}})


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
            self.assertTrue({"duration", "dead_zone", "loudness", "silence"} <= found, found)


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
            cfg["captions"]["keywords"] = {"twelve": "y"}
            (folder / "edit.json").write_text(json.dumps(cfg))
            r = subprocess.run([sys.executable, str(TOOLS / "edit.py"), str(folder / "edit.json")],
                               capture_output=True, text=True, cwd=str(SKILL))
            self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])
            self.assertNotIn("no key words are coloured", r.stdout)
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
