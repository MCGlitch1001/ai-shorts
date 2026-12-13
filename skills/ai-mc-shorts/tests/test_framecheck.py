"""Text and graphics that hang off the frame are reported (tools/framecheck.py, used by edit.py and qa.py)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "engine" / "tools"
sys.path.insert(0, str(TOOLS))

import framecheck  # noqa: E402
import qa  # noqa: E402

try:
    from PIL import Image
    import overlays
except ImportError:
    Image = None


@unittest.skipUnless(Image, "needs Pillow")
class FrameCheck(unittest.TestCase):
    def setUp(self):
        framecheck.reset()

    def test_inside_and_outside(self):
        frame = Image.new("RGBA", (100, 100))
        solid = Image.new("RGBA", (40, 10), (255, 255, 255, 255))
        framecheck.place(frame, solid, 60, 0)
        self.assertEqual(framecheck.found(), [])
        framecheck.begin("label", 1.5)
        framecheck.place(frame, solid, 70, 0)
        self.assertEqual(framecheck.found(), [{"what": "label", "t0": 1.5, "t1": 1.5, "sides": {"right": 10}}])

    def test_soft_halo_may_leave_the_frame(self):
        halo = Image.new("RGBA", (40, 10), (0, 0, 0, 180))
        framecheck.check(halo, -5, 0, (100, 100))
        self.assertEqual(framecheck.found(), [])

    def test_overlay_too_wide(self):
        wide = lambda s, c, scale: Image.new("RGBA", (len(s) * 8 * scale, 9 * scale), (255, 255, 255, 255))
        overlays.draw({"kind": "hud_flash", "text": "+64"}, 0.5, 1.0, (1080, 1920), wide)
        self.assertEqual(framecheck.found(), [])
        overlays.draw({"kind": "hud_flash", "text": "FAR TOO LONG TO FIT"}, 0.5, 1.0, (1080, 1920), wide)
        self.assertIn("right", framecheck.found()[0]["sides"])

    def test_qa_reports_it(self):
        with tempfile.TemporaryDirectory() as d:
            video = Path(d) / "short.mp4"
            self.assertEqual(qa._cut_off_issues(video), [])
            (Path(d) / "short_frame.json").write_text(json.dumps(
                [{"what": "graphic 1 (text)", "t0": 2.0, "t1": 3.0, "sides": {"left": 12}}]))
            [issue] = qa._cut_off_issues(video)
            self.assertEqual((issue["level"], issue["kind"]), ("FAIL", "cut_off"))


if __name__ == "__main__":
    unittest.main()
