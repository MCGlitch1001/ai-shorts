"""storyboard.json: the shot-by-shot plan of a Short, its schema, generator, pacing rules and edit.json compiler.
Standard library only, Python 3.9+.
"""
from __future__ import annotations

import re
from typing import Any, Optional

import outro
import overlays
import retention

SHOT_TYPES = ["aerial", "wide", "close", "hud"]
CAMERA_MOTION = ["moving", "static"]
HOOK_KINDS = ["motion", "anomaly", "ui_payoff"]
LIGHTING = ["day", "night_vision", "lit"]

AVG_SHOT = (1.6, 2.2)
TARGET_SHOT = 1.9
MAX_POPUPS = 3                    # flat screen graphics are accents; the showing is done in 3D
MAX_STATIC = 3.2
MAX_MOVING = 4.0
TAIL = 0.35
PUNCH_ZOOM = 1.0    # punch-in off: the picture is never cropped (1.18 zooms the second half of a long shot)


def norm(word: str) -> str:
    return re.sub(r"[^a-z0-9]", "", word.lower())


def estimate_words(script: str, wpm: float = retention.WPM) -> list[dict[str, Any]]:
    """Word timings at an even pace, used before the voice exists (dry runs)."""
    step = 60.0 / wpm
    return [{"w": w, "t0": round(i * step, 3), "t1": round((i + 1) * step, 3)} for i, w in enumerate(script.split())]


def phrase_at(seq: list[str], i: int) -> str:
    """The quoted phrase that edit.py resolves back to word *i* ("the fuse starts#2" = its second time)."""
    want = [w for w in seq[i:i + 3] if w]
    n = sum(1 for j in range(i + 1) if seq[j:j + len(want)] == want)
    return " ".join(want) + (f"#{n}" if n > 1 else "")


def beat_spans(script: str, words: list[dict]) -> list[dict[str, Any]]:
    """Each beat's word range and times, by counting the script's words into the timed words."""
    paras = retention.split_beats(outro.strip(script))
    counts = [len([t for t in p.split() if norm(t)]) for p in paras]
    total = sum(counts) or 1
    timed = len(words)
    spans, done = [], 0
    for k, (para, n) in enumerate(zip(paras, counts)):
        i0 = min(timed - 1, round(done * timed / total))
        done += n
        i1 = max(i0 + 1, min(timed, round(done * timed / total)))
        name = retention.BEATS[k] if k < len(retention.BEATS) else f"beat{k + 1}"
        spans.append({"name": name, "i0": i0, "i1": i1, "t0": words[i0]["t0"], "t1": words[i1 - 1]["t1"], "text": para})
    return spans


def _chunk(words: list[dict], i0: int, i1: int, t_end: float) -> list[tuple[int, int]]:
    """Split a beat's words into shots near TARGET_SHOT seconds, preferring to cut after punctuation."""
    out, start = [], i0
    for i in range(i0, i1):
        nxt = words[i + 1]["t0"] if i + 1 < i1 else t_end
        length = nxt - words[start]["t0"]
        after = words[i + 2]["t0"] if i + 2 < i1 else t_end
        punct = str(words[i]["w"])[-1:] in ".,:;?!"
        if i + 1 == i1 or length >= TARGET_SHOT - 0.15 or (punct and length >= AVG_SHOT[0]) \
                or after - words[start]["t0"] > MAX_STATIC - 0.2:
            out.append((start, i + 1))
            start = i + 1
    if len(out) > 1 and t_end - words[out[-1][0]]["t0"] < 0.8 \
            and t_end - words[out[-2][0]]["t0"] <= MAX_STATIC:
        out[-2:] = [(out[-2][0], out[-1][1])]
    return out


