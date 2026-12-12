"""Draws the die texture: a player-head skin (256x256, so each face is 32x32 and the pips come out round) with a white
body, a hairline edge and black pips (the look of the dice in the best Minecraft explainers). Opposite faces add up to 7. Written from code, so the repo ships no pictures.

The "dice" device wears it as a player head: {"minecraft:profile": {"texture": "sceneengine:entity/die"}}.
"""
import struct
import zlib

S = 4                      # 64x64 skin layout drawn 4x bigger
FACE = 8 * S
# where each face sits in a skin's head (in 64x64 units), and the number drawn on it
FACES = {"top": ((8, 0), 6), "bottom": ((16, 0), 1), "front": ((8, 8), 2), "back": ((24, 8), 5),
         "right": ((0, 8), 3), "left": ((16, 8), 4)}
BODY, RIM, PIP, ONE = (250, 250, 250, 255), (214, 214, 218, 255), (18, 18, 22, 255), (18, 18, 22, 255)
L, M, R = 8, 16, 24
PIPS = {1: [(M, M)], 2: [(L, L), (R, R)], 3: [(L, L), (M, M), (R, R)], 4: [(L, L), (R, L), (L, R), (R, R)],
        5: [(L, L), (R, L), (M, M), (L, R), (R, R)], 6: [(L, L), (R, L), (L, M), (R, M), (L, R), (R, R)]}


def _face(n):
    """32x32 RGBA rows for the face showing n."""
    rad = 4.6 if n == 1 else 3.4
    col = ONE if n == 1 else PIP
    rows = []
    for y in range(FACE):
        row = []
        for x in range(FACE):
            rim = min(x, y, FACE - 1 - x, FACE - 1 - y) < 1
            c = RIM if rim else BODY
            cover = 0       # 4x4 supersampling for smooth pip edges
            for sy in range(4):
                for sx in range(4):
                    px, py = x + (sx + 0.5) / 4, y + (sy + 0.5) / 4
                    if any((px - cx) ** 2 + (py - cy) ** 2 <= rad * rad for cx, cy in PIPS[n]):
                        cover += 1
            if cover:
                k = cover / 16
                c = tuple(round(c[i] * (1 - k) + col[i] * k) for i in range(3)) + (255,)
            row.append(c)
        rows.append(row)
    return rows


def write_die_png(path):
    W = 64 * S
    img = [[(0, 0, 0, 0)] * W for _ in range(W)]
    for (fx, fy), n in FACES.values():
        for y, row in enumerate(_face(n)):
            img[fy * S + y][fx * S:fx * S + FACE] = row
    raw = b"".join(b"\0" + b"".join(bytes(p) for p in row) for row in img)
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
