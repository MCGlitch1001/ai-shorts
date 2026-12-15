"""The outro every video ends on: the player jumps and punches the air, facing the camera, while the voice asks
viewers to like, subscribe or follow, and to send the video to a friend.

The footage is filmed ONCE. Two versions of the words go on top of it, one per platform:

  yt   "Like, subscribe, and send this to your <adjective> friend who also plays Minecraft!"
  ig   "Like, follow, and send this to your <adjective> friend who also plays Minecraft!"

The adjective is the writer's: a word or two about the kind of player who should get the video (noob, creeper-scared,
lag-hating). It is written to outro.json, and the voice step makes one outro voice per platform from it. The edit
renders the video up to the outro once (the master); ending.py then adds each platform's voice and captions (and, for
a channel, its account handle), and fades picture and sound to black over the last words.

The outro line is NOT part of script.txt, so the voice, the word timings and the writing rules look at the video only.
The set is the writer's choice; the action and the camera are not. Standard library only, Python 3.9+.
"""
from __future__ import annotations

import json
import math
import re
import wave
from pathlib import Path
from typing import Any, Optional

SCENE = "outro"
CAMERA = "outro"
START = "start"          # the edit begins where the action does, not on the recording's still lead-in
MIN_JUMPS = 3
MIN_PUNCHES = 6
MIN_MOVES = 3
MOVE_EVERY = 14          # ticks between changes of direction: longer than a hop, so each one carries the player
# where the player hops to, in turn: side to side and back and forth, all inside the tall frame
SPOTS = [[1.3, 0, 0.4], [-1.3, 0, -0.3], [1.0, 0, -0.6], [-1.0, 0, 0.6]]
TAIL_TICKS = 30          # footage left over after the fade, so the last frame is never a freeze
DEFAULT_LENGTH = 130
CAMERA_HEIGHT = 2.9      # a little above the player's head (eyes at 1.62), so they look up into the lens

# --- the words: one line per platform
VARIANTS = ("yt", "ig")                              # file suffixes: short.mp4 (yt), short.ig.mp4
NAMES = {"yt": "YouTube", "ig": "Instagram"}
CALLS = {"yt": "subscribe", "ig": "follow"}
GAME = "Minecraft"
FILE = "outro.json"
LEGACY_LINE = "Make sure to like and share the video!"   # the one-line outro older scripts ended on
MAX_ADJECTIVE_WORDS = 3
SECONDS_PER_WORD = 0.38  # for a dry run, before any voice exists
OUTRO_HINT = ("one to three words about the kind of player who should get THIS video, e.g. noob, creeper-scared, "
              "redstone-obsessed; the voice says it as \"Like, subscribe, and send this to your <adjective> friend who "
              "also plays Minecraft\", and \"follow\" instead of \"subscribe\" on Instagram")

# --- the timing, on the video's clock
GAP = 0.4                # quiet between the last word of the video and the first word of the outro
FADE_LEAD = 0.3          # the fade to black starts this long before the last word ends ...
FADE = 0.5               # ... and takes this long
END_PAD = FADE - FADE_LEAD   # so the video ends this long after the last word, on black


def line(variant: str, adjective: str) -> str:
    """What the voice says for one platform."""
    return f"Like, {CALLS[variant]}, and send this to your {adjective.strip()} friend who also plays {GAME}!"


