#!/usr/bin/env python3
"""Block props that move like real things (after a study of @enclippych's handmade props).

Registered as visuals (see visuals.py); every position is stage coordinates, every time a scene tick.

  {"type": "rig", "id": "house", "structure": "village/plains/houses/plains_small_house_1", "at": [0, 0, 0], "t": 20,
   "parts": {"roof": {"y": [4, 99]}}, "moves": [{"type": "tip", "part": "all", "dir": [1, 0, 0], "angle": 30, "t": 40, "ticks": 14, "ease": "in"}]}
        a real build (a vanilla structure, a block list or fills) that, at "t", becomes props (the real blocks go 2 ticks
        later, so there's no empty frame) and then tips, splits, folds, wobbles, sinks, lifts or scatters as rigid parts.
  {"type": "score_bar", "id": "score", "at": [3, 0, 0], "block": "gold_block", "steps": [[10, 4], [30, 6.25], [50, 10]],
   "cut": {"t": 90, "to": 5, "block": "redstone_block"}}
        a column of real-looking blocks whose height IS the number (fractions too), the number riding on top; "cut" slices
        it: a blade swipes through, the top falls off and shatters, what's left turns into another block.
  {"type": "block_clock", "id": "clk", "at": [0, 4, 0], "facing": "south", "t": 10, "spin": [{"t": 20, "ticks": 60, "turns": 2}]}
        a clock built from blocks (gold rim, pale face, dark marks, red hands) that assembles from the middle out.
  {"type": "slot_board", "id": "cap", "at": [0, 1, 0], "rows": 7, "cols": 10, "t": 10, "steps": [[30, 22], [50, 48], [70, 68]]}
        a board of slots that flip from one colour to another in batches, with "n / total" over it.
  {"type": "pole", "id": "pole", "at": [2, 0, 0], "height": 20, "t": 10}
        a red-and-white surveyor's pole that builds itself up, block by block.

Rig parts and moves (all coordinates inside the rig are LOCAL block-corner coordinates: block (0, 0, 0) is the cube from
the rig's "at" corner, x 0..1, y 0..1, z 0..1, so an edge is an integer):
  "parts": {"name": {"x": [lo, hi], "y": [lo, hi], "z": [lo, hi], "blocks": ["oak_log", "stripped_oak_log"]}}
           first match wins (ranges include both ends, on block coordinates); blocks left over are part "rest";
           "all" means every block.
  moves (each has "part", "t", "ticks", "ease": linear|in|in3|out|out3|inout|back):
   {"type": "tip", "dir": [1, 0, 0], "angle": 30, "pivot": [x, y, z]?, "by": [0, -0.5, 0]?}
        turn over toward dir around the part's bottom edge on that side (or "pivot"), optionally moving "by" as well
   {"type": "turn", "axis": [0, 1, 0], "angle": 90, "pivot": [x, y, z], "by": [...]?}
   {"type": "move", "by": [0, 2, 0]}
   {"type": "wobble", "dir": [1, 0, 0], "amp": 4, "cycles": 2, "pivot": [x, y, z]?}       sway and settle back
   {"type": "fold", "dir": [1, 0, 0], "angle": 60, "base": y?, "top": "roof"}
        every block of the part leans around the foot of its own column (a frame racking like a parallelogram);
        part "top" rides on top, staying level
   {"type": "scatter", "from": [x, y, z], "power": 0.6, "up": 0.3, "spin": 18, "floor": 0, "seed": 1, "vanish": 20}
        every block flies off on its own, spinning, falls under gravity and lies where it lands ("vanish": pop out
        that many ticks after landing)
  "settle": {"t": T}  put real blocks back where the props ended (only for parts that didn't turn), props go 2 ticks later
"""
import gzip
import io
import json
import math
import os
import random
import struct
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ------------------------------------------------------------------ quaternions (x, y, z, w)


def q_axis(axis, deg):
    n = math.sqrt(sum(a * a for a in axis)) or 1.0
    h = math.radians(deg) / 2
    s = math.sin(h)
    return (axis[0] / n * s, axis[1] / n * s, axis[2] / n * s, math.cos(h))


def q_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz)


def q_rot(q, v):
    qx, qy, qz, qw = q
    x, y, z = v
    tx, ty, tz = 2 * (qy * z - qz * y), 2 * (qz * x - qx * z), 2 * (qx * y - qy * x)
    return (x + qw * tx + (qy * tz - qz * ty), y + qw * ty + (qz * tx - qx * tz), z + qw * tz + (qx * ty - qy * tx))


I = (0.0, 0.0, 0.0, 1.0)


def q_engine(pitch, yaw, roll):
    """The engine's prop rotation: yaw (around up), then pitch (x), then roll (z): q = qYaw * qPitch * qRoll."""
    return q_mul(q_mul(q_axis((0, 1, 0), yaw), q_axis((1, 0, 0), pitch)), q_axis((0, 0, 1), roll))


def euler_engine(q):
    """Inverse of q_engine: (pitch, yaw, roll) in degrees."""
    x, y, z, w = q
    r02 = 2 * (x * z + w * y)
    r22 = 1 - 2 * (x * x + y * y)
    r12 = 2 * (y * z - w * x)
    r10 = 2 * (x * y + w * z)
    r11 = 1 - 2 * (x * x + z * z)
    b = math.degrees(math.asin(max(-1.0, min(1.0, -r12))))
    if abs(r12) > 0.99999:   # gimbal: put everything in yaw
        a = math.degrees(math.atan2(-2 * (x * z - w * y), 1 - 2 * (y * y + z * z)))
        return (b, a, 0.0)
    return (b, math.degrees(math.atan2(r02, r22)), math.degrees(math.atan2(r10, r11)))


def _unwrap(prev, cur):
    if prev is None:
        return cur
    return tuple(c + 360 * round((p - c) / 360) for p, c in zip(prev, cur))


# ------------------------------------------------------------------ easing

def ease(name, w):
    w = max(0.0, min(1.0, w))
    if name == "linear":
        return w
    if name == "in":
        return w * w
    if name == "in3":
        return w * w * w
    if name == "out":
        return 1 - (1 - w) ** 2
    if name == "out3":
        return 1 - (1 - w) ** 3
    if name == "back":
        c, u = 1.70158, w - 1
        return 1 + (c + 1) * u ** 3 + c * u ** 2
    return w * w * (3 - 2 * w)   # inout


# ------------------------------------------------------------------ block models (the engine's index)

_MODELS = None


def _models():
    global _MODELS
    if _MODELS is None:
        _MODELS = json.loads((ROOT / "src/main/resources/sceneengine/block_models.json").read_text())
    return _MODELS


def model_turn(block):
    """The block state's own turn (x, y degrees) as the engine applies it, or None if there's no model for it."""
    name = (block.split("[")[0]).replace("minecraft:", "")
    want = [kv.strip() for kv in block[block.index("[") + 1:block.rindex("]")].split(",")] if "[" in block else []
    rows = _models().get(name)
    if not rows:
        return None
    for r in rows:
        have = r[0].split(",")
        if all(w in have for w in want):
            return (r[2], r[3])
    return (rows[0][2], rows[0][3])


