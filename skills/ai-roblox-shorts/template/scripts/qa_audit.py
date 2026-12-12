#!/usr/bin/env python3
"""Post-render viral QA audit of a finished Short, measured with ffmpeg/ffprobe. Standard library only.

  python scripts/qa_audit.py out/<name>.mp4 --final projects/<name>/final.json [--voice <wav>] [--strict]

Checks: duration 48-65 s (target 55-62), average shot <= 2.4 s with no stretch over 4.0 s without a cut, loudness
about -14 LUFS with no silence over 0.5 s, and captions inside the safe zone (frames saved to <out>_safezone.png).
Writes <out>_audit.json. --final gives the planned cuts and the caption times and boxes (<out>_fx.json and
<out>_captions.json are written from it).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

DURATION_HARD = (48.0, 65.0)
DURATION_TARGET = (55.0, 62.0)
AVG_SHOT_MAX = 2.4
DEAD_ZONE_MAX = 4.0
SILENCE_MAX = 0.5
LUFS = (-14.0, 1.5)
# fractions of the frame that Reels/Shorts UI leaves clear: left, top, right, bottom
SAFE = (0.05, 0.12, 0.95, 0.74)
SCENE_THRESHOLD = 9.0
PLANNED_FLOOR = 2.0            # a planned cut counts if the picture really changes at least this much there
W, H = 90, 100                 # analysis size


def _run(cmd: list) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True)


def duration(path: Path) -> float:
    r = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)])
    return float(r.stdout.decode().strip())


def frame_changes(path: Path) -> list[float]:
    """Mean grey difference between consecutive frames at 30 fps, above the caption area only."""
    r = _run(["ffmpeg", "-v", "error", "-i", str(path), "-vf",
              f"fps=30,crop=iw:trunc(ih*0.56/2)*2:0:0,scale={W}:{H},format=gray", "-f", "rawvideo", "-"])
    raw, n = r.stdout, len(r.stdout) // (W * H)
    out = []
    prev = None
    for i in range(n):
        cur = raw[i * W * H:(i + 1) * W * H]
        out.append(0.0 if prev is None else sum(abs(a - b) for a, b in zip(cur, prev)) / (W * H))
        prev = cur
    return out


def find_cuts(changes: list[float], planned: Optional[list[float]] = None) -> list[float]:
    """Cut times: sharp jumps in the picture, plus planned cuts that the picture confirms."""
    cuts = []
    for i, d in enumerate(changes):
        near = sorted(changes[max(0, i - 6):i] + changes[i + 1:i + 7])
        typical = near[len(near) // 2] if near else 0.0
        if d >= SCENE_THRESHOLD and d > 3 * typical + 2:
            cuts.append(i / 30.0)
    for t in planned or []:
        i = round(t * 30)
        window = changes[max(0, i - 2):i + 3]
        if window and max(window) >= PLANNED_FLOOR:
            cuts.append(t)
    merged: list[float] = []
    for t in sorted(cuts):
        if not merged or t - merged[-1] > 0.25:
            merged.append(t)
    return merged


def silences(path: Path) -> list[float]:
    r = _run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af",
              f"silencedetect=noise=-38dB:d={SILENCE_MAX}", "-f", "null", "-"])
    return [float(x) for x in re.findall(r"silence_duration:\s*([\d.]+)", r.stderr.decode("utf-8", "replace"))]


def loudness(path: Path) -> Optional[float]:
    r = _run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", "ebur128", "-f", "null", "-"])
    found = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr.decode("utf-8", "replace"))
    return float(found[-1]) if found else None


def _sidecar(video: Path, suffix: str) -> Any:
    try:
        return json.loads(video.with_name(video.stem + suffix).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def safe_zone_sheet(video: Path, times: list[float], out: Path, size: tuple) -> bool:
    """Frames at caption times with the safe zone drawn on them, side by side."""
    vw, vh = size
    x, y = int(vw * SAFE[0]), int(vh * SAFE[1])
    box = f"drawbox=x={x}:y={y}:w={int(vw * SAFE[2]) - x}:h={int(vh * SAFE[3]) - y}:color=lime@0.9:t=5,scale=270:-2"
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for t in times:
        cmd += ["-ss", f"{t:.3f}", "-i", str(video)]
    parts = [f"[{i}:v]trim=end_frame=1,{box}[f{i}]" for i in range(len(times))]
    joined = "".join(f"[f{i}]" for i in range(len(times)))
    tail = f"{joined}hstack={len(times)}[o]" if len(times) > 1 else "[f0]null[o]"
    r = _run(cmd + ["-filter_complex", ";".join(parts + [tail]), "-map", "[o]", "-frames:v", "1", str(out)])
    return r.returncode == 0 and out.exists()


def caption_visible(video: Path, t: float, box: list) -> bool:
    """True if the box holds both near-white letters and near-black outline."""
    x, y, w, h = box
    r = _run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", "-vf",
              f"crop={w}:{h}:{x}:{y},format=gray", "-f", "rawvideo", "-"])
    px = r.stdout
    if not px:
        return False
    return sum(1 for p in px if p > 185) / len(px) > 0.05 and sum(1 for p in px if p < 50) / len(px) > 0.08


def sidecars(video: Path, final: Path) -> None:
    """The planned cuts and caption boxes of a studio render, from final.json."""
    fin = json.loads(final.read_text(encoding="utf-8"))
    shots, fps = fin["shots"], fin["shots"].get("fps", 30)
    vw, vh = shots.get("width", 720), shots.get("height", 960)
    at, skip = 0, []
    for s in shots["shots"][:-1]:
        at += s["frames"]
        skip.append([at / fps - 0.1, at / fps + 0.1, "cut"])
    video.with_name(video.stem + "_fx.json").write_text(json.dumps({"skip": skip}), encoding="utf-8")
    size = 40 / 0.548 * vh / 960                        # the caption's font size (src/headless/retentionText.ts)
    caps = fin.get("captions", [])
    boxes = []
    for n, c in enumerate(caps if fin.get("style") == "retention" else []):
        t1 = caps[n + 1]["f"] / fps if n + 1 < len(caps) else at / fps + shots["shots"][-1]["frames"] / fps
        w = min(vw * 0.86, len(c["w"]) * size * 0.58)
        boxes.append({"t0": c["f"] / fps, "t1": t1, "text": c["w"],
                      "box": [int((vw - w) / 2), int(vh * 0.63 - size * 0.42), int(w), int(size * 0.84)]})
    video.with_name(video.stem + "_captions.json").write_text(
        json.dumps({"size": [vw, vh], "captions": boxes}), encoding="utf-8")


def audit(video: Path, voice: Optional[Path] = None) -> dict[str, Any]:
    video = Path(video)
    issues: list[dict[str, str]] = []
    metrics: dict[str, Any] = {}

    def add(level: str, code: str, msg: str) -> None:
        issues.append({"level": level, "code": code, "msg": msg})

    if not video.exists():
        add("FAIL", "missing", f"no video at {video}")
        return {"video": str(video), "ok": False, "issues": issues, "metrics": metrics}

    seconds = duration(video)
    metrics["duration_s"] = round(seconds, 2)
    if not DURATION_HARD[0] <= seconds <= DURATION_HARD[1]:
        add("FAIL", "duration", f"{seconds:.1f} s is outside {DURATION_HARD[0]:.0f}-{DURATION_HARD[1]:.0f} s")
    elif not DURATION_TARGET[0] <= seconds <= DURATION_TARGET[1]:
        add("WARN", "duration", f"{seconds:.1f} s is off the {DURATION_TARGET[0]:.0f}-{DURATION_TARGET[1]:.0f} s target")

    fx = _sidecar(video, "_fx.json") or {}
    planned = [(w[0] + w[1]) / 2 for w in fx.get("skip", []) if len(w) > 2 and w[2] in ("cut", "whip")]
    cuts = find_cuts(frame_changes(video), planned)
    edges = [0.0] + [c for c in cuts if 0.1 < c < seconds - 0.1] + [seconds]
    shots = [b - a for a, b in zip(edges, edges[1:])]
    average, longest = sum(shots) / len(shots), max(shots)
    metrics.update(cuts=len(shots) - 1, avg_shot_s=round(average, 2), longest_shot_s=round(longest, 2))
    if average > AVG_SHOT_MAX:
        add("FAIL", "pacing", f"average shot is {average:.2f} s (max {AVG_SHOT_MAX} s)")
    for a, b in zip(edges, edges[1:]):
        if b - a > DEAD_ZONE_MAX:
            add("FAIL", "dead_zone", f"no cut from {a:.1f} to {b:.1f} s ({b - a:.1f} s, max {DEAD_ZONE_MAX} s)")

    level = loudness(video)
    metrics["lufs"] = level
    if level is None:
        add("FAIL", "audio", "no measurable audio")
    elif abs(level - LUFS[0]) > LUFS[1]:
        add("FAIL", "loudness", f"{level:.1f} LUFS (target {LUFS[0]:.0f} +- {LUFS[1]})")
    for name, path in (("mix", video), ("voice", voice)):
        if path and Path(path).exists():
            long_ones = silences(Path(path))
            if long_ones:
                add("FAIL", "silence", f"{name}: {len(long_ones)} silence(s) over {SILENCE_MAX} s "
                    f"(longest {max(long_ones):.2f} s)")

    manifest = _sidecar(video, "_captions.json")
    if not manifest or not manifest.get("captions"):
        add("FAIL", "captions", "no caption manifest (<out>_captions.json): pass --final, from a retention project")
    else:
        vw, vh = manifest["size"]
        caps = [c for c in manifest["captions"] if c.get("box")]
        outside = [c for c in caps if c["box"][0] < vw * SAFE[0] or c["box"][1] < vh * SAFE[1]
                   or c["box"][0] + c["box"][2] > vw * SAFE[2] or c["box"][1] + c["box"][3] > vh * SAFE[3]]
        if outside:
            add("FAIL", "safe_zone", f"{len(outside)} captions leave the safe zone, first: \"{outside[0]['text']}\"")
        picks = [caps[int(len(caps) * f)] for f in (0.0, 0.25, 0.5, 0.75, 0.97)] if caps else []
        times = [(c["t0"] + c["t1"]) / 2 for c in picks]
        hidden = [c["text"] for c, t in zip(picks, times) if not caption_visible(video, t, c["box"])]
        if hidden:
            add("FAIL", "caption_missing", f"caption not visible in the render: {', '.join(hidden)}")
        sheet = video.with_name(video.stem + "_safezone.png")
        if times and safe_zone_sheet(video, times, sheet, (vw, vh)):
            metrics["safe_zone_frames"] = str(sheet)
        else:
            add("FAIL", "safe_zone", "couldn't make the verification frames")

    report = {"video": str(video), "ok": not any(i["level"] == "FAIL" for i in issues), "issues": issues,
              "metrics": metrics}
    video.with_name(video.stem + "_audit.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    return report


def print_report(report: dict, say=print) -> None:
    for i in report["issues"]:
        say(f"AUDIT {i['level']} {i['code']}: {i['msg']}")
    m = report["metrics"]
    say(f"AUDIT {'PASS' if report['ok'] else 'FAIL'}: " + ", ".join(f"{k}={v}" for k, v in m.items()))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--voice", help="the voice track, also checked for long silences")
    ap.add_argument("--strict", action="store_true", help="exit 1 on any FAIL")
    ap.add_argument("--final", help="the project's final.json")
    a = ap.parse_args(argv)
    if a.final and Path(a.video).exists():
        sidecars(Path(a.video), Path(a.final))
    report = audit(Path(a.video), Path(a.voice) if a.voice else None)
    print_report(report)
    return 1 if a.strict and not report["ok"] else 0


if __name__ == "__main__":
    sys.exit(main())
