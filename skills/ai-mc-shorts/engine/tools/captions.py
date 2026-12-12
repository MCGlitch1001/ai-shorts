"""Retention captions: 1 word (2 at most) popping in, blocky white with a thick black outline, centred at 63 % of
the height, one accent colour for numbers and twist words, the @handle directly below. No headline banner.

The whole caption track is one stream of transparent strips, so the video is re-encoded once. Needs Pillow.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Callable, Optional

import overlays
import retention

CENTER_Y = 0.63
STRIP_H = 240
TEXT_CY = 92                      # caption centre inside the strip
MARK_CY = 180
MAX_W = 940
FPS = 30
POP = (0.72, 1.12)                # scale on the first and second frame of a new caption
SHORT_WORDS = {"a", "an", "the", "to", "of", "in", "on", "is", "it", "at", "and", "or", "my", "so", "be", "as", "if",
               "you", "i", "we", "no"}
TWIST = {"but", "except", "until", "unless", "never", "free", "wrong", "instead", "zero", "only", "not"}


def clean(word: str) -> str:
    return re.sub(r"[.,:;?!\"]+$", "", re.sub(r"^[\"']+", "", word)).upper()


def chunk(words: list[dict]) -> list[list[int]]:
    """One word per caption; a short filler word rides with the next one."""
    out, i = [], 0
    while i < len(words):
        w = str(words[i]["w"])
        low = re.sub(r"[^a-z]", "", w.lower())
        if low in SHORT_WORDS and w[-1:] not in ".?!," and i + 1 < len(words) and words[i + 1]["t0"] - words[i]["t1"] < 0.2 \
                and len(w) + len(str(words[i + 1]["w"])) <= 14:
            out.append([i, i + 1])
            i += 2
        else:
            out.append([i])
            i += 1
    return out


def accent_of(word: str, accent: str, keywords: dict) -> str:
    key = re.sub(r"[^a-z0-9]", "", word.lower())
    if key in keywords:
        return keywords[key]
    if retention.NUMERIC_RE.fullmatch(key) or re.search(r"\d", key) or key in TWIST:
        return accent
    return "w"


def timed(words: list[dict], total: float, accent: str = "y", keywords: Optional[dict] = None) -> list[dict]:
    """[{t0, t1, words: [(text, colour)]}] with at most one accented word per caption."""
    keywords = {re.sub(r"[^a-z0-9]", "", k.lower()): v for k, v in (keywords or {}).items()}
    groups = chunk(words)
    out = []
    for n, group in enumerate(groups):
        t0 = 0.0 if n == 0 else max(0.0, words[group[0]]["t0"] - 0.06)
        if n + 1 < len(groups):
            t1 = max(t0, words[groups[n + 1][0]]["t0"] - 0.06)
        else:
            t1 = min(total, words[group[-1]]["t1"] + 0.5)
        pairs, used = [], False
        for i in group:
            c = accent_of(str(words[i]["w"]), accent, keywords)
            if c != "w" and used:
                c = "w"
            used = used or c != "w"
            pairs.append((clean(str(words[i]["w"])), c))
        out.append({"t0": round(t0, 3), "t1": round(t1, 3), "words": pairs})
    return out


def blocky(sheet, words: list[tuple], scale: int):
    """Bold Minecraft-font words with a black outline one game pixel thick."""
    from PIL import Image, ImageChops, ImageFilter
    glyphs = []
    for n, (text, color) in enumerate(words):
        if n:
            glyphs.append((None, None))
        for ch in text:
            o = ord(ch) if ord(ch) < 256 else ord("?")
            x, y = (o % 16) * 8, (o // 16) * 8
            cell = sheet.crop((x, y, x + 8, y + 8)).getchannel("A").point(lambda a: 255 if a else 0)
            box = cell.getbbox()
            width = box[2] if box else 3
            bold = Image.new("L", (width + 1, 8))
            bold.paste(cell.crop((0, 0, width, 8)), (0, 0))
            shifted = Image.new("L", bold.size)
            shifted.paste(cell.crop((0, 0, width, 8)), (1, 0))
            glyphs.append((ImageChops.lighter(bold, shifted), overlays.COLORS.get(color, overlays.COLORS["w"])))
    width = sum((g.width + 1) if g else 4 for g, _ in glyphs) + 2
    img = Image.new("RGBA", (width, 10))
    x = 1
    for g, color in glyphs:
        if g is None:
            x += 4
            continue
        img.paste(Image.new("RGBA", g.size, (*color, 255)), (x, 1), g)
        x += g.width + 1
    outline = img.getchannel("A").filter(ImageFilter.MaxFilter(3))
    base = Image.new("RGBA", img.size, (0, 0, 0, 255))
    base.putalpha(outline)
    base.alpha_composite(img)
    return base.resize((base.width * scale, base.height * scale), Image.NEAREST)


def _watermark(handle: str, text: Callable):
    if not handle:
        return None
    handle = handle if handle.startswith("@") else "@" + handle
    img = text([(handle, "w")], 3)
    img.putalpha(img.getchannel("A").point(lambda a: int(a * 0.55)))
    return img


def build_track(caps: list[dict], total: float, size: tuple, folder: Path, render: Callable, handle: str = "",
                scale: int = 9) -> tuple[Path, int, list[dict]]:
    """Write the strips and a concat list. render(words, scale) -> RGBA.
    Returns (list file, overlay y, manifest of where each caption sits in the frame)."""
    from PIL import Image
    vw, vh = size
    k = vw / 1080.0
    strip_h, text_cy, mark_cy = (max(2, int(v * k) // 2 * 2) for v in (STRIP_H, TEXT_CY, MARK_CY))
    top = int(round(vh * CENTER_Y)) - text_cy
    folder.mkdir(parents=True, exist_ok=True)
    mark = _watermark(handle, lambda words, s: render(words, max(1, int(round(s * k)))))

    def save(name: str, img) -> tuple[Path, Optional[tuple]]:
        strip = Image.new("RGBA", (vw, strip_h))
        box = None
        if img is not None:
            x, y = (vw - img.width) // 2, max(0, text_cy - img.height // 2)
            strip.alpha_composite(img, (max(0, x), y))
            box = (max(0, x), top + y, img.width, img.height)
        if mark is not None:
            strip.alpha_composite(mark, ((vw - mark.width) // 2, max(0, mark_cy - mark.height // 2)))
        path = folder / name
        strip.save(path)
        return path, box

    blank = save("blank.png", None)[0]
    frames: list[tuple[Path, int]] = []
    manifest: list[dict] = []
    cursor = 0
    for n, cap in enumerate(caps):
        f0, f1 = max(cursor, round(cap["t0"] * FPS)), round(cap["t1"] * FPS)
        if f1 <= f0:
            continue
        if f0 > cursor:
            frames.append((blank, f0 - cursor))
        s = max(1, int(round(scale * k)))
        img = render(cap["words"], s)
        while img.width > MAX_W * k and s > 2:
            s -= 1
            img = render(cap["words"], s)
        left = f1 - f0
        for j, grow in enumerate(POP):
            if left <= 1:
                break
            small = img.resize((max(1, int(img.width * grow)), max(1, int(img.height * grow))), Image.NEAREST)
            frames.append((save(f"c{n:04d}_{j}.png", small)[0], 1))
            left -= 1
        path, box = save(f"c{n:04d}.png", img)
        frames.append((path, left))
        manifest.append({"t0": round(f0 / FPS, 3), "t1": round(f1 / FPS, 3), "box": box,
                         "text": " ".join(w for w, _ in cap["words"])})
        cursor = f1
    end = max(cursor, int(round(total * FPS)))
    if end > cursor:
        frames.append((blank, end - cursor))
    lines = ["ffconcat version 1.0"]
    for path, count in frames:
        lines += [f"file '{path.name}'", f"duration {count / FPS:.6f}"]
    lines.append(f"file '{frames[-1][0].name}'")
    listing = folder / "captions.txt"
    listing.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return listing, top, manifest
