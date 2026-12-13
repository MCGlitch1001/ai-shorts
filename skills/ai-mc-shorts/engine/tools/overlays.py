"""Composable overlay primitives, callable from a storyboard's "overlays" or edit.json's "graphics".

  hud_flash            {"text": "+64", "color": "y"}            a HUD panel that slams in with a border flash
  prohibited_badge     {"x": 540, "y": 700, "radius": 150, "label": "NO"}      red ring and slash
  graphic_diagram      {"style": "compare", "items": [{"label": "COAL", "value": 8}, ...]}  (2-4 bars)
                       {"style": "flow", "items": [{"label": "HOPPER"}, ...]}              (2-4 boxes, arrows)
  cutaway_timelapse    {"src": "scene/camera", "start": 0, "factor": 8, "label": "x8", "inset": false}
  day_night_timelapse  {"days": 3}                              tint cycle, sun and moon, day counter

All take "dur" (seconds); overlays stack in list order. Drawing needs Pillow; validation does not.
"""
from __future__ import annotations

import math
from typing import Any, Callable

import framecheck

KINDS = ["hud_flash", "prohibited_badge", "graphic_diagram", "cutaway_timelapse", "day_night_timelapse"]
DEFAULT_DUR = {"hud_flash": 0.5, "prohibited_badge": 1.2, "graphic_diagram": 2.0, "cutaway_timelapse": 1.8,
               "day_night_timelapse": 2.0}
COLORS = {"w": (255, 255, 255), "y": (255, 222, 40), "a": (64, 230, 240), "r": (255, 72, 72), "g": (90, 230, 90),
          "p": (200, 110, 255), "o": (255, 160, 40)}


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate(ov: Any) -> list[str]:
    if not isinstance(ov, dict):
        return ["an overlay must be an object"]
    kind = ov.get("kind")
    if kind not in KINDS:
        return [f"unknown overlay kind {kind!r}: use one of {', '.join(KINDS)}"]
    errs = []
    if "dur" in ov and not (_num(ov["dur"]) and 0 < ov["dur"] <= 6):
        errs.append(f"{kind}: dur must be 0-6 seconds")
    if "offset" in ov and not (_num(ov["offset"]) and ov["offset"] >= 0):
        errs.append(f"{kind}: offset must be 0 or more seconds")
    if "color" in ov and ov["color"] not in COLORS:
        errs.append(f"{kind}: color must be one of {', '.join(COLORS)}")
    if kind == "hud_flash" and not str(ov.get("text") or "").strip():
        errs.append("hud_flash needs text")
    if kind == "graphic_diagram":
        items = ov.get("items")
        if ov.get("style", "compare") not in ("compare", "flow"):
            errs.append('graphic_diagram style must be "compare" or "flow"')
        if not isinstance(items, list) or not 2 <= len(items) <= 4 \
                or not all(isinstance(i, dict) and str(i.get("label") or "").strip() for i in items):
            errs.append("graphic_diagram needs 2-4 items, each with a label")
        elif ov.get("style", "compare") == "compare" and not all(_num(i.get("value")) and i["value"] >= 0 for i in items):
            errs.append("graphic_diagram compare items need a value of 0 or more")
    if kind == "cutaway_timelapse":
        if str(ov.get("src") or "").count("/") != 1:
            errs.append('cutaway_timelapse needs src "<scene>/<camera>"')
        if "factor" in ov and not (_num(ov["factor"]) and 1 < ov["factor"] <= 64):
            errs.append("cutaway_timelapse factor must be over 1 and at most 64")
    if kind == "day_night_timelapse" and "days" in ov and not (isinstance(ov["days"], int) and 1 <= ov["days"] <= 1000):
        errs.append("day_night_timelapse days must be a whole number, 1-1000")
    return errs


def _pop(u: float, t: float = 0.14) -> float:
    if u >= t:
        return 1.0
    p = u / t - 1
    return 1 + 2.9 * p ** 3 + 1.9 * p ** 2


def _paste_center(frame, img, cx: float, cy: float, scale: float = 1.0) -> None:
    from PIL import Image
    if scale <= 0.02:
        return
    if scale != 1.0:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.NEAREST)
    framecheck.place(frame, img, max(0, int(cx - img.width / 2)), max(0, int(cy - img.height / 2)))


