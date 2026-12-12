"""The music bed and loudness helpers for the retention format. Standard library and ffmpeg only."""
from __future__ import annotations

import array
import math
import os
import random
import re
import subprocess
import wave
from pathlib import Path
from typing import Optional


def write_wav(path: Path, data: "array.array", rate: int, channels: int = 1) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())


def lufs(path: Path, ffmpeg: str = "ffmpeg") -> Optional[float]:
    r = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", "ebur128", "-f", "null",
                        "-"], capture_output=True, text=True)
    found = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return float(found[-1]) if found else None


def generate_bgm(path: Path, bpm: int = 92, bars: int = 8) -> Path:
    """An original upbeat lo-fi loop synthesised here, so there is nothing to license or download."""
    rate = 32000
    beat = 60.0 / bpm
    n = int(rate * beat * 4 * bars)
    mix = [0.0] * n
    rnd = random.Random(7)

    def add(start: float, length: float, fn) -> None:
        i0 = int(start * rate)
        for i in range(int(length * rate)):
            if i0 + i >= n:
                break
            mix[i0 + i] += fn(i / rate)

    def tone(freq: float, amp: float, decay: float):
        return lambda t: amp * math.exp(-t * decay) * min(1.0, t / 0.01) * (
            math.sin(2 * math.pi * freq * t) + 0.3 * math.sin(4 * math.pi * freq * t))

    chords = [(57, 60, 64, 67), (53, 57, 60, 64), (48, 52, 55, 59), (55, 59, 62, 65)]   # Am7 Fmaj7 Cmaj7 G7
    hz = lambda midi: 440.0 * 2 ** ((midi - 69) / 12)  # noqa: E731
    for bar in range(bars):
        notes = chords[bar % 4]
        t0 = bar * 4 * beat
        for off in (0, 1.5, 3):
            for m in notes:
                add(t0 + off * beat, beat * 1.4, tone(hz(m), 0.055, 2.4))
        for off in (0, 2, 2.75):
            add(t0 + off * beat, beat * 0.8, tone(hz(notes[0] - 24), 0.22, 4.0))
        for i, m in enumerate((2, 3, 1, 3, 2, 0, 3, 1)):
            add(t0 + i * beat / 2, beat / 2, tone(hz(notes[m] + 12), 0.035, 7.0))
        for off in (0, 2):
            add(t0 + off * beat, 0.16, lambda t: 0.45 * math.exp(-t * 22) * math.sin(2 * math.pi * (48 + 70 * math.exp(-t * 30)) * t))
        for off in (1, 3):
            add(t0 + off * beat, 0.14, lambda t: 0.16 * math.exp(-t * 30) * (rnd.random() * 2 - 1))
        for i in range(8):
            add(t0 + i * beat / 2 + (0.03 if i % 2 else 0), 0.04, lambda t: 0.06 * math.exp(-t * 90) * (rnd.random() * 2 - 1))
    peak = max(abs(v) for v in mix) or 1.0
    data = array.array("h", (int(v / peak * 22000) for v in mix))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.wav")
    write_wav(tmp, data, rate, 1)
    os.replace(tmp, path)
    return path