def generate(script: str, archetype: str, words: Optional[list[dict]] = None, wpm: float = retention.WPM,
             outro_spoken: Optional[dict[str, float]] = None) -> dict:
    """A valid starting storyboard. The writer then fills in what is on screen and the overlays. *outro_spoken*: how
    long each platform's outro is spoken (outro.VARIANTS); the video then ends on the outro shot, after the voice."""
    if archetype not in retention.ARCHETYPES:
        raise ValueError(f"unknown archetype {archetype!r}")
    estimated = words is None
    words = words or estimate_words(script, wpm)
    if not words:
        raise ValueError("the script has no words")
    spans = beat_spans(script, words)
    seq = [norm(str(w["w"])) for w in words]
    total = words[-1]["t1"] + TAIL
    clock = outro.timeline(words[-1]["t1"], outro_spoken) if outro_spoken else None
    if clock:
        total = clock["total"]
    shots: list[dict[str, Any]] = []
    cycle = ["aerial", "close", "wide", "hud"]
    for k, span in enumerate(spans):
        t_end = spans[k + 1]["t0"] if k + 1 < len(spans) else (clock["at"] if clock else total)
        for i0, i1 in _chunk(words, span["i0"], span["i1"], t_end):
            n = len(shots)
            shot_type = "close" if n == 0 else cycle[(n - 1) % len(cycle)]
            shots.append({
                "id": n + 1, "beat": span["name"], "at": 0 if n == 0 else phrase_at(seq, i0),
                "t0": 0.0 if n == 0 else round(words[i0]["t0"], 3),
                "words": " ".join(str(w["w"]) for w in words[i0:i1]),
                "shot_type": shot_type, "camera": "static" if shot_type == "hud" else "moving",
                "src": f"{span['name']}/{shot_type}",
                # where in its beat's footage the shot starts, in scene ticks
                "start": 0 if n == 0 else max(0, round((words[i0]["t0"] - span["t0"]) * 20)), "lighting": "day",
                "on_screen": "TODO: what this line shows", "overlays": [],
            })
    if clock:   # one unbroken shot of the player facing the camera, over both platforms' outro words
        shots.append({
            "id": len(shots) + 1, "beat": outro.SCENE, "at": round(clock["at"], 3), "t0": round(clock["at"], 3),
            "words": outro.line("yt", "<adjective>"), "shot_type": "wide", "camera": "moving",
            "src": f"{outro.SCENE}/{outro.CAMERA}", "start": outro.START, "lighting": "day",
            "on_screen": "the player jumps and punches the air, looking into the camera", "overlays": [],
        })
    for a, b in zip(shots, shots[1:]):
        a["t1"] = b["t0"]
    shots[-1]["t1"] = round(total, 3)
    shots[0]["src"] = "hook/hook"
    return {
        "version": 1, "format": "short", "archetype": archetype, "estimated_timing": estimated,
        "duration": round(total, 3),
        "frame_0_hook_shot": {"src": "hook/hook", "kind": "motion", "payoff_by_s": 0.5,
                              "description": "TODO: the oversized or moving thing on frame 0"},
        "beats": [{"name": s["name"], "t0": round(s["t0"], 3), "t1": round(s["t1"], 3), "text": s["text"]}
                  for s in spans] + ([{"name": outro.SCENE, "t0": round(clock["at"], 3), "t1": round(total, 3),
                                       "text": outro.line("yt", "<adjective>")}] if clock else []),
        "shots": shots,
    }


def validate(board: Any) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []

    def bad(msg: str, level: str = "FAIL") -> None:
        out.append({"level": level, "msg": msg})

    if not isinstance(board, dict):
        bad("storyboard must be a JSON object")
        return out
    if board.get("archetype") not in retention.ARCHETYPES:
        bad(f"archetype must be one of {', '.join(retention.ARCHETYPES)}")
    hook = board.get("frame_0_hook_shot")
    if not isinstance(hook, dict):
        bad("frame_0_hook_shot is required: {src, kind, payoff_by_s, description}")
    else:
        if hook.get("kind") not in HOOK_KINDS:
            bad(f"frame_0_hook_shot.kind must be one of {', '.join(HOOK_KINDS)}")
        by = hook.get("payoff_by_s")
        if not isinstance(by, (int, float)) or not 0 <= by <= 2.0:
            bad("frame_0_hook_shot.payoff_by_s must be 0-2 seconds")
        if not str(hook.get("src") or "").count("/") == 1:
            bad('frame_0_hook_shot.src must be "<scene>/<camera>"')
        desc = str(hook.get("description") or "").strip()
        if not desc:
            bad("frame_0_hook_shot.description is required")
        elif desc.startswith("TODO"):
            bad("frame_0_hook_shot.description is still TODO", "WARN")

    shots = board.get("shots")
    if not isinstance(shots, list) or not shots:
        bad("shots must be a non-empty list")
        return out
    todo, lengths, types, popups = 0, [], [], 0
    for k, s in enumerate(shots, 1):
        if not isinstance(s, dict):
            bad(f"shot {k} must be an object")
            continue
        for key, allowed in (("shot_type", SHOT_TYPES), ("camera", CAMERA_MOTION), ("lighting", LIGHTING)):
            if s.get(key) not in allowed:
                bad(f"shot {k}: {key} must be one of {', '.join(allowed)}")
        if str(s.get("src") or "").count("/") != 1:
            bad(f'shot {k}: src must be "<scene>/<camera>"')
        if k > 1 and not isinstance(s.get("at"), (str, int, float)):
            bad(f"shot {k}: at must be a phrase or seconds")
        t0, t1 = s.get("t0"), s.get("t1")
        if not isinstance(t0, (int, float)) or not isinstance(t1, (int, float)) or t1 <= t0:
            bad(f"shot {k}: needs t0 < t1 in seconds")
            continue
        length = t1 - t0
        if s.get("beat") == outro.SCENE:   # the outro is one shot as long as its words, and the fade after them
            todo += str(s.get("on_screen", "")).startswith("TODO")
            continue
        lengths.append(length)
        types.append(s.get("shot_type"))
        cap = MAX_STATIC if s.get("camera") == "static" else MAX_MOVING
        if length > cap + 0.01:
            bad(f"shot {k} runs {length:.1f} s (max {cap} s for a {s.get('camera')} shot)")
        todo += str(s.get("on_screen", "")).startswith("TODO")
        ovs = s.get("overlays", [])
        if not isinstance(ovs, list):
            bad(f"shot {k}: overlays must be a list")
            continue
        for ov in ovs:
            kind = ov.get("kind") if isinstance(ov, dict) else None
            if kind == "graphic_diagram":
                bad(f"shot {k}: no flat graphs. Show it in the world instead: a plan visual (measure, counter, tower, "
                    "versus, verdict)")
            popups += kind in ("hud_flash", "prohibited_badge")
            for msg in overlays.validate(ov):
                bad(f"shot {k}: {msg}")
    if lengths:
        avg = sum(lengths) / len(lengths)
        if not AVG_SHOT[0] - 0.05 <= avg <= AVG_SHOT[1] + 0.05:
            bad(f"average shot is {avg:.2f} s (needs {AVG_SHOT[0]}-{AVG_SHOT[1]} s)")
        for need in ("aerial", "close", "hud"):
            if need not in types:
                bad(f"no {need} shot: alternate aerial/wide shots, close-ups and HUD shots")
        same = sum(1 for a, b in zip(types, types[1:]) if a == b)
        if same > len(types) * 0.2:
            bad(f"{same} shots repeat the previous shot type", "WARN")
    if popups > MAX_POPUPS:
        bad(f"{popups} screen pop-ups (hud_flash, prohibited_badge): {MAX_POPUPS} at most. Put the rest in the world "
            "(a plan visual: stat, counter, verdict)")
    if todo:
        bad(f"{todo} shots still say TODO in on_screen", "WARN")
    return out