def model_block(block):
    """The block string with only the properties the model index knows (waterlogged, powered... would make the
    engine's lookup fall back to the first variant: the wrong shape or turn)."""
    name = _name(block)
    rows = _models().get(name)
    if not rows:
        return name
    if "[" not in block:   # no state given: the game's usual default, not the index's first row (that was a sideways log)
        keys = {kv.split("=")[0]: kv.split("=")[1] for r in rows for kv in r[0].split(",") if "=" in kv}
        dflt = {"axis": "y", "facing": "north", "half": "bottom", "type": "bottom", "shape": "straight", "face": "floor",
                "attachment": "floor", "hinge": "left", "open": "false", "part": "foot", "hanging": "false", "age": "0"}
        want = [f"{k}={dflt[k]}" for k in keys if k in dflt]
        if not want:
            return name
        block = name + "[" + ",".join(want) + "]"
    known = {kv.split("=")[0] for r in rows for kv in r[0].split(",") if "=" in kv}
    keep = [f"{k}={v}" for k, v in sorted(_props(block).items()) if k in known]
    return name + ("[" + ",".join(keep) + "]" if keep else "")


Y180 = (0.0, 1.0, 0.0, 0.0)


def model_q(block):
    """The display rotation that shows this block state the way the world draws it: the state's own turn
    (Y(-y) X(-x), as Minecraft turns block models), then 180 degrees round up, because an item display draws its
    item turned half round (stairs on a rig faced backwards without this, kit_rig 11-30)."""
    t = model_turn(block)
    if t is None:
        return None
    return q_mul(q_engine(-t[0], -t[1], 0), Y180)


# blocks drawn by the game's entity renderers (no usable model) and things that aren't blocks at all
SKIP_NAMES = {"air", "cave_air", "void_air", "structure_void", "barrier", "light", "water", "lava", "bubble_column", "moving_piston"}
SKIP_SUFFIX = ("_bed", "chest", "_sign", "_banner", "_head", "_skull", "shulker_box", "decorated_pot", "conduit")
ATTACHED = ("torch", "lantern", "door", "carpet", "pressure_plate", "button", "ladder", "vine", "sign", "banner",
            "flower_pot", "potted_", "wheat", "carrots", "potatoes", "beetroots", "rail", "lever", "bell", "snow",
            "redstone_wire", "repeater", "comparator", "sapling", "short_grass", "tall_grass", "fern", "dandelion",
            "poppy", "tulip", "orchid", "allium", "bluet", "daisy", "cornflower", "lily", "bush", "chain", "trapdoor")


def _name(b):
    return b.split("[")[0].replace("minecraft:", "")


def _props(b):
    if "[" not in b:
        return {}
    return dict(kv.split("=", 1) for kv in b[b.index("[") + 1:b.rindex("]")].split(",") if "=" in kv)


def pieces(block):
    """How to draw one block with props: [(model block, centre offset, scale)]. Panes and fences have no single model
    in the index (they're multipart), so they're built from a thin glass sheet / a post plus rails."""
    n, pr = _name(block), _props(block)
    if n.endswith("glass_pane"):
        glass = n[:-5] if n != "glass_pane" else "glass"
        ew = pr.get("east") == "true" or pr.get("west") == "true"
        ns = pr.get("north") == "true" or pr.get("south") == "true"
        out = []
        if ew or not (ew or ns):
            out.append((glass, (0, 0, 0), (1.0 if ew else 0.14, 1, 0.14)))
        if ns:
            out.append((glass, (0, 0, 0), (0.14, 1, 1.0)))
        return out
    if n.endswith("_fence") and not n.endswith("nether_brick_fence"):
        planks = n.replace("_fence", "_planks").replace("bamboo_planks", "bamboo_planks")
        out = [(n, (0, 0, 0), (1, 1, 1))]   # the post (the index has the post model)
        for side, d in (("east", (1, 0, 0)), ("west", (-1, 0, 0)), ("south", (0, 0, 1)), ("north", (0, 0, -1))):
            if pr.get(side) == "true":
                for y in (0.4375 - 0.5 + 0.09375, 0.8125 - 0.5 + 0.09375):
                    sx, sz = (0.5, 0.125) if d[2] == 0 else (0.125, 0.5)
                    out.append((planks, (d[0] * 0.25, y, d[2] * 0.25), (sx, 0.1875, sz)))
        return out
    return [(block, (0, 0, 0), (1, 1, 1))]


# ------------------------------------------------------------------ vanilla structures (.nbt inside the game jar)

def _jar():
    cands = sorted(ROOT.glob(".gradle/loom-cache/minecraftMaven/net/minecraft/minecraft-merged-*/*/minecraft-merged-*.jar"))
    cands += sorted(Path.home().glob(".gradle/caches/fabric-loom/*/minecraft-merged.jar"))
    if not cands:
        raise SystemExit("rig: can't find the Minecraft jar (run the engine once so Gradle unpacks it)")
    return cands[0]


def _nbt(data):
    f = io.BytesIO(data)

    def rd(fmt):
        return struct.unpack(">" + fmt, f.read(struct.calcsize(">" + fmt)))[0]

    def string():
        n = rd("H")
        return f.read(n).decode("utf-8", "replace")

    def payload(t):
        if t == 1: return rd("b")
        if t == 2: return rd("h")
        if t == 3: return rd("i")
        if t == 4: return rd("q")
        if t == 5: return rd("f")
        if t == 6: return rd("d")
        if t == 7: return f.read(rd("i"))
        if t == 8: return string()
        if t == 9:
            et, n = rd("b"), rd("i")
            return [payload(et) for _ in range(n)]
        if t == 10:
            d = {}
            while True:
                ct = rd("b")
                if ct == 0:
                    return d
                key = string()   # the name comes before the payload in the file
                d[key] = payload(ct)
        if t == 11: return [rd("i") for _ in range(rd("i"))]
        if t == 12: return [rd("q") for _ in range(rd("i"))]
        raise ValueError(f"bad nbt tag {t}")

    t = rd("b")
    string()
    return payload(t)


def structure_blocks(name):
    """[(x, y, z, "block[state]")] of a vanilla structure, e.g. "village/plains/houses/plains_small_house_1"."""
    name = name.replace("minecraft:", "")
    with zipfile.ZipFile(_jar()) as z:
        raw = z.read(f"data/minecraft/structure/{name}.nbt")
    d = _nbt(gzip.decompress(raw))
    pal = d.get("palette") or d["palettes"][0]

    def state(p):
        s = (p.get("Name") or p.get("id")).replace("minecraft:", "")   # 26.x writes id/properties, older Name/Properties
        props = p.get("Properties") or p.get("properties")
        if props:
            s += "[" + ",".join(f"{k}={v}" for k, v in sorted(props.items())) + "]"
        return s

    out = []
    for b in d["blocks"]:
        s = state(pal[b["state"]])
        if _name(s) == "jigsaw":
            fs = (b.get("nbt") or {}).get("final_state", "minecraft:air")
            s = fs.replace("minecraft:", "")
        x, y, zz = b["pos"]
        out.append((x, y, zz, s))
    return out


# ------------------------------------------------------------------ the motion solver


def _pid(s):
    return "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in s)


class Piece:
    __slots__ = ("block", "cell", "c0", "scale", "mq")

    def __init__(self, block, cell, c0, scale, mq):
        self.block, self.cell, self.c0, self.scale, self.mq = block, cell, c0, scale, mq


def _bbox(cells):
    xs, ys, zs = [c[0] for c in cells], [c[1] for c in cells], [c[2] for c in cells]
    return (min(xs), min(ys), min(zs)), (max(xs) + 1, max(ys) + 1, max(zs) + 1)


