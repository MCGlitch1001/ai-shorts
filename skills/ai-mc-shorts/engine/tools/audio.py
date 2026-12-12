"""Voice tightening and pacing, the reusable music bed, and loudness helpers. Standard library + ffmpeg."""
from __future__ import annotations

import array
import difflib
import math
import os
import random
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Optional

GAP_MAX = 0.18            # silence allowed inside a sentence
SENTENCE_GAP_MAX = 0.30   # silence allowed after . ! ?
SILENCE_DB = -40.0
FRAME_S = 0.01
TEMPO_RANGE = (0.85, 1.2)
VOICE_LUFS = -14.0
BGM_LUFS = -22.0


def read_wav(path: Path) -> tuple[array.array, int, int]:
    """(interleaved 16-bit samples, rate, channels)."""
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError(f"{path}: expected 16-bit PCM")
        data = array.array("h", w.readframes(w.getnframes()))
        rate, ch = w.getframerate(), w.getnchannels()
    if sys.byteorder == "big":
        data.byteswap()
    return data, rate, ch


def write_wav(path: Path, data: array.array, rate: int, ch: int) -> None:
    out = array.array("h", data)
    if sys.byteorder == "big":
        out.byteswap()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(out.tobytes())


def silences(data: array.array, rate: int, ch: int, db: float = SILENCE_DB) -> list[tuple[float, float]]:
    """Stretches quieter than *db* dBFS (peak per 10 ms)."""
    step = int(rate * FRAME_S) * ch
    floor = 32768 * 10 ** (db / 20)
    out: list[tuple[float, float]] = []
    start = None
    n = len(data) // step
    for i in range(n + 1):
        block = data[i * step:(i + 1) * step]
        quiet = i < n and max(abs(max(block)), abs(min(block))) < floor
        if quiet and start is None:
            start = i
        elif not quiet and start is not None:
            out.append((start * FRAME_S, i * FRAME_S))
            start = None
    return out


def sentence_ends(words: list[dict], script: str) -> set[int]:
    """Indexes of timed words that end a sentence of the script (timed words may carry no punctuation)."""
    norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())  # noqa: E731
    toks = script.split()
    a, b = [norm(str(w["w"])) for w in words], [norm(t) for t in toks]
    ends = {i for i, w in enumerate(words) if str(w["w"])[-1:] in ".!?"}
    for i, j, n in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_matching_blocks():
        ends |= {i + k for k in range(n) if toks[j + k][-1:] in ".!?"}
    return ends


def plan_cuts(quiet: list[tuple[float, float]], words: list[dict], ends: set[int], total: float) -> list[tuple[float, float]]:
    """The slices of silence to remove so no gap is longer than its limit."""
    cuts = []
    for a, b in quiet:
        if a <= FRAME_S or b >= total - FRAME_S:
            keep = 0.1
        else:
            mid = (a + b) / 2
            prev = max((i for i, w in enumerate(words) if (w["t0"] + w["t1"]) / 2 < mid), default=None)
            keep = SENTENCE_GAP_MAX if prev is not None and prev in ends else GAP_MAX
        if b - a > keep + 0.015:
            cuts.append((a + keep / 2, b - keep / 2))
    return cuts


def remap(t: float, cuts: list[tuple[float, float]]) -> float:
    removed = 0.0
    for a, b in cuts:
        if t <= a:
            break
        removed += min(t, b) - a
    return max(0.0, t - removed)


def remove_cuts(data: array.array, rate: int, ch: int, cuts: list[tuple[float, float]]) -> array.array:
    out = array.array("h")
    pos = 0
    for a, b in cuts:
        i, j = int(a * rate) * ch, int(b * rate) * ch
        out += data[pos:i]
        pos = j
    out += data[pos:]
    return out


def tighten(wav: Path, words: list[dict], script: str) -> tuple[list[dict], float]:
    """Shorten long silences in place and move the word timings with them. Returns (words, seconds removed)."""
    data, rate, ch = read_wav(wav)
    total = len(data) / ch / rate
    cuts = plan_cuts(silences(data, rate, ch), words, sentence_ends(words, script), total)
    if not cuts:
        return words, 0.0
    write_wav(wav, remove_cuts(data, rate, ch, cuts), rate, ch)
    moved = [{**w, "t0": round(remap(w["t0"], cuts), 4), "t1": round(remap(w["t1"], cuts), 4)} for w in words]
    return moved, sum(b - a for a, b in cuts)


def retime(wav: Path, words: list[dict], factor: float, ffmpeg: str = "ffmpeg") -> list[dict]:
    """Play *wav* *factor* times faster (same pitch), in place."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "t.wav"
        subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(wav), "-af", f"atempo={factor:.4f}", "-ar", "48000",
                        "-c:a", "pcm_s16le", str(out)], check=True)
        wav.write_bytes(out.read_bytes())
    return [{**w, "t0": round(w["t0"] / factor, 4), "t1": round(w["t1"] / factor, 4)} for w in words]


def pace_voice(wav: Path, words: list[dict], script: str, wpm: float) -> tuple[list[dict], dict]:
    """Tighten silences, bring the read to about *wpm*, tighten again."""
    words, removed = tighten(wav, words, script)
    dur = lambda: len(read_wav(wav)[0]) / read_wav(wav)[2] / read_wav(wav)[1]  # noqa: E731
    count = len(script.split())
    factor = 1.0
    if count >= 20 and wpm > 0:
        factor = min(TEMPO_RANGE[1], max(TEMPO_RANGE[0], wpm / (count / dur() * 60)))
        if abs(factor - 1) > 0.03:
            words = retime(wav, words, factor)
            words, more = tighten(wav, words, script)
            removed += more
        else:
            factor = 1.0
    seconds = dur()
    return words, {"removed_s": removed, "tempo": factor, "seconds": seconds, "wpm": count / seconds * 60}


# ------------------------------------------------------------------ loudness and music
def lufs(path: Path) -> Optional[float]:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", "ebur128", "-f", "null",
                        "-"], capture_output=True, text=True)
    found = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return float(found[-1]) if found else None


def at_loudness(src: Path, dst: Path, target: float, seconds: Optional[float] = None) -> Path:
    """A flat gain to *target* LUFS (so a music bed keeps its dynamics), looped or cut to *seconds*."""
    have = lufs(src)
    gain = 0.0 if have is None or have < -70 else target - have
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if seconds:
        cmd += ["-stream_loop", "-1"]
    cmd += ["-i", str(src), "-af", f"volume={gain:.2f}dB,alimiter=limit=0.9:level=disabled", "-ac", "2", "-ar", "48000"]
    if seconds:
        cmd += ["-t", f"{seconds:.3f}"]
    subprocess.run(cmd + [str(dst)], check=True)
    return dst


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


def bgm_source(choice: str, here: Path, cache: Path) -> Optional[Path]:
    """"auto" = the generated loop (made once, reused), "none", or the user's own file."""
    if not choice or choice == "none":
        return None
    if choice == "auto":
        loop = cache / "bgm_lofi.wav"
        return loop if loop.exists() else generate_bgm(loop)
    path = Path(choice).expanduser()
    path = path if path.is_absolute() else here / path
    if not path.exists():
        raise SystemExit(f"bgm file not found: {path}")
    return path
