"""Shared paths and fakes for the tests: a synthetic voice and synthetic camera footage, so no game is needed."""
import array
import json
import math
import random
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
TOOLS = SKILL / "engine" / "tools"
EXAMPLES = SKILL / "references" / "examples"
for p in (str(TOOLS), str(SKILL), str(SKILL / "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

import audio  # noqa: E402
import retention  # noqa: E402


def example(name="exploit_compact"):
    return (EXAMPLES / f"{name}.txt").read_text(encoding="utf-8")


def tone_wav(path, spans, total, rate=48000):
    """A tone during each (t0, t1), silence elsewhere."""
    data = array.array("h", [0]) * int(total * rate)
    for t0, t1 in spans:
        for i in range(int(t0 * rate), min(len(data), int(t1 * rate))):
            data[i] = int(9000 * math.sin(2 * math.pi * 220 * i / rate))
    audio.write_wav(path, data, rate, 1)


def texture(path, color, seed, size=(2580, 960), block=60):
    """A still of random blocks around *color*, wide enough for a 34 s pan across a 540 px frame."""
    from PIL import Image, ImageDraw
    rnd = random.Random(seed)
    img = Image.new("RGB", size)
    draw = ImageDraw.Draw(img)
    base = [int(color[i:i + 2], 16) for i in (2, 4, 6)]
    for x in range(0, size[0], block):
        for y in range(0, size[1], block):
            k = rnd.uniform(0.55, 1.45)
            draw.rectangle([x, y, x + block - 1, y + block - 1], fill=tuple(min(255, int(c * k)) for c in base))
    img.save(path)


def fake_project(folder, script, board):
    """voice.wav, words.json and one recorded scene per beat, matching *board*."""
    folder = Path(folder)
    step = 60.0 / retention.WPM
    words = [{"w": w, "t0": round(i * step, 3), "t1": round(i * step + step - 0.06, 3)}
             for i, w in enumerate(script.split())]
    tone_wav(folder / "voice.wav", [(w["t0"], w["t1"]) for w in words], words[-1]["t1"] + 0.05)
    (folder / "words.json").write_text(json.dumps(words))
    (folder / "script.txt").write_text(script)
    cameras = ["hook", "aerial", "wide", "close", "hud"]
    colors = {"hook": "0x3060a0", "aerial": "0x50a040", "wide": "0xb08030", "close": "0x904090", "hud": "0x208080"}
    masters = {}
    for n, cam in enumerate(cameras):
        out = folder / f"master_{cam}.mp4"
        still = folder / f"texture_{cam}.png"
        texture(still, colors[cam], seed=n)
        # an even 2 px/frame pan: footage the legacy smoothness check accepts, as real footage must
        grow = ",scale=1620:2880:flags=neighbor" if cam == "hud" else ""
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-i", str(still), "-f", "lavfi", "-i",
                        "anullsrc=r=48000:cl=stereo", "-vf", f"crop=540:960:x='2*n':y=0{grow}", "-t", "34",
                        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(out)], check=True)
        masters[cam] = out
    rows = [[t, t + 20, 0, 0, 0] for t in range(800)]
    for beat in retention.BEATS:
        scene = folder / "scenes" / beat
        scene.mkdir(parents=True, exist_ok=True)
        cams = [{"name": c, "from": 0, **({"pov": True, "width": 1620, "height": 2880} if c == "hud" else {})}
                for c in cameras]
        (scene / "log.json").write_text(json.dumps({"lead": 20, "events": [], "player": {
            "columns": ["t", "rec", "x", "y", "z"], "rows": rows}}))
        (scene / "plan.json").write_text(json.dumps({"cameras": cams}))
        (scene / "cameras_used.json").write_text(json.dumps(cams))
        for c in cameras:
            (scene / f"{c}.mp4").write_bytes(masters[c].read_bytes())
    return words
