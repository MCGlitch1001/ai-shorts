"""Finds text or graphics that hang off the frame, so nothing gets cut. Checked where edit.py draws them.

begin(name, t) says what is being drawn; place() composites a piece and notes it when its solid pixels (not the soft
halo) fall outside the frame. edit.py saves found() as <out>_frame.json and tools/qa.py reports each as a FAIL.
"""
from __future__ import annotations

SOLID = 200       # alpha from this up counts as content: letters and their drop shadow, not the blurred halo

_now = ["", 0.0]
_found: dict[str, dict] = {}


def reset() -> None:
    _found.clear()
    begin("", 0.0)


def begin(name: str, t: float) -> None:
    _now[0], _now[1] = name, t


def check(img, x: float, y: float, size: tuple) -> None:
    box = img.getchannel("A").point(lambda a: 255 if a >= SOLID else 0).getbbox()
    if not box:
        return
    over = {"left": -(x + box[0]), "top": -(y + box[1]), "right": x + box[2] - size[0], "bottom": y + box[3] - size[1]}
    over = {side: int(px) for side, px in over.items() if px >= 1}
    if not over:
        return
    name, t = _now
    hit = _found.setdefault(name, {"what": name, "t0": t, "t1": t, "sides": {}})
    hit["t0"], hit["t1"] = min(hit["t0"], t), max(hit["t1"], t)
    for side, px in over.items():
        hit["sides"][side] = max(px, hit["sides"].get(side, 0))


def place(frame, img, x: int, y: int) -> None:
    check(img, x, y, frame.size)
    frame.alpha_composite(img, (x, y))


def found() -> list[dict]:
    return [{**h, "t0": round(h["t0"], 2), "t1": round(h["t1"], 2)} for h in _found.values()]