def _key(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def has(script: str) -> bool:
    """True when the script's last words are the old one-line outro (newer scripts have none: it's in outro.json)."""
    return _key(script).endswith(_key(LEGACY_LINE))


def strip(script: str) -> str:
    """The script without the old outro line (unchanged when it has none)."""
    if not has(script):
        return script
    rows = script.rstrip().splitlines()
    tail = ""
    while rows and not _key(tail).endswith(_key(LEGACY_LINE)):
        tail = rows.pop() + " " + tail
    cut = tail.lower().rfind("make sure")           # the line may share a row with the last sentence
    before = tail[:cut].strip() if cut > 0 else ""
    if before:
        rows.append(before)
    body = "\n".join(rows).rstrip()
    return body + "\n" if body else ""


# ------------------------------------------------------------------ the adjective and outro.json
def adjective_issues(text: Any) -> list[str]:
    """Why *text* can't go between "your" and "friend" (an empty list means it can)."""
    text = text.strip() if isinstance(text, str) else ""
    if not text:
        return ["is empty"]
    out = []
    words = text.split()
    if len(words) > MAX_ADJECTIVE_WORDS or len(text) > 30:
        out.append(f"is too long: {MAX_ADJECTIVE_WORDS} words at most, so it is said in one breath")
    if not re.fullmatch(r"[A-Za-z][A-Za-z' -]*", text):
        out.append("may only have letters, spaces, hyphens and apostrophes (it is spoken and captioned as it is)")
    if re.search(r"\b(?:minecraft|friend|friends|subscribe|follow|like)\b", text, re.I):
        out.append("repeats a word of the line (Minecraft, friend, like, subscribe, follow): describe the player")
    try:
        import leftout   # the rule for every spoken word: nothing false, no "best", no "only"
        out += [m for m in leftout._claims("the adjective", text)]
    except ImportError:
        pass
    return out


def load(folder: Path) -> dict[str, Any]:
    try:
        data = json.loads((Path(folder) / FILE).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def adjective(folder: Path) -> Optional[str]:
    value = load(folder).get("adjective")
    return value.strip() if isinstance(value, str) and value.strip() else None


def folder_issues(folder: Path) -> list[str]:
    """FAIL lines for a project folder whose outro.json is missing or unusable."""
    word = adjective(folder)
    if word is None:
        return [f'FAIL outro: write {Path(folder) / FILE}: {{"adjective": "noob"}}. One to {MAX_ADJECTIVE_WORDS} words '
                f'about the kind of player who should get this video, said as: "{line("yt", "<adjective>")}"']
    return [f'FAIL outro: "adjective" {m}' if not m.startswith("the adjective") else f"FAIL outro: {m}"
            for m in adjective_issues(word)]


def voice_names(variant: str) -> dict[str, str]:
    return {"voice": f"outro.{variant}.wav", "words": f"outro.{variant}.words.json", "text": f"outro.{variant}.txt"}


def wav_seconds(path: Path) -> Optional[float]:
    try:
        with wave.open(str(path), "rb") as w:
            return w.getnframes() / float(w.getframerate())
    except (OSError, EOFError, wave.Error):
        return None


def spoken_seconds(folder: Path, variant: str) -> Optional[float]:
    """When the last word of one platform's outro ends, from its word timings (else the length of its voice file)."""
    names = voice_names(variant)
    try:
        words = json.loads((Path(folder) / names["words"]).read_text(encoding="utf-8"))
        end = max(float(w["t1"]) for w in words)
        if end > 0:
            return end
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return wav_seconds(Path(folder) / names["voice"])


def voices_current(folder: Path) -> bool:
    """Both platforms' outro voices exist and were made from the adjective that outro.json has now."""
    data, word = load(folder), adjective(folder)
    return word is not None and all(
        isinstance(data.get(v), dict) and data[v].get("line") == line(v, word) and bool(spoken_seconds(folder, v))
        for v in VARIANTS)


def write_info(folder: Path) -> dict[str, Any]:
    """Record, in outro.json, each platform's line, files and how long it is spoken. Keeps the writer's adjective."""
    data = load(folder)
    word = str(data.get("adjective") or "").strip()
    for v in VARIANTS:
        secs = spoken_seconds(folder, v)
        data[v] = {"line": line(v, word), **{k: n for k, n in voice_names(v).items() if k != "text"},
                   "seconds": round(secs, 3) if secs else None}
    (Path(folder) / FILE).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return data


def seconds(folder: Path, variant: str, estimate: bool = True) -> Optional[float]:
    """How long one platform's outro is spoken: measured when its voice exists, else estimated from the words."""
    done = spoken_seconds(folder, variant)
    if done:
        return done
    word = adjective(folder)
    if estimate and word:
        return len(line(variant, word).split()) * SECONDS_PER_WORD
    return None


def timeline(body_seconds: float, spoken: dict[str, float]) -> dict[str, Any]:
    """The outro on the video's clock. *body_seconds*: where the voice of the video ends; *spoken*: each platform's
    seconds of outro speech. "at": the outro's first word; "end": each platform's last word; "length": each
    platform's video length (the fade ends there); "total": the master's, long enough for the longest one."""
    at = body_seconds + GAP
    end = {v: at + float(s) for v, s in spoken.items()}
    length = {v: e + END_PAD for v, e in end.items()}
    return {"at": at, "end": end, "length": length, "total": max(length.values())}


def folder_timeline(folder: Path, body_seconds: float, estimate: bool = True) -> Optional[dict[str, Any]]:
    spoken = {v: seconds(folder, v, estimate) for v in VARIANTS}
    if any(s is None for s in spoken.values()):
        return None
    return timeline(body_seconds, spoken)  # type: ignore[arg-type]


def footage_ticks(folder: Path) -> int:
    """How long to film the outro scene: its longest line, the fade, and a little over (20 ticks a second)."""
    longest = max((seconds(folder, v) or 0.0) for v in VARIANTS)
    return int(math.ceil((longest + END_PAD) * 20)) + TAIL_TICKS if longest else DEFAULT_LENGTH


# ------------------------------------------------------------------ the scene
def camera_pos(fmt: str) -> list[float]:
    return [0, CAMERA_HEIGHT, 4.4 if fmt == "wide" else 5.0]


def actions(length: int, eye_target: list[float]) -> list[dict[str, Any]]:
    """Hop about from spot to spot, punching all the way; the eyes go to the camera and stay there."""
    out: list[dict[str, Any]] = [{"t": 0, "do": "look", "at": eye_target, "speed": 14}]
    out += [{"t": t, "do": "walk", "to": SPOTS[k % len(SPOTS)], "look": "keep"}
            for k, t in enumerate(range(0, length, MOVE_EVERY))]
    out += [{"t": t, "do": "jump"} for t in range(1, length, 6)]     # asked often, so each landing hops again at once
    out += [{"t": t, "do": "swing"} for t in range(0, length, 5)]
    return sorted(out, key=lambda a: a["t"])


def plan(name: str, fmt: str, width: int, height: int, length: int = DEFAULT_LENGTH) -> dict[str, Any]:
    """A plan that passes `scene.py check` as it is. Change "set" and "stage" to suit the video."""
    wide = fmt == "wide"
    pos = camera_pos(fmt)
    return {
        "name": name,
        "format": fmt,
        "length": int(length),
        "player": {"pos": [0, 0, 0], "face": list(pos)},
        "set": [{"floor": "grass_block", "from": [-10, -10], "to": [10, 10]}],
        "setup": [],
        "actions": actions(int(length), list(pos)),
        "cameras": [{"name": CAMERA, "pos": list(pos), "look": [0, 1.2, 0], "fov": 55 if wide else 65}],
        "export": {"width": width, "height": height, "fps": 30},
    }


def plan_issues(plans: list[tuple[str, dict]], needed: Optional[int] = None) -> list[str]:
    """FAIL lines for a missing or gutted outro scene. *plans*: (file stem, plan) pairs; *needed*: ticks of footage
    the voices call for (footage_ticks)."""
    data = next((d for stem, d in plans if stem == SCENE), None)
    if data is None:
        return [f"FAIL outro: no plans/{SCENE}.json. Make it with: mcs.py template plan {SCENE} --write"]
    out = []
    kinds = [a.get("do") for a in data.get("actions") or [] if isinstance(a, dict)]
    if kinds.count("jump") < MIN_JUMPS or kinds.count("swing") < MIN_PUNCHES:
        out.append(f'FAIL outro: the player must keep jumping ({MIN_JUMPS}+ "jump") and punching the air '
                   f'({MIN_PUNCHES}+ "swing"); keep the template\'s actions')
    if kinds.count("walk") + kinds.count("sprint") < MIN_MOVES:
        out.append(f'FAIL outro: the player must keep hopping about ({MIN_MOVES}+ "walk" with "look": "keep")')
    if CAMERA not in [c.get("name") for c in data.get("cameras") or [] if isinstance(c, dict)]:
        out.append(f'FAIL outro: keep the "{CAMERA}" camera, the player looks into it')
    length = data.get("length")
    if needed and isinstance(length, (int, float)) and length < needed - TAIL_TICKS:
        out.append(f'FAIL outro: the scene is {int(length)} ticks long but the outro voices run longer: make it '
                   f'{needed} long: mcs.py template plan {SCENE} --write --force, then set it up again')
    return out