def solve(pieces_, parts, moves, at, t0, t1):
    """Per piece: [(tick, offset, euler)] for every tick t0..t1, plus {piece index: landing tick} for scatters.
    parts: {name: set of cells}; moves use local corner coordinates; at = stage position of local (0, 0, 0)'s bottom centre."""
    def stage(p):   # local corner coordinates -> stage coordinates
        return (at[0] + p[0] - 0.5, at[1] + p[1], at[2] + p[2] - 0.5)

    allcells = set().union(*parts.values()) if parts else set()
    parts = dict(parts)
    parts["all"] = allcells
    prepared = []
    for m in sorted(moves, key=lambda m: m["t"]):
        names = m.get("part", "all")
        names = names if isinstance(names, list) else [names]
        cells = set()
        for nm in names:
            if nm not in parts:
                raise SystemExit(f'rig move: no part "{nm}" (parts: {", ".join(parts)})')
            cells |= parts[nm]
        lo, hi = _bbox(cells) if cells else ((0, 0, 0), (1, 1, 1))
        k = dict(m)
        k["_cells"] = cells
        typ = m.get("type", "move")
        d = m.get("dir", [1, 0, 0])
        dn = math.sqrt(sum(a * a for a in d)) or 1
        d = [a / dn for a in d]
        k["_dir"] = d
        k["_axis"] = (d[2], 0.0, -d[0])  # up x dir: turning "up" toward dir
        if "pivot" in m:
            k["_pivot"] = stage(m["pivot"])
        elif typ in ("tip",):
            px = hi[0] if d[0] > 0.01 else lo[0] if d[0] < -0.01 else (lo[0] + hi[0]) / 2
            pz = hi[2] if d[2] > 0.01 else lo[2] if d[2] < -0.01 else (lo[2] + hi[2]) / 2
            k["_pivot"] = stage((px, lo[1], pz))
        else:
            k["_pivot"] = stage(((lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2))
        if typ == "fold":
            k["_base"] = at[1] + float(m.get("base", lo[1]))
            k["_height"] = float(m.get("height", hi[1] - float(m.get("base", lo[1]))))
            k["_top"] = parts.get(m["top"], set()) if m.get("top") else set()
        if typ == "scatter":
            k["_from"] = stage(m.get("from", [(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2]))
            k["_rng"] = random.Random(m.get("seed", 1))
        prepared.append(k)

    def delta(m, pc, tick):
        """(q, t) rigid transform of this move at this tick for this piece (x -> q x + t), or None."""
        if tick < m["t"]:
            return None
        typ = m.get("type", "move")
        ticks = max(1, int(m.get("ticks", 10)))
        w = (tick - m["t"]) / ticks
        if typ == "wobble":
            if w >= 1:
                return None
            ang = float(m.get("amp", 4)) * math.sin(2 * math.pi * float(m.get("cycles", 1.5)) * w) * (1 - w)
            q = q_axis(m["_axis"], ang)
            p = m["_pivot"]
            rp = q_rot(q, p)
            return q, (p[0] - rp[0], p[1] - rp[1], p[2] - rp[2])
        s = ease(m.get("ease", "inout"), w)
        by = [float(a) * s for a in m.get("by", [0, 0, 0])]
        if typ == "move":
            return I, tuple(by)
        if typ == "fold":
            th = math.radians(float(m.get("angle", 60))) * s
            d, h = m["_dir"], m["_height"]
            if pc.cell in m["_top"]:
                return I, (d[0] * h * math.sin(th) + by[0], h * (math.cos(th) - 1) + by[1], d[2] * h * math.sin(th) + by[2])
            q = q_axis(m["_axis"], math.degrees(th))
            p = (pc.c0[0], m["_base"], pc.c0[2])   # the foot of this block's own column
            rp = q_rot(q, p)
            return q, (p[0] - rp[0] + by[0], p[1] - rp[1] + by[1], p[2] - rp[2] + by[2])
        if typ == "tip":
            q = q_axis(m["_axis"], float(m.get("angle", 30)) * s)
        elif typ == "turn":
            q = q_axis(m.get("axis", [0, 1, 0]), float(m.get("angle", 90)) * s)
        else:
            raise SystemExit(f'rig: unknown move type "{typ}"')
        p = m["_pivot"]
        rp = q_rot(q, p)
        return q, (p[0] - rp[0] + by[0], p[1] - rp[1] + by[1], p[2] - rp[2] + by[2])

    out, landed = [], {}
    for i, pc in enumerate(pieces_):
        mine = [m for m in prepared if pc.cell in m["_cells"] or (m.get("type") == "fold" and pc.cell in m.get("_top", ()))]
        scat = next((m for m in mine if m.get("type") == "scatter"), None)
        keys, prev = [], None
        ball = None
        for tick in range(t0, t1 + 1):
            if scat is not None and tick >= scat["t"]:
                if ball is None:   # launch from wherever it is now
                    c, q = keys[-1][3] if keys else (pc.c0, pc.mq)
                    rng = scat["_rng"]
                    f = scat["_from"]
                    v = [c[0] - f[0], c[1] - f[1], c[2] - f[2]]
                    n = math.sqrt(sum(a * a for a in v)) or 1
                    pw = float(scat.get("power", 0.5)) * rng.uniform(0.6, 1.2)
                    vel = [v[0] / n * pw, v[1] / n * pw + float(scat.get("up", 0.3)) * rng.uniform(0.6, 1.3), v[2] / n * pw]
                    ax = (rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))
                    ball = {"c": list(c), "v": vel, "q": q, "ax": ax, "sp": float(scat.get("spin", 18)) * rng.uniform(0.5, 1.4),
                            "floor": at[1] + float(scat.get("floor", 0)), "done": False}
                if not ball["done"]:
                    ball["v"][1] -= 0.08
                    for a in range(3):
                        ball["c"][a] += ball["v"][a]
                    ball["q"] = q_mul(q_axis(ball["ax"], ball["sp"]), ball["q"])
                    if ball["c"][1] - 0.4 * pc.scale[1] <= ball["floor"]:
                        ball["c"][1] = ball["floor"] + 0.4 * pc.scale[1]
                        ball["done"] = True
                        landed[i] = tick
                c, q = tuple(ball["c"]), ball["q"]
            else:
                R, T = I, (0.0, 0.0, 0.0)
                for m in mine:
                    if m.get("type") == "scatter":
                        continue
                    dl = delta(m, pc, tick)
                    if dl is None:
                        continue
                    dq, dt = dl
                    rt = q_rot(dq, T)
                    R, T = q_mul(dq, R), (rt[0] + dt[0], rt[1] + dt[1], rt[2] + dt[2])
                rc = q_rot(R, pc.c0)
                c = (rc[0] + T[0], rc[1] + T[1], rc[2] + T[2])
                q = q_mul(R, pc.mq)
            e = _unwrap(prev, euler_engine(q))
            prev = e
            keys.append((tick, (c[0] - pc.c0[0], c[1] - pc.c0[1], c[2] - pc.c0[2]), e, (c, q)))
        out.append(keys)
    return out, landed


def _r(v, n=4):
    return [round(a, n) for a in v]


def piece_props(prefix, pieces_, keys, t0, extra=None):
    """Turns solved keys into engine props (one item display per piece, in at t0 at full size)."""
    props = []
    for i, (pc, ks) in enumerate(zip(pieces_, keys)):
        # keys only while something changes (plus the ends): a still prop needs none
        # a key every tick once anything moves (sparse keys make the engine's curve overshoot next to a still run)
        kk = [{"t": tick - t0, "offset": _r(off), "rot": _r(e, 3)} for tick, off, e, _ in ks]
        if all(k["offset"] == kk[0]["offset"] and k["rot"] == kk[0]["rot"] for k in kk):
            kk = kk[:1]
        else:   # once it has stopped for good, no more keys: a still prop only re-sends every 5 ticks (the engine)
            last = max(j for j in range(1, len(kk)) if (kk[j]["offset"], kk[j]["rot"]) != (kk[j - 1]["offset"], kk[j - 1]["rot"]))
            kk = kk[:min(len(kk), last + 2)]
        sc = [round(s * 1.002, 4) for s in pc.scale]
        bottom = (pc.c0[0], pc.c0[1] - pc.scale[1] / 2, pc.c0[2])
        p = {"id": f"{prefix}_{i}", "block": pc.block, "at": _r(bottom), "scale": sc, "rot": list(euler_engine(pc.mq)),
             "in": {"t": t0, "anim": "none"}, "keys": kk}
        if extra:
            p.update(extra(i, pc))
        props.append(p)
    return props


# ------------------------------------------------------------------ rig


def _parse_blocks(v):
    if v.get("structure"):
        return structure_blocks(v["structure"])
    out = [tuple(b) for b in v.get("blocks", [])]
    for a, b, blk in v.get("fill", []):
        for x in range(min(a[0], b[0]), max(a[0], b[0]) + 1):
            for y in range(min(a[1], b[1]), max(a[1], b[1]) + 1):
                for z in range(min(a[2], b[2]), max(a[2], b[2]) + 1):
                    out.append((x, y, z, blk))
    last = {}
    for x, y, z, blk in out:   # later entries win
        last[(x, y, z)] = blk
    return [(x, y, z, b) for (x, y, z), b in last.items()]


def _in(rng, val):
    return rng is None or (min(rng) <= val <= max(rng))


def rig(v):
    rid, at, t0 = _pid(v["id"]), v.get("at", [0, 0, 0]), int(v.get("t", 0))
    blocks = _parse_blocks(v)
    skipped, real, pcs = {}, [], []
    for x, y, z, blk in blocks:
        n = _name(blk)
        if n in SKIP_NAMES:
            continue
        real.append((x, y, z, blk))
        if n.endswith(SKIP_SUFFIX):
            skipped[n] = skipped.get(n, 0) + 1
            continue
        for mb, off, sc in pieces(blk):
            mb = model_block(mb)
            mq = model_q(mb)
            if mq is None:
                skipped[_name(mb)] = skipped.get(_name(mb), 0) + 1
                continue
            c0 = (at[0] + x + off[0], at[1] + y + 0.5 + off[1], at[2] + z + off[2])
            pcs.append(Piece(mb, (x, y, z), c0, sc, mq))
    if skipped:
        print(f"rig {v['id']}: no prop model for {', '.join(f'{k} x{n}' for k, n in sorted(skipped.items()))}: "
              f"they vanish when the rig takes over", file=sys.stderr)
    # parts
    parts, taken = {}, set()
    for name, sel in (v.get("parts") or {}).items():
        cells = set()
        for x, y, z, blk in real:
            c = (x, y, z)
            if c in taken:
                continue
            if _in(sel.get("x"), x) and _in(sel.get("y"), y) and _in(sel.get("z"), z) and \
                    (not sel.get("blocks") or _name(blk) in [b.replace("minecraft:", "") for b in sel["blocks"]]):
                cells.add(c)
        taken |= cells
        parts[name] = cells
    parts["rest"] = {(x, y, z) for x, y, z, _ in real} - taken
    moves = v.get("moves", [])
    t1 = max([t0] + [int(m["t"]) + int(m.get("ticks", 10)) + (80 if m.get("type") == "scatter" else 0) for m in moves])
    if v.get("settle"):
        t1 = max(t1, int(v["settle"]["t"]))
    keys, landed = solve(pcs, parts, moves, at, t0, t1)

    allc = {(x, y, z) for x, y, z, _ in real}

    def cells_of(m):
        names = m.get("part", "all")
        names = names if isinstance(names, list) else [names]
        return set().union(*[allc if n == "all" else parts.get(n, set()) for n in names])

    scats = [(m, cells_of(m)) for m in moves if m.get("type") == "scatter"]

    def extra(i, pc):
        e = {}
        scat = next((m for m, cs in scats if pc.cell in cs), None)
        if scat and scat.get("vanish") is not None and i in landed:
            e["out"] = {"t": landed[i] + int(scat["vanish"]) + (i % 5), "anim": "pop"}
        elif v.get("out"):
            e["out"] = dict(v["out"])
        if v.get("bright", True):
            # lit as daylight: at the takeover a prop samples light from inside the still-solid real block and draws
            # black for a frame (kit_rig 11-30); crops as props also came out darker than the real ones
            e["bright"] = True
        return e
    props = piece_props(rid, pcs, keys, t0, extra)

    order_place = sorted(real, key=lambda b: (any(a in _name(b[3]) for a in ATTACHED), b[1]))
    order_remove = sorted(real, key=lambda b: (not any(a in _name(b[3]) for a in ATTACHED), -b[1]))
    setup = [f"setblock ~{at[0] + x} ~{at[1] + y} ~{at[2] + z} {b}" for x, y, z, b in order_place] if v.get("build", True) else []
    lo, hi = _bbox([(x, y, z) for x, y, z, _ in real])
    cx, cy, cz = at[0] + (lo[0] + hi[0]) / 2, at[1] + (lo[1] + hi[1]) / 2, at[2] + (lo[2] + hi[2]) / 2
    rad = max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) + 6
    events = [{"t": t0 + 2, "cmd": [f"setblock ~{at[0] + x} ~{at[1] + y} ~{at[2] + z} air" for x, y, z, _ in order_remove], "id": f"{rid}.takeover"},
              {"t": t0 + 3, "every": 1, "until": t0 + 10, "cmd": f"execute positioned ~{cx:.1f} ~{cy:.1f} ~{cz:.1f} run kill @e[type=item,distance=..{rad}]"}]
    for k, m in enumerate(moves):
        events.append({"t": int(m["t"]) + int(m.get("ticks", 10)), "cmd": "!mark", "id": f"{rid}.{m.get('id', 'move' + str(k))}"})
    if v.get("settle"):
        ts = int(v["settle"]["t"])
        cmds = []
        for pc, ks in zip(pcs, keys):
            tick, off, e, (c, q) = next((k for k in ks if k[0] == ts), ks[-1])
            dot = abs(sum(a * b for a, b in zip(q, pc.mq)))
            if dot > 0.9999 and tuple(pc.scale) == (1, 1, 1):
                bx, by, bz = round(c[0]), round(c[1] - 0.5), round(c[2])
                cmds.append(f"setblock ~{bx} ~{by} ~{bz} {pc.block}")
        events.append({"t": ts, "cmd": cmds})
        for p in props:
            p["out"] = {"t": ts + 2, "anim": "none"}
    out = {"setup": setup, "props": props, "events": events}
    if len(pcs) > 60:   # summoning hundreds of displays in one tick: give that tick room (video speed unchanged)
        out["slow"] = [{"from": max(0, t0 - 1), "to": t0 + 4, "rate": 4}]
        if len(pcs) > 120 and moves:   # and hundreds of poses a tick while it moves (kit_rig drifted on a busy Mac, 11-30)
            out["slow"].append({"from": t0 + 5, "to": t1 + 1, "rate": 10})
    return out


