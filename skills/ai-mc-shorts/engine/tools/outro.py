"""The outro every video ends on: a fixed spoken line while the player jumps and punches the air, facing the camera.

The line is the last paragraph of script.txt, so the voice, the word timings and the captions treat it like any other
line. The rules that judge the writing (word count, beats, "no subscribe ending") look at the script without it.
The set is the writer's choice; the action and the camera are not. Standard library only, Python 3.9+.
"""
from __future__ import annotations

import re
from typing import Any

LINE = "Make sure to like and share the video!"
SCENE = "outro"
CAMERA = "outro"
START = "start"          # the edit begins where the action does, not on the recording's still lead-in
MIN_JUMPS = 3
MIN_PUNCHES = 6
MIN_MOVES = 3
MOVE_EVERY = 14          # ticks between changes of direction: longer than a hop, so each one carries the player
# where the player hops to, in turn: side to side and back and forth, all inside the tall frame
SPOTS = [[1.3, 0, 0.4], [-1.3, 0, -0.3], [1.0, 0, -0.6], [-1.0, 0, 0.6]]
TAIL_TICKS = 30          # footage left over after the line, so the last frame is never a freeze
DEFAULT_LENGTH = 90
CAMERA_HEIGHT = 2.9      # a little above the player's head (eyes at 1.62), so they look up into the lens


def _key(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def has(script: str) -> bool:
    """True when the script's last words are the outro line."""
    return _key(script).endswith(_key(LINE))


def strip(script: str) -> str:
    """The script without the outro line (unchanged when it has none)."""
    if not has(script):
        return script
    rows = script.rstrip().splitlines()
    tail = ""
    while rows and not _key(tail).endswith(_key(LINE)):
        tail = rows.pop() + " " + tail
    cut = tail.lower().rfind("make sure")           # the line may share a row with the last sentence
    before = tail[:cut].strip() if cut > 0 else ""
    if before:
        rows.append(before)
    body = "\n".join(rows).rstrip()
    return body + "\n" if body else ""


def append(script: str) -> str:
    """The script ending on the outro line, as its own paragraph."""
    body = strip(script).rstrip()
    return (body + "\n\n" if body else "") + LINE + "\n"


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


def plan_issues(plans: list[tuple[str, dict]]) -> list[str]:
    """FAIL lines for a missing or gutted outro scene. *plans*: (file stem, plan) pairs."""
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
    return out