def draw(ov: dict, u: float, length: float, size: tuple, text: Callable):
    """One transparent RGBA frame at *u* seconds into the overlay. text(string, colour_key, scale) -> RGBA image.
    cutaway_timelapse only draws its label here; edit.py lays the video underneath."""
    from PIL import Image, ImageDraw
    vw, vh = size
    k = vw / 1080.0
    fr = Image.new("RGBA", (vw, vh))
    d = ImageDraw.Draw(fr)
    kind = ov["kind"]
    color = COLORS.get(ov.get("color", "y"), COLORS["y"])

    def label(s, c, scale):
        return text(str(s), c, max(1, int(round(scale * k))))

    if kind == "hud_flash":
        flash = max(0.0, 1 - u / 0.2)
        for i in range(int(40 * k)):
            a = int(230 * flash * (1 - i / (40 * k)))
            d.rectangle((i, i, vw - 1 - i, vh - 1 - i), outline=(*color, a))
        img = label(ov["text"], ov.get("color", "y"), 12)
        panel = Image.new("RGBA", (img.width + int(48 * k), img.height + int(32 * k)), (20, 20, 20, 215))
        ImageDraw.Draw(panel).rectangle((0, 0, panel.width - 1, panel.height - 1), outline=(*color, 255),
                                        width=max(2, int(6 * k)))
        panel.alpha_composite(img, ((panel.width - img.width) // 2, (panel.height - img.height) // 2))
        _paste_center(fr, panel, ov.get("x", vw / 2), ov.get("y", vh * 0.30), _pop(u))
    elif kind == "prohibited_badge":
        r = int(ov.get("radius", 150 * k))
        badge = Image.new("RGBA", (2 * r + 8, 2 * r + 8))
        b = ImageDraw.Draw(badge)
        width = max(4, r // 6)
        for pad, col in ((0, (0, 0, 0, 255)), (4, (230, 40, 40, 255))):
            w = width - pad * 2 if width > pad * 2 else 2
            b.ellipse((4 + pad, 4 + pad, 2 * r + 4 - pad, 2 * r + 4 - pad), outline=col, width=w if pad else width)
            off = (r - width / 2) * math.cos(math.pi / 4)
            b.line((r + 4 - off, r + 4 - off, r + 4 + off, r + 4 + off), fill=col, width=w if pad else width)
        cx, cy = ov.get("x", vw / 2), ov.get("y", vh * 0.38)
        _paste_center(fr, badge, cx, cy, 1.4 - 0.4 * min(1.0, u / 0.08))
        if ov.get("label"):
            _paste_center(fr, label(ov["label"], "r", 8), cx, cy + r + 50 * k, _pop(u))
    elif kind == "graphic_diagram":
        items = ov["items"]
        top, bot = int(vh * 0.14), int(vh * 0.52)
        d.rectangle((int(60 * k), top, vw - int(60 * k), bot), fill=(12, 12, 16, 220), outline=(255, 255, 255, 255),
                    width=max(2, int(5 * k)))
        grow = min(1.0, u / 0.5)
        grow = grow * grow * (3 - 2 * grow)
        n = len(items)
        if ov.get("style", "compare") == "compare":
            peak = max(float(i["value"]) for i in items) or 1.0
            col_w = (vw - 160 * k) / n
            base = bot - 100 * k
            for i, item in enumerate(items):
                cx = 80 * k + col_w * (i + 0.5)
                h = (base - top - 110 * k) * float(item["value"]) / peak * grow
                c = color if float(item["value"]) == peak else (150, 150, 160)
                d.rectangle((cx - col_w * 0.3, base - h, cx + col_w * 0.3, base), fill=(*c, 255))
                _paste_center(fr, label(f"{item['value']:g}", "w", 7), cx, base - h - 45 * k)
                _paste_center(fr, label(item["label"], "w", 4), cx, bot - 50 * k)
        else:
            row = (bot - top - 40 * k) / n
            for i, item in enumerate(items):
                if u < i * 0.25:
                    break
                cy = top + 20 * k + row * (i + 0.5)
                half = min(row * 0.32, 60 * k)
                d.rectangle((vw * 0.24, cy - half, vw * 0.76, cy + half), fill=(60, 60, 72, 255),
                            outline=(*color, 255), width=max(2, int(4 * k)))
                _paste_center(fr, label(item["label"], "w", 5), vw / 2, cy, _pop(u - i * 0.25))
                if i:
                    y = cy - row / 2
                    d.polygon([(vw / 2 - 26 * k, y - 14 * k), (vw / 2 + 26 * k, y - 14 * k), (vw / 2, y + 16 * k)],
                              fill=(*color, 255))
    elif kind == "cutaway_timelapse":
        img = label(ov.get("label") or f"x{ov.get('factor', 8):g}", "w", 7)
        x, y = int(vw * 0.08), int(vh * 0.16)
        d.rectangle((x - 16 * k, y - 12 * k, x + img.width + 16 * k, y + img.height + 12 * k), fill=(0, 0, 0, 170))
        framecheck.place(fr, img, x, y)
    elif kind == "day_night_timelapse":
        days = int(ov.get("days", 1))
        phase = (u / max(length, 0.05)) * days
        cycle = phase % 1.0
        night = max(0.0, -math.sin(cycle * 2 * math.pi))
        d.rectangle((0, 0, vw, vh), fill=(10, 16, 60, int(120 * night)))
        sun = cycle < 0.5
        p = (cycle % 0.5) * 2
        cx, cy = vw * (0.12 + 0.76 * p), vh * 0.22 - math.sin(p * math.pi) * vh * 0.11
        r = 48 * k
        d.rectangle((cx - r, cy - r, cx + r, cy + r), fill=(255, 222, 60, 255) if sun else (222, 228, 245, 255),
                    outline=(0, 0, 0, 255), width=max(2, int(6 * k)))
        _paste_center(fr, label(f"DAY {min(days, int(phase) + 1)}", "w", 7), vw / 2, vh * 0.30)
    return fr