# ------------------------------------------------------------------ score bar


def _fmtv(val, v):
    f = v.get("format")
    if f:
        return f.format(val)
    return f"{val:g}" if abs(val - round(val)) > 1e-6 else f"{int(round(val))}"


def score_bar(v):
    """A column whose height is the number; a cut slices the top off and turns the rest into another block."""
    rid, at = _pid(v["id"]), v["at"]
    blk, w = v.get("block", "gold_block"), float(v.get("width", 1.0))
    unit = float(v.get("unit", 1.0))           # blocks per 1 of the value
    steps = sorted(([int(t), float(val)] for t, val in v["steps"]), key=lambda s: s[0])
    grow = int(v.get("grow", 8))
    cut = v.get("cut")
    lab = v.get("label", {})
    color = lab.get("color", "yellow") if isinstance(lab, dict) else "yellow"
    lsize = lab.get("size", 1.0) if isinstance(lab, dict) else 1.0
    t_first = steps[0][0]
    t_end = int(v.get("until", (cut["t"] + 60) if cut else steps[-1][0] + 60))
    t_cut = int(cut["t"]) if cut else None

    def h_at(t):
        h = 0.0
        for st, val in steps:
            if t < st:
                break
            h0 = h
            h = h0 + (val * unit - h0) * ease("out3", (t - st) / grow)
        return h

    hmax = max(h_at(t) for t in range(t_first, (t_cut or t_end) + 1))
    n = int(math.ceil(hmax - 1e-6))
    props, events = [], []
    stop = t_cut + 1 if cut else t_end
    for i in range(n):
        keys = []
        for t in range(t_first, stop + 1):
            sy = min(1.0, h_at(t) - i)
            # an empty slot shrinks on every axis (a flat full-width sliver shows as a floating line)
            keys.append({"t": t - t_first, "scale": [w, round(sy, 4), w] if sy > 0.002 else [0.0001, 0.0001, 0.0001]})
        p = {"id": f"{rid}_b{i}", "block": blk, "at": [at[0], at[1] + i, at[2]], "scale": [0.0001, 0.0001, 0.0001],
             "in": {"t": t_first, "anim": "none"}, "keys": keys}
        if cut:
            p["out"] = {"t": t_cut + 1, "anim": "none"}
        props.append(p)
    # the number riding on top
    for k, (st, val) in enumerate(steps):
        nxt = steps[k + 1][0] if k + 1 < len(steps) else (t_cut + 3 if cut else None)
        keys = []
        for t in range(st, (nxt or t_end) + 1):
            bump = 1 + 0.25 * max(0.0, 1 - (t - st) / 5)
            keys.append({"t": t - st, "offset": [0, round(h_at(t), 3), 0], "scale": [bump] * 3})
        p = {"id": f"{rid}_n{k}", "text": _fmtv(val, v), "color": color, "bold": True, "size": lsize,
             "at": [at[0], at[1] + 0.35, at[2]], "in": {"t": st, "anim": "none"}, "keys": keys}
        if nxt is not None:
            p["out"] = {"t": nxt, "anim": "none"}
        props.append(p)
        events.append({"t": st + 2, "cmd": f"playsound minecraft:block.note_block.bell block @a ~{at[0]} ~{at[1] + h_at(st + grow)} ~{at[2]} 0.8 {1.0 + 0.1 * k:.2f}"})
    if cut:
        to = float(cut["to"]) * unit
        hc = h_at(t_cut)
        d = cut.get("dir", [1, 0, 0])
        nb = cut.get("block", "redstone_block")
        full = int(math.floor(to + 1e-6))
        # the bottom turns into the new block, from the cut down, two blocks a tick (Clippych: ~0.17 s for 5 blocks)
        for i in range(int(math.ceil(to - 1e-6))):
            sy = max(0.0001, min(1.0, to - i))
            ts = t_cut + 3 + (full - 1 - i if i < full else 0) // 2
            props.append({"id": f"{rid}_c{i}", "block": blk, "at": [at[0], at[1] + i, at[2]], "scale": [w, round(max(0.0001, min(1.0, to - i)), 4), w],
                          "in": {"t": t_cut + 1, "anim": "none"}, "out": {"t": ts, "anim": "none"}})
            props.append({"id": f"{rid}_r{i}", "block": nb, "at": [at[0], at[1] + i, at[2]], "scale": [w, round(sy, 4), w],
                          "in": {"t": ts, "anim": "none"},
                          "keys": [{"t": 0, "scale": [w * 1.14, round(sy * 1.06, 4), w * 1.14]}, {"t": 4, "scale": [w, round(sy, 4), w]}]})
            events.append({"t": ts, "cmd": f"particle minecraft:dust{{color:[1.0,0.1,0.1],scale:1.2}} ~{at[0]} ~{at[1] + i + 0.5} ~{at[2]} 0.35 0.3 0.35 0 8 force"})
        events.append({"t": t_cut + 3, "cmd": f"playsound minecraft:block.redstone_torch.burnout block @a ~{at[0]} ~{at[1] + to} ~{at[2]} 1 0.9"})
        # the top: knocked sideways the way the blade travels, leans slowly, then drops, lies there and crumbles
        tops = []
        for i in range(full, int(math.ceil(hc - 1e-6))):
            lo_y = max(i, to)
            sy = min(i + 1, hc) - lo_y
            if sy <= 0.01:
                continue
            c0 = (at[0], at[1] + lo_y + sy / 2, at[2])
            tops.append(Piece(blk, (0, i, 0), c0, (w, sy, w), I))
        L = hc - to
        if tops:
            slide = [d[0] * 0.35, 0, d[2] * 0.35]
            piv = [0.5 + 0.5 * d[0] * w + slide[0], to, 0.5 + 0.5 * d[2] * w + slide[2]]   # local corner coords of the bar's cell
            moves = [{"type": "move", "part": "all", "t": t_cut + 2, "ticks": 2, "ease": "out", "by": slide},
                     {"type": "tip", "part": "all", "t": t_cut + 3, "ticks": 11, "ease": "out", "dir": d, "angle": 22, "pivot": piv},
                     {"type": "tip", "part": "all", "t": t_cut + 14, "ticks": 7, "ease": "in", "dir": d, "angle": 68, "pivot": piv},
                     {"type": "move", "part": "all", "t": t_cut + 15, "ticks": 6, "ease": "in", "by": [d[0] * 0.6, -to, d[2] * 0.6]}]
            parts = {"all": {pc.cell for pc in tops}}
            land = t_cut + 21
            crumble = int(cut.get("crumble", 16))
            keys, _ = solve(tops, parts, moves, [at[0], at[1], at[2]], t_cut + 1, land + 2)
            for k_, p in enumerate(piece_props(f"{rid}_top", tops, keys, t_cut + 1)):
                p["out"] = {"t": land + 8 + (k_ % 3) * 2, "anim": "pop", "ticks": crumble}
                props.append(p)
            mid = [at[0] + d[0] * (0.95 + L / 2), at[1] + 0.4, at[2] + d[2] * (0.95 + L / 2)]
            bp = f"minecraft:block{{block_state:{{Name:\"minecraft:{_name(blk)}\"}}}}"
            spread = f"{abs(d[0]) * L / 3 + 0.3:.2f} 0.25 {abs(d[2]) * L / 3 + 0.3:.2f}"
            events.append({"t": land, "cmd": [
                f"particle {bp} ~{mid[0]:.2f} ~{mid[1]:.2f} ~{mid[2]:.2f} {spread} 0 {int(15 * L) + 10} force",
                f"playsound minecraft:block.metal.fall block @a ~{mid[0]:.2f} ~{mid[1]:.2f} ~{mid[2]:.2f} 1.5 0.8"], "id": f"{rid}.landed"})
            events.append({"t": land + 8, "every": 2, "until": land + 8 + crumble, "cmd": f"particle {bp} ~{mid[0]:.2f} ~{mid[1]:.2f} ~{mid[2]:.2f} {spread} 0 {int(8 * L) + 6} force"})
            events.append({"t": land + 9, "cmd": f"playsound minecraft:block.metal.break block @a ~{mid[0]:.2f} ~{mid[1]:.2f} ~{mid[2]:.2f} 1.2 0.9", "id": f"{rid}.shatter"})
        # the blade: a flat red-and-white saw spinning through at the cut height, travelling the way the top falls
        blade = cut.get("blade", "saw")
        if blade:
            span, ticks = float(cut.get("span", 3.0)), int(cut.get("blade_ticks", 10))
            pos = [[round(d[0] * span * (2 * u / ticks - 1), 3), 0, round(d[2] * span * (2 * u / ticks - 1), 3)] for u in range(ticks + 1)]
            if blade == "saw":
                R_ = float(cut.get("blade_size", 1.5))
                arms = [("white_concrete", [2 * R_, 0.16, 0.5], 0), ("white_concrete", [2 * R_, 0.16, 0.5], 90),
                        ("red_concrete", [2 * R_ * 1.12, 0.13, 0.22], 45), ("red_concrete", [2 * R_ * 1.12, 0.13, 0.22], 135),
                        ("red_concrete", [0.55, 0.26, 0.55], 0)]
                for k_, (b_, sc, y0) in enumerate(arms):
                    props.append({"id": f"{rid}_saw{k_}", "block": b_, "scale": sc, "at": [at[0] - d[0] * span, round(at[1] + to - sc[1] / 2, 3), at[2] - d[2] * span],
                                  "in": {"t": t_cut - ticks // 2, "anim": "none"}, "out": {"t": t_cut + ticks // 2 + 1, "anim": "none"},
                                  "keys": [{"t": u, "offset": [pos[u][0] + d[0] * span, 0, pos[u][2] + d[2] * span], "rot": [0, y0 - 47 * u, 0]} for u in range(ticks + 1)]})
            else:
                bs = float(cut.get("blade_size", 2.2))
                props.append({"id": f"{rid}_blade", "item": blade, "size": bs, "at": [at[0], at[1] + to - 0.02, at[2]],
                              "in": {"t": t_cut - ticks // 2, "anim": "none"}, "out": {"t": t_cut + ticks // 2 + 1, "anim": "none"},
                              "keys": [{"t": u, "offset": [pos[u][0], -bs / 2, pos[u][2]], "rot": [-90, -47 * u, 0]} for u in range(ticks + 1)]})
            events.append({"t": t_cut + 1, "cmd": [
                f"particle minecraft:crit ~{at[0]} ~{at[1] + to} ~{at[2]} 0.35 0.05 0.35 0.25 30 force",
                f"playsound minecraft:entity.player.attack.sweep block @a ~{at[0]} ~{at[1] + to} ~{at[2]} 2 1"], "id": f"{rid}.cut"})
        # the new number
        props.append({"id": f"{rid}_ncut", "text": cut.get("label", _fmtv(float(cut["to"]), v)), "color": cut.get("color", "red"),
                      "bold": True, "size": lsize, "at": [at[0], at[1] + to + 0.35, at[2]], "in": {"t": t_cut + 6, "anim": "pop"}})
    events.append({"t": t_end, "cmd": "!mark", "id": f"{rid}.done"})
    return {"props": props, "events": events}


# ------------------------------------------------------------------ block clock

_FACING = {"south": ((1, 0, 0), (0, 0, 1)), "north": ((-1, 0, 0), (0, 0, -1)),
           "east": ((0, 0, -1), (1, 0, 0)), "west": ((0, 0, 1), (-1, 0, 0))}   # (right, toward the viewer)


def block_clock(v):
    """A clock built from blocks, assembling from the middle out; the hands sweep with "spin"."""
    rid, at, t0 = _pid(v["id"]), v["at"], int(v.get("t", 0))
    right, nrm = _FACING[v.get("facing", "south")]
    cell = float(v.get("cell", 0.5))
    R = int(v.get("radius", 3))
    rim, face, mark = v.get("rim", "gold_block"), v.get("face", "white_concrete"), v.get("marks", "black_concrete")
    up = (0, 1, 0)
    yaw = {"south": 0, "north": 180, "east": 90, "west": 270}[v.get("facing", "south")]

    def P(u, w, n=0.0):   # face-plane coordinates -> stage
        return [at[0] + right[0] * u * cell + nrm[0] * n * cell, at[1] + w * cell + n * 0, at[2] + right[2] * u * cell + nrm[2] * n * cell]

    props = []
    marks = {(0, R - 1), (0, -(R - 1)), (R - 1, 0), (-(R - 1), 0)}
    for i in range(-R, R + 1):
        for j in range(-R, R + 1):
            r = math.hypot(i, j)
            if r > R + 0.45:
                continue
            blk = rim if r > R - 0.55 else (mark if (i, j) in marks else face)
            c = P(i, j)
            props.append({"id": f"{rid}_c{i + R}_{j + R}", "block": blk, "size": cell, "at": [round(c[0], 3), round(c[1] - cell / 2, 3), round(c[2], 3)],
                          "in": {"t": t0 + int(r * 1.6), "anim": "pop", "ticks": 6}, **({"out": dict(v["out"])} if v.get("out") else {})})
    # hands: thin blocks standing on the centre, turning around the face normal
    spins = sorted(v.get("spin", []), key=lambda s: s["t"])
    t_end = int(v.get("until", (spins[-1]["t"] + spins[-1].get("ticks", 40) + 20) if spins else t0 + 80))
    start_min = float(v.get("minute", 0)) * 6   # degrees clockwise from 12
    start_hour = float(v.get("hour", 10)) * 30 + start_min / 12

    def angle(t, hour):
        a = start_hour if hour else start_min
        for s in spins:
            k = ease(s.get("ease", "inout"), (t - s["t"]) / max(1, s.get("ticks", 40)))
            a += 360 * float(s.get("turns", 1)) * k / (12 if hour else 1)
        return a

    tin = t0 + int(R * 1.6) + 4
    for name, L, thick, blk, hour in (("hour", (R - 1.3) * cell, 0.26, v.get("hour_hand", "black_concrete"), True),
                                      ("min", (R - 0.6) * cell, 0.18, v.get("minute_hand", "red_concrete"), False)):
        keys = []
        base = P(0, 0, 0.55 + (0.12 if not hour else 0.0))
        for t in range(tin, t_end + 1):
            a = angle(t, hour)
            q = q_mul(q_axis(nrm, -a), q_engine(0, yaw, 0))
            keys.append({"t": t - tin, "rot": _r(euler_engine(q), 3)})
        prev = None
        for k in keys:
            k["rot"] = list(_unwrap(prev, tuple(k["rot"])))
            prev = tuple(k["rot"])
        props.append({"id": f"{rid}_{name}", "block": blk, "at": [round(base[0], 3), round(base[1], 3), round(base[2], 3)],
                      "scale": [thick * cell * 2, L, thick * cell], "pivot": [0, 0, 0], "in": {"t": tin, "anim": "pop", "ticks": 5},
                      "keys": keys, **({"out": dict(v["out"])} if v.get("out") else {})})
    hub = P(0, 0, 0.75)
    props.append({"id": f"{rid}_hub", "block": v.get("hub", "gold_block"), "size": cell * 0.5,
                  "at": [round(hub[0], 3), round(hub[1] - cell * 0.25, 3), round(hub[2], 3)], "in": {"t": tin + 2, "anim": "pop", "ticks": 5},
                  **({"out": dict(v["out"])} if v.get("out") else {})})
    events = [{"t": s["t"], "every": max(2, int(v.get("tick_every", 4))), "until": s["t"] + s.get("ticks", 40),
               "cmd": f"playsound minecraft:block.note_block.hat block @a ~{at[0]} ~{at[1]} ~{at[2]} 0.5 1.6"} for s in spins if v.get("tick_sound", True)]
    return {"props": props, "events": events}


# ------------------------------------------------------------------ slot board


def slot_board(v):
    """rows x cols slots that flip from "on" to "off" in batches (a cap filling up), "n / total" above."""
    rid, at, t0 = _pid(v["id"]), v["at"], int(v.get("t", 0))
    right, nrm = _FACING[v.get("facing", "south")]
    rows, cols = int(v.get("rows", 7)), int(v.get("cols", 10))
    pitch, cs = float(v.get("pitch", 0.62)), float(v.get("cell", 0.46))
    on, off, frame = v.get("on", "lime_concrete"), v.get("off", "red_concrete"), v.get("frame", "black_concrete")
    total = rows * cols
    W, H = cols * pitch + 0.5, rows * pitch + 0.5

    def P(u, w, n):
        return [at[0] + right[0] * u + nrm[0] * n, at[1] + w, at[2] + right[2] * u + nrm[2] * n]

    props = []
    bg = P(0, 0, -0.1)
    props.append({"id": f"{rid}_frame", "block": frame, "at": _r(bg, 3), "scale": [W if right[0] else 0.2, H, W if right[2] else 0.2],
                  "in": {"t": t0, "anim": "grow", "ticks": 8}})
    order = [(r, c) for r in range(rows) for c in range(cols)]   # bottom-left first
    if v.get("order") == "top_down":
        order = [(rows - 1 - r, c) for r, c in order]
    steps = sorted(([int(t), int(n)] for t, n in v.get("steps", [])), key=lambda s: s[0])
    flip_at = {}
    done = 0
    for st, n in steps:
        for k in range(done, min(n, total)):
            flip_at[order[k]] = st + (k - done) // max(1, int(v.get("per_tick", 3)))
        done = max(done, min(n, total))
    for r in range(rows):
        for c in range(cols):
            u = (c - (cols - 1) / 2) * pitch
            w = 0.25 + r * pitch + (pitch - cs) / 2
            pos = _r(P(u, w, 0.02), 3)
            tin = t0 + 4 + (r + c) // 2
            p = {"id": f"{rid}_{r}_{c}", "block": on, "size": cs, "at": pos, "in": {"t": tin, "anim": "pop", "ticks": 5}}
            if (r, c) in flip_at:
                tf = flip_at[(r, c)]
                p["out"] = {"t": tf, "anim": "none"}
                props.append({"id": f"{rid}_{r}_{c}x", "block": off, "size": cs, "at": pos, "in": {"t": tf, "anim": "none"},
                              "keys": [{"t": 0, "scale": [1.25, 1.25, 1.25]}, {"t": 4, "scale": [1, 1, 1]}]})
            props.append(p)
    lab = v.get("counter", True)
    events = []
    if lab:
        color = (lab.get("color") if isinstance(lab, dict) else None) or "yellow"
        top = P(0, H + 0.2, 0)
        marks = [[t0 + 4, 0]] + steps
        for k, (st, n) in enumerate(marks):
            nxt = marks[k + 1][0] if k + 1 < len(marks) else None
            col = v.get("full_color", "red") if n >= total else color
            p = {"id": f"{rid}_n{k}", "text": f"{n} / {total}", "color": col, "bold": True, "size": float(v.get("label_size", 0.8)),
                 "at": _r(top, 3), "in": {"t": st, "anim": "none"}, "keys": [{"t": 0, "scale": [1.2, 1.2, 1.2]}, {"t": 4, "scale": [1, 1, 1]}]}
            if nxt is not None:
                p["out"] = {"t": nxt, "anim": "none"}
            props.append(p)
        for st, n in steps:
            events.append({"t": st, "cmd": f"playsound minecraft:block.note_block.bit block @a ~{at[0]} ~{at[1] + H / 2} ~{at[2]} 1 {0.7 + 0.8 * n / total:.2f}"})
    return {"props": props, "events": events}


# ------------------------------------------------------------------ pole


def pole(v):
    """A red-and-white surveyor's pole that builds itself up, block by block (a ruler you read without numbers)."""
    rid, at, t0 = _pid(v["id"]), v["at"], int(v.get("t", 0))
    hgt, every, w = int(v.get("height", 10)), int(v.get("every", 1)), float(v.get("width", 0.45))
    blocks = v.get("blocks", ["red_concrete", "white_concrete"])
    stripe = int(v.get("stripe", 1))
    props, events = [], []
    for i in range(hgt):
        props.append({"id": f"{rid}_{i}", "block": blocks[(i // stripe) % len(blocks)], "at": [at[0], at[1] + i, at[2]], "scale": [w, 1, w],
                      "in": {"t": t0 + i * every, "anim": "rise", "ticks": 5, "height": 1.0}})
        if i % 2 == 0:
            events.append({"t": t0 + i * every + 2, "cmd": f"playsound minecraft:block.wood.place block @a ~{at[0]} ~{at[1] + i} ~{at[2]} 0.7 {0.9 + 0.6 * i / hgt:.2f}"})
    if v.get("label"):
        props.append({"id": f"{rid}_lab", "text": str(v["label"]), "color": v.get("color", "red"), "bold": True, "size": float(v.get("label_size", 1.0)),
                      "at": [at[0], at[1] + hgt + 0.3, at[2]], "in": {"t": t0 + hgt * every + 3, "anim": "pop"}})
    return {"props": props, "events": events}


# ------------------------------------------------------------------ wave


def wave(v):
    """A tsunami wave: a stepped wall of see-through water (mod model sceneengine:wave) that rolls in along "dir", rises,
    curls its lip forward and crashes flat, throwing white spray; "debris" blocks tumble along its crest.
      {"type": "wave", "id": "w", "at": [0, 0, 20], "dir": [0, 0, -1], "width": 18, "height": 8, "t": 10, "ticks": 60,
       "distance": 16, "curl": 45, "crash": 58, "debris": {"blocks": ["oak_log", "oak_planks"], "n": 8}}"""
    rid, at, t0 = _pid(v["id"]), v["at"], int(v.get("t", 0))
    d = v.get("dir", [0, 0, -1])
    dn = math.sqrt(d[0] ** 2 + d[2] ** 2) or 1
    d = [d[0] / dn, 0, d[2] / dn]
    side = [-d[2], 0, d[0]]                     # across the wave
    width, H, ticks = float(v.get("width", 18)), float(v.get("height", 8)), int(v.get("ticks", 60))
    dist, rise = float(v.get("distance", 16)), int(v.get("rise", 20))
    t_curl, t_crash = int(v.get("curl", t0 + int(ticks * 0.7))), int(v.get("crash", t0 + ticks))
    layers, cw = int(v.get("layers", 6)), float(v.get("cell", 1.5))
    over = float(v.get("overhang", 2.5))        # how far the crest leans out past the foot
    back = float(v.get("depth", 5))             # how deep the body is behind the face
    rng = random.Random(v.get("seed", 4))
    nslice = max(1, int(round(width / cw)))
    item = {"item": "stone", "components": {"minecraft:item_model": "sceneengine:wave"}}
    rush = float(v.get("rush", 12))            # how far the water keeps going after the crash
    t_end = t_crash + int(v.get("spread", 22))
    axis = (side[0], 0, side[2])                # the lip turns forward around this
    props, events = [], []
    jit = [rng.uniform(-0.35, 0.35) for _ in range(nslice)]
    for si in range(nslice):
        u = (si - (nslice - 1) / 2) * cw
        for li in range(layers):
            frac = (li + 0.5) / layers
            keys = []
            prev = None
            for t in range(t0, t_end + 1):
                g = ease("out3", (t - t0) / rise)                  # grows as it comes
                hl = H * g / layers                                  # this layer's height
                travel = dist * min(1.0, (t - t0) / ticks)
                wob = 0.25 * math.sin(0.35 * t + si * 1.3 + li)      # the surface moves
                lean = over * frac ** 2 * g
                dep = back * (1 - 0.55 * frac) + 0.6
                y = li * hl
                q = I
                fwd = travel + lean + wob * 0.4
                if t >= t_curl:                                      # the crest hooks over: top layers shear forward, the top one drops in front
                    k = ease("in", (t - t_curl) / max(1, t_crash - t_curl))
                    top = max(0.0, (li - (layers - 3)) / 2.0)        # 0 below the top three layers
                    fwd += 2.2 * k * top
                    if li == layers - 1:
                        y -= 1.4 * k * hl
                if t >= t_crash:                                     # collapses into a flat rush of water that keeps going
                    k = ease("out3", (t - t_crash) / max(1, t_end - t_crash))
                    y *= 1 - 0.88 * k
                    hl *= 1 - 0.75 * k
                    fwd += rush * k * (0.75 + 0.25 * frac)
                hj = hl * (1 + jit[si] * 0.3)
                c = [at[0] + d[0] * (fwd - dep / 2) + side[0] * u, at[1] + y + hj / 2, at[2] + d[2] * (fwd - dep / 2) + side[2] * u]
                e = _unwrap(prev, euler_engine(q_mul(q, q_engine(0, math.degrees(math.atan2(d[0], d[2])), 0))))
                prev = e
                keys.append({"t": t - t0, "offset": _r([c[0] - at[0], c[1] - at[1] - hj / 2, c[2] - at[2]], 3),
                             "scale": _r([cw * 1.02, max(0.01, hj), max(0.3, dep)], 3), "rot": _r(e, 2)})
            props.append({"id": f"{rid}_{si}_{li}", **item, "at": list(at), "scale": keys[0]["scale"], "in": {"t": t0, "anim": "none"},
                          "keys": keys, "out": {"t": t_end + int(v.get("linger", 30)), "anim": "melt", "ticks": 12}})
    # spray off the crest, and a big burst at the crash
    spray = v.get("spray", "snow_block")
    bp = f"minecraft:block{{block_state:{{Name:\"minecraft:{spray}\"}}}}"
    for t in range(t0 + 6, t_crash + 1, 3):
        travel = dist * min(1.0, (t - t0) / ticks)
        g = ease("out3", (t - t0) / rise)
        c = [at[0] + d[0] * (travel + over * g), at[1] + H * g, at[2] + d[2] * (travel + over * g)]
        sx, sz = f"{abs(side[0]) * width / 3 + 0.3:.2f}", f"{abs(side[2]) * width / 3 + 0.3:.2f}"
        events.append({"t": t, "cmd": [f"particle {bp} ~{c[0]:.2f} ~{c[1]:.2f} ~{c[2]:.2f} {sx} 0.5 {sz} 0 160 force",
                                       f"particle minecraft:cloud ~{c[0]:.2f} ~{c[1]:.2f} ~{c[2]:.2f} {sx} 0.3 {sz} 0.02 12 force"]})
    c = [at[0] + d[0] * (dist + over + 1.5), at[1] + 1.5, at[2] + d[2] * (dist + over + 1.5)]
    events.append({"t": t_crash, "cmd": [f"particle {bp} ~{c[0]:.2f} ~{c[1]:.2f} ~{c[2]:.2f} {abs(side[0]) * width / 2.5 + 1:.2f} 1.5 {abs(side[2]) * width / 2.5 + 1:.2f} 0 900 force",
                                         f"particle minecraft:cloud ~{c[0]:.2f} ~{c[1]:.2f} ~{c[2]:.2f} {abs(side[0]) * width / 2.5 + 1:.2f} 1.2 {abs(side[2]) * width / 2.5 + 1:.2f} 0.05 80 force",
                                         f"particle minecraft:splash ~{c[0]:.2f} ~{c[1]:.2f} ~{c[2]:.2f} {width / 3:.2f} 1 {width / 3:.2f} 0 300 force",
                                         f"playsound minecraft:entity.generic.splash block @a ~{c[0]:.2f} ~{c[1]:.2f} ~{c[2]:.2f} 4 0.6",
                                         f"playsound minecraft:entity.player.splash.high_speed block @a ~{c[0]:.2f} ~{c[1]:.2f} ~{c[2]:.2f} 4 0.7"], "id": f"{rid}.crash"})
    events.append({"t": t0, "every": 10, "until": t_crash, "cmd": f"playsound minecraft:ambient.underwater.loop block @a ~{at[0]} ~{at[1] + 2} ~{at[2]} 8 0.6"})
    # debris riding the crest, tumbling
    deb = v.get("debris")
    if deb:
        blocks = deb.get("blocks", ["oak_log", "oak_planks"])
        for k in range(int(deb.get("n", 8))):
            b = blocks[k % len(blocks)]
            u = rng.uniform(-width / 2 + 1, width / 2 - 1)
            ax = (rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))
            sp = rng.uniform(8, 20)
            keys, prev = [], None
            mq = model_q(model_block(b)) or I
            for t in range(t0, t_crash + 8):
                travel = dist * min(1.0, (t - t0) / ticks)
                g = ease("out3", (t - t0) / rise)
                fwd = travel + over * g * 0.8 + rng.uniform(-0.05, 0.05)
                y = H * g * 0.92 + 0.4 * math.sin(0.3 * t + k)
                if t > t_crash:
                    y = max(0.5, y - 0.5 * (t - t_crash) ** 1.5)
                c = [at[0] + d[0] * fwd + side[0] * u, at[1] + y, at[2] + d[2] * fwd + side[2] * u]
                e = _unwrap(prev, euler_engine(q_mul(q_axis(ax, sp * (t - t0)), mq)))
                prev = e
                keys.append({"t": t - t0, "offset": _r([c[0] - at[0], c[1] - at[1], c[2] - at[2]], 3), "rot": _r(e, 2)})
            props.append({"id": f"{rid}_deb{k}", "block": model_block(b), "at": list(at), "size": float(deb.get("size", 0.9)),
                          "in": {"t": t0 + 4, "anim": "none"}, "keys": keys, "out": {"t": t_crash + 8, "anim": "pop"}})
    return {"props": props, "events": events}


KIT_TYPES = {"rig": rig, "score_bar": score_bar, "block_clock": block_clock, "slot_board": slot_board, "pole": pole, "wave": wave}