def compile_edit(board: dict, out: str = "short.mp4") -> dict:
    """edit.json from a storyboard: one edit shot per storyboard shot, overlays as timed graphics."""
    hook = board.get("frame_0_hook_shot") or {}
    shots, graphics = [], []
    for k, s in enumerate(board["shots"]):
        shot = {"at": 0 if k == 0 else s["at"], "src": hook.get("src") if k == 0 and hook.get("src") else s["src"],
                "start": s.get("start", 0), "camera": s.get("camera", "moving")}
        for key in ("band", "whip", "burst", "speed", "shake", "punch", "split", "grade", "zoom"):
            if key in s:
                shot[key] = s[key]
        if s.get("beat") == outro.SCENE:
            shot["outro"] = True    # starts on the outro's first word and is never split or cut short
        shots.append(shot)
        for ov in s.get("overlays", []):
            g = {key: val for key, val in ov.items() if key != "offset"}
            g["at"] = shot["at"]
            if ov.get("offset"):
                g["offset"] = ov["offset"]
            g.setdefault("dur", round(min(overlays.DEFAULT_DUR[ov["kind"]], s["t1"] - s["t0"]), 3))
            graphics.append(g)
    cfg = {"format": "short", "voice": "voice.wav", "script": "script.txt", "words": "words.json", "out": out,
           "scenes": "scenes", "retention": True, "archetype": board["archetype"], "shots": shots,
           "captions": {"style": "minecraft", "keywords": {}}, "graphics": graphics, "sounds": []}
    if any(s.get("outro") for s in shots):
        cfg["outro"] = True      # the voices and words are in outro.json (see outro.py)
    return cfg


def enforce_pacing(shots: list[dict], words: list[dict], total: float) -> tuple[list[dict], list[str]]:
    """Voice timings decide the real shot lengths. A shot over its cap is split at a word, and the second half is
    zoomed by PUNCH_ZOOM (at 1.0 it looks like the same shot: give a long line another camera). *shots* carry "t"."""
    out: list[dict] = []
    notes: list[str] = []
    queue = [dict(s) for s in shots]
    k = 0
    while k < len(queue):
        s = queue[k]
        if s.get("outro"):
            out.append(s)
            k += 1
            continue
        end = queue[k + 1]["t"] if k + 1 < len(queue) else total
        cap = MAX_MOVING if s.get("camera") == "moving" else MAX_STATIC
        length = end - s["t"]
        if length > cap + 0.01:
            mid = s["t"] + length / 2
            cuts = [w["t0"] for w in words if s["t"] + 0.6 < w["t0"] < end - 0.6]
            cut = min(cuts, key=lambda t: abs(t - mid)) if cuts else mid
            second = {**s, "t": cut, "zoom": 1.0 if s.get("zoom", 1.0) > 1.0 else PUNCH_ZOOM, "resume": cut - s["t"]}
            second["resume"] += s.get("resume", 0.0)
            second.pop("whip", None)
            second.pop("burst", None)
            queue.insert(k + 1, second)
            notes.append(f"shot at {s['t']:.2f} s ran {length:.1f} s: split at {cut:.2f} s; punch-in is off, so give it a second camera")
            continue
        out.append(s)
        k += 1
    return out, notes
