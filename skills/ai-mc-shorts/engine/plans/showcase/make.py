#!/usr/bin/env python3
"""Writes the showcase plans: the best visuals, each on real terrain with its own set, shaders and moving cameras.

  python3 plans/showcase/make.py         -> plans/showcase/sc_*.json
  python3 tools/scene.py run plans/showcase/sc_*.json

These are polished examples of what the library can look like, not a template: a real Short builds whatever its
line needs.
"""
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
NATURAL = {"type": "natural", "seed": "showcase"}
SHADERS = {"shaders": True}


def cam(name, keys, fov=60, frm=None, to=None):
    c = {"name": name, "keys": [{"t": k[0], "pos": k[1], "look": k[2], "fov": k[3] if len(k) > 3 else fov} for k in keys]}
    if frm is not None:
        c["from"] = frm
    if to is not None:
        c["to"] = to
    return c


def orbit(name, centre, radius, height, a0, a1, t0, t1, fov=60, look_y=None, step=10):
    keys = []
    for t in range(t0, t1 + 1, step):
        u = (t - t0) / (t1 - t0)
        a = math.radians(a0 + (a1 - a0) * u)
        keys.append((t, [round(centre[0] + radius * math.sin(a), 2), round(centre[1] + height, 2), round(centre[2] - radius * math.cos(a), 2)],
                     [centre[0], centre[1] if look_y is None else look_y, centre[2]]))
    return cam(name, keys, fov, t0, t1)


def write(plan):
    path = os.path.join(HERE, plan["name"] + ".json")
    with open(path, "w") as f:
        json.dump(plan, f, indent=1)
    print("wrote", path)


# The wheel's pointer: a 16x16 one-ended arrow (white shaft, red head) that replaces the spectral arrow's picture.
# Drawn here from text so the repo ships no picture files. Centre of the image = the wheel's hub; it points top-right.
POINTER = ["............aaa.", "..........aabbba", ".........abbbbca", "..........abbcca", ".........addcca.",
           "........addeaca.", ".......addea.a..", "......addea.....", "......adea......", ".......aa.......",
           *["." * 16] * 6]
POINTER_COLOURS = {"a": (45, 22, 12, 255), "b": (235, 45, 40, 255), "c": (170, 25, 25, 255), "d": (255, 255, 255, 255),
                   "e": (200, 200, 212, 255), ".": (0, 0, 0, 0)}


def write_pointer_png():
    import struct, zlib
    raw = b"".join(b"\0" + b"".join(bytes(POINTER_COLOURS[c]) for c in row) for row in POINTER)
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 8, 6, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    os.makedirs(os.path.join(HERE, "art"), exist_ok=True)
    with open(os.path.join(HERE, "art", "pointer.png"), "wb") as f:
        f.write(png)


# 1. Tower with a counter: emeralds drop one by one; the camera cranes up with the top of the stack.
def tower():
    n, every, t0 = 14, 5, 4
    ev = [{"after": f"tw_b{i}.landed", "cmd": [f"particle happy_villager ~ ~{i + 0.6} ~ 0.45 0.15 0.45 0 6 force"]} for i in range(n)]
    write({"name": "sc_tower", "length": 150, "stage": NATURAL,
           "player": {"pos": [-2.0, 0, 1.2], "face": [0, 6, 0]},
           "setup": ["gamerule mob_griefing false", "fill ~-2 ~-1 ~-2 ~2 ~-1 ~2 polished_andesite", "fill ~-1 ~-1 ~-1 ~1 ~-1 ~1 chiseled_stone_bricks"],
           "visuals": [{"type": "tower", "id": "tw", "at": [0, 0, 0], "block": "emerald_block", "n": n, "t": t0, "every": every,
                        "drop_height": 7, "sound": "block.amethyst_block.place",
                        "counter": {"from": 0, "to": 1728, "color": "green", "size": 1.1, "offset": [-1.7, -0.5, -1.0]}}],
           "events": ev,
           "cameras": [cam("crane", [(0, [2.6, 1.8, -6.4], [-0.9, 2.2, 0]), (40, [3.6, 4.5, -8.4], [-0.9, 4.5, 0]),
                                     (80, [5.6, 9.5, -12.6], [-0.9, 9.0, 0]), (150, [7.0, 11.0, -18.0], [-0.9, 9.8, 0])], 62)],
           "export": {**SHADERS, "timeOfDay": 1500}})


# 2. Balance scale: four gold blocks tip it left, then one netherite block slams it right.
def balance():
    write({"name": "sc_balance", "length": 150, "stage": NATURAL,
           "player": {"pos": [0, 0, -16], "face": [0, 1, 0]},
           "setup": ["gamerule mob_griefing false", "fill ~-4 ~-1 ~-2 ~4 ~-1 ~2 polished_blackstone_bricks",
                     "fill ~-3 ~-1 ~-1 ~3 ~-1 ~1 polished_blackstone"],
           "visuals": [{"type": "balance", "id": "sc", "at": [0, 0, 0], "beam": 6.0, "height": 5.0, "hang": 2.8, "pan": 2.0,
                        "beam_block": "stripped_dark_oak_wood", "pan_block": "polished_blackstone_slab", "hub_block": "gold_block",
                        "pillar": "polished_blackstone_wall", "until": 160,
                        "left": [{"item": "gold_block", "n": 4, "t": 4, "every": 4, "size": 0.75, "sound": "block.metal.place"}],
                        "right": [{"item": "netherite_block", "n": 1, "t": 34, "size": 1.25, "drop": 7, "sound": "block.anvil.land"}],
                        "tilt": [{"t": 8, "angle": -5}, {"t": 20, "angle": -10}, {"t": 41, "angle": 24, "ticks": 7}]}],
           "events": [{"after": "sc_right0_0.landed", "cmd": ["particle explosion ~-3 ~1.6 ~ 0.4 0.2 0.4 0 3 force",
                                                               "particle block{block_state:\"minecraft:netherite_block\"} ~-3 ~1.8 ~ 0.6 0.3 0.6 0 40 force"]}],
           "cameras": [cam("wide", [(0, [-1.5, 3.4, -9.5], [0, 3.4, 0]), (150, [2.2, 3.8, -8.4], [0, 3.2, 0])], 60),
                       ],
           "export": {**SHADERS, "timeOfDay": 11600}})


# 3. Molten pour: a lava cauldron tips over, the glowing stream fills a glass mould, it cools into real lava.
def pour():
    setup = ["gamerule mob_griefing false", "fill ~-4 ~-1 ~-4 ~4 ~-1 ~4 polished_blackstone_bricks",
             "fill ~-4 ~ ~3 ~4 ~3 ~3 deepslate_tiles", "fill ~-4 ~4 ~3 ~4 ~4 ~3 polished_blackstone_brick_slab",
             "setblock ~-3 ~ ~2 blast_furnace[facing=south,lit=true]", "setblock ~3 ~ ~2 smithing_table",
             "setblock ~-3 ~1 ~2 lantern[hanging=false]", "setblock ~3 ~1 ~2 lantern[hanging=false]",
             "setblock ~-2 ~ ~2 anvil[facing=east]", "setblock ~2 ~ ~2 campfire[lit=true]"]
    write({"name": "sc_pour", "length": 170, "stage": NATURAL,
           "player": {"pos": [0, 0, -14], "face": [0, 1, 0]},
           "setup": setup,
           "visuals": [{"type": "pour", "id": "p", "at": [0, 0, 0], "t": 6, "becomes": False, "fill_ticks": 80}],
           "cameras": [cam("push", [(0, [5.2, 4.3, -4.6], [0, 2.5, -0.8]), (170, [3.2, 3.0, -3.6], [0, 1.9, -0.3])], 58)],
           "export": {**SHADERS, "timeOfDay": 13200}})


# 4. X-ray cutaway: a slab of real ground in front of a dug-out trench; the stone vanishes layer by layer and the ores stay.
def xray():
    rnd = random.Random(11)
    x0, x1, z0, z1, ytop, ybot = -4, 4, -3, 4, -1, -16
    setup = ["gamerule mob_griefing false",
             f"fill ~{x0 - 3} ~{ybot - 1} ~-18 ~{x1 + 3} ~-1 ~{z0 - 1} air",                    # the trench we look from
             f"fill ~{x0 - 3} ~{ybot - 2} ~-18 ~{x1 + 3} ~{ybot - 2} ~{z0 - 1} gravel",
             f"fill ~{x0} ~{ytop} ~{z0} ~{x1} ~{ytop} ~{z1} grass_block",
             f"fill ~{x0} ~{ytop - 1} ~{z0} ~{x1} ~{ytop - 3} ~{z1} dirt",
             f"fill ~{x0} ~{ytop - 4} ~{z0} ~{x1} ~{ybot + 5} ~{z1} stone",
             f"fill ~{x0} ~{ybot + 4} ~{z0} ~{x1} ~{ybot} ~{z1} deepslate"]
    ores = [("coal_ore", -5, -10, 16), ("copper_ore", -6, -11, 8), ("iron_ore", -6, -12, 12), ("lapis_ore", -9, -12, 4),
            ("gold_ore", -9, -12, 4), ("deepslate_redstone_ore", -12, -16, 7), ("deepslate_iron_ore", -12, -16, 5),
            ("deepslate_diamond_ore", -14, -16, 5), ("deepslate_gold_ore", -12, -15, 3)]
    for blk, hi, lo, n in ores:
        for _ in range(n):
            x, y, z = rnd.randint(x0, x1), rnd.randint(lo, hi), rnd.randint(z0, z1)
            for dx, dy, dz in [(0, 0, 0)] + rnd.sample([(1, 0, 0), (0, 1, 0), (0, 0, 1), (-1, 0, 0)], rnd.randint(0, 2)):
                if x0 <= x + dx <= x1 and z0 <= z + dz <= z1:
                    setup.append(f"setblock ~{x + dx} ~{y + dy} ~{z + dz} {blk}")
    layers = ytop - ybot + 1
    ev = [{"t": 6 + k * 2, "cmd": [f"playsound minecraft:block.stone.break block @a ~ ~{ytop - k} ~ 4 {0.8 + 0.03 * k:.2f}"]} for k in range(layers)]
    write({"name": "sc_xray", "length": 90, "stage": NATURAL,
           "player": {"pos": [0, 0, 8], "face": [0, -6, 0]},
           "setup": setup,
           "visuals": [{"type": "xray", "id": "xr", "from": [x0, ytop, z0], "to": [x1, ybot, z1], "t": 6, "every": 2,
                        "remove": ["grass_block", "dirt", "stone", "deepslate"]}],
           "events": ev,
           "cameras": [cam("dive", [(0, [7.5, 3.5, -16.0], [0, -3, 0]), (38, [5.5, -2.0, -15.0], [0, -7, 0.5]),
                                    (90, [3.5, -6.0, -13.5], [0, -9, 0.5])], 66)],
           "export": {**SHADERS, "timeOfDay": 5000}})


# 5. Probability wheel: slices by odds on the ground, a golden pointer spins, clicks past the slices, stops on treasure.
def wheel():
    parts = [{"name": "FISH", "pct": 85, "block": "light_blue_concrete", "color": "aqua"},
             {"name": "JUNK", "pct": 10, "block": "brown_concrete", "color": "gold"},
             {"name": "TREASURE", "pct": 5, "block": "gold_block", "color": "yellow"}]
    R, t0, ticks, spins = 6, 2, 70, 3
    setup = ["gamerule mob_griefing false"]
    for i in range(-R - 1, R + 2):
        for j in range(-R - 1, R + 2):
            d = i * i + j * j
            if R * R < d <= (R + 1.2) ** 2:
                setup.append(f"setblock ~{i} ~-1 ~{j} polished_blackstone")
    # clicks: every time the pointer passes 30 degrees
    total = 360 * spins + (360 * (95 + 2.5) / 100)
    ev, last = [], 0
    for k in range(ticks + 1):
        a = total * (1 - (1 - k / ticks) ** 3)
        if int(a // 30) > last:
            last = int(a // 30)
            ev.append({"t": t0 + k, "cmd": f"playsound minecraft:block.note_block.hat block @a ~ ~ ~ 4 1.6"})
    ev.append({"t": t0 + ticks + 4, "cmd": ["playsound minecraft:entity.player.levelup block @a ~ ~ ~ 4 1",
                                            "particle totem_of_undying ~ ~1 ~ 1 1 1 0.4 60 force"]})
    write({"name": "sc_wheel", "length": 130, "stage": NATURAL,
           "player": {"pos": [0, 0, -16], "face": [0, 0, 0]},
           "setup": setup,
           "visuals": [{"type": "wheel", "id": "wh", "at": [0, 0, 0], "radius": R, "parts": parts, "result": "TREASURE",
                        "t": t0, "ticks": ticks, "spins": spins, "pointer": "spectral_arrow", "pointer_size": 9.0,
                        "result_at": [0, 1.0, R + 1.6]}],   # just past the gold slice
           "looks": {"textures": {"item/spectral_arrow": "art/pointer.png"}},
           "events": ev,
           "cameras": [cam("top", [(0, [0, 22, -7.5], [0, 0, 0.4]), (130, [2.0, 20.0, -7.0], [0, 0, 0.4])], 60)],
           "export": {**SHADERS, "timeOfDay": 4000}})


# 6. Gold rain: blocks pour out of the sky into a heap while a number counts up.
def rain():
    n, t0, ticks = 60, 2, 70
    steps = [[t0, "0"]] + [[t0 + int(ticks * i / n) + 10, f"{(i + 1) * 9:,}"] for i in range(n)]
    write({"name": "sc_rain", "length": 140, "stage": NATURAL,
           "player": {"pos": [4.2, 0, -2.0], "face": [0, 3, 0]},
           "setup": ["gamerule mob_griefing false"],
           "visuals": [{"type": "rain", "id": "rn", "at": [0, 0, 0], "block": "gold_block", "n": n, "radius": 2, "height": 16,
                        "t": t0, "ticks": ticks},
                       {"type": "counter", "id": "rc", "at": [1.0, 4.4, -2.6], "steps": steps, "color": "yellow", "size": 1.4}],
           "cameras": [cam("low", [(0, [2.5, 0.6, -7.0], [0, 4, 0]), (70, [3.5, 2.0, -9.5], [0, 3, 0]), (140, [5.0, 4.0, -12.5], [0, 3, 0])], 66)],
           "export": {**SHADERS, "timeOfDay": 2500}})


# 7. Light-level heatmap: a torch at dusk, the floor paints itself ring by ring; a zombie waits where it's dark.
def heatmap():
    R = 12
    write({"name": "sc_heatmap", "length": 150, "stage": NATURAL,
           "player": {"pos": [-1.0, 0, 1.6], "face": [0, 0, 0]},
           "setup": ["gamerule mob_griefing false", "time set 18000", "setblock ~ ~ ~ torch",
                     f"summon zombie ~ ~ ~{R + 1} {{NoAI:1b,PersistenceRequired:1b,Silent:1b,Rotation:[180f,0f]}}"],
           "visuals": [{"type": "heatmap", "id": "hm", "at": [0, 0, 0], "radius": R, "t": 4, "every": 3,
                        "colors": ["yellow_concrete", "orange_concrete", "red_concrete", "magenta_concrete", "purple_concrete", "blue_concrete"]},
                       {"type": "counter", "id": "lv", "at": [0, 2.7, 0], "color": "yellow", "size": 0.9,
                        "steps": [[4 + 3 * d, f"LIGHT {14 - d}"] for d in range(0, R + 1)]}],
           "events": [{"t": 4 + 3 * d, "cmd": f"playsound minecraft:block.note_block.pling block @a ~ ~ ~ 4 {2.0 - d * 0.1:.2f}"} for d in range(0, R + 1, 2)],
           "cameras": [cam("rise", [(0, [2.6, 3.2, -7.0], [0, 1.6, 0]), (40, [2.5, 8.0, -9.5], [0, 0.5, 0]), (150, [0.5, 26.0, -11.0], [0, 0, 1.5])], 64)],
           "export": {**SHADERS, "timeOfDay": 12900}})


# 8. Ring roll: sixteen zombies, one in a gold helmet; a wave goes round and only that one is left.
def ring():
    # a tight ring of 48 zombies; a death wave sweeps all the way round in 1.2 s with sword sweeps, seen from above
    n, r, t_kill, per_tick = 48, 6.0, 44, 2
    setup = ["gamerule mob_griefing false", "time set 18000",
             "fill ~-9 ~-1 ~-9 ~9 ~-1 ~9 coarse_dirt", "fill ~-1 ~-1 ~-1 ~1 ~-1 ~1 chiseled_stone_bricks"]
    pos = []
    for i in range(n):
        a = 2 * math.pi * i / n
        x, z = r * math.sin(a), r * math.cos(a)
        pos.append((x, z))
        rot = (math.degrees(math.atan2(x, -z)) + 360) % 360
        extra = ',equipment:{head:{id:"minecraft:golden_helmet",count:1}}' if i == 0 else ""
        setup.append(f"summon zombie ~{x:.2f} ~ ~{z:.2f} {{NoAI:1b,PersistenceRequired:1b,Silent:1b,Rotation:[{rot:.0f}f,0f],"
                     f"Tags:[\"rg\",\"rg_{i}\"]{extra}}}")
    ev = []
    for k, i in enumerate(range(1, n)):          # everyone but the one in the golden helmet
        t = t_kill + k // per_tick
        x, z = pos[i]
        cmd = [f"damage @e[tag=rg_{i},limit=1] 1000 minecraft:generic",
               f"particle sweep_attack ~{x:.2f} ~1.1 ~{z:.2f} 0 0 0 0 1 force"]
        if k % per_tick == 0:
            cmd.append(f"playsound minecraft:entity.player.attack.sweep player @a ~{x:.2f} ~1 ~{z:.2f} 3 {0.9 + 0.012 * k:.2f}")
        if k % 6 == 0:
            cmd.append(f"playsound minecraft:entity.zombie.death hostile @a ~{x:.2f} ~1 ~{z:.2f} 2 {0.9 + 0.01 * k:.2f}")
        ev.append({"t": t, "cmd": cmd})
    t_end = t_kill + (n - 1) // per_tick
    ev.append({"t": t_end + 8, "cmd": ["playsound minecraft:entity.player.levelup block @a ~ ~ ~ 4 1",
                                       f"particle totem_of_undying ~ ~1 ~{r} 0.4 0.8 0.4 0.3 40 force"]})
    ev.append({"t": t_kill, "every": 1, "until": 130, "cmd": "kill @e[type=item]"})
    # camera: starts low among the zombies, rises to look straight down and turns slowly (the ring spins on screen),
    # then dives to the survivor
    keys = [{"t": 0, "pos": [0.0, 2.2, -2.5], "look": [0.0, 1.6, 6.0], "fov": 70},
            {"t": 8, "pos": [0.0, 3.6, -3.4], "look": [0.0, 1.4, 6.0], "fov": 70},
            {"t": 26, "pos": [0.0, 15.0, -6.0], "look": [0.0, 0.0, 0.5], "fov": 70}]
    for k in range(1, 6):
        t = 26 + k * 12
        a = math.radians(180 + 18 * k)
        keys.append({"t": t, "pos": [round(6.0 * math.sin(a) * (1 - 0.08 * k), 2), round(15.0 + 1.0 * k, 2), round(6.0 * math.cos(a) * (1 - 0.08 * k), 2)],
                     "look": [0.0, 0.0, 0.5], "fov": 70})
    keys.append({"t": 116, "pos": [0.0, 3.3, 1.6], "look": [0.0, 1.3, 6.0], "fov": 55})
    keys.append({"t": 130, "pos": [0.0, 3.0, 2.3], "look": [0.0, 1.4, 6.0], "fov": 52})   # settles centred on the survivor
    write({"name": "sc_ring", "length": 130, "stage": NATURAL,
           "player": {"pos": [0, 0, -16], "face": [0, 1, 0]},
           "setup": setup, "events": ev,
           "cameras": [{"name": "orbit", "keys": keys}],
           "export": {**SHADERS, "timeOfDay": 5500}})


# 10. Dice row: four real dice tumble in one after another and land in a row, each ticked or crossed; the odds climb above.
def dice():
    setup = ["gamerule mob_griefing false", "fill ~-6 ~-1 ~-5 ~6 ~-1 ~4 polished_andesite",
             "fill ~-5 ~-1 ~-1 ~5 ~-1 ~1 smooth_stone"]
    for x in (-6, 6):
        setup += [f"setblock ~{x} ~ ~3 polished_blackstone_wall", f"setblock ~{x} ~1 ~3 lantern"]
    write({"name": "sc_dice", "length": 100, "stage": NATURAL,
           "player": {"pos": [0, 0, -16], "face": [0, 1, 0]},
           "setup": setup,
           "visuals": [{"type": "dice_row", "id": "dr", "at": [0, 0, 0], "t": 4, "every": 12, "toward": [0, 0, 2.6], "gap": 1.1,
                        "rolls": [{"top": 5, "ok": True}, {"top": 1, "ok": True}, {"top": 6, "ok": True}, {"top": 2, "ok": False}],
                        "counter_y": 3.0}],
           "cameras": [cam("high", [(0, [0, 7.4, -6.4], [0, 0.6, 0.2]), (100, [0, 6.2, -5.2], [0, 0.8, 0.2])], 70)],
           "export": {**SHADERS, "timeOfDay": 6000}})


# 11. Head swap: the camera pushes in while the head flicks through mob heads, slowing like a slot machine.
def heads():
    write({"name": "sc_heads", "length": 84, "stage": NATURAL,
           "player": {"pos": [0, 0, 0], "face": [0, 1.6, -6]},
           "setup": ["gamerule mob_griefing false"],
           "visuals": [{"type": "head_swap", "id": "hs", "t": 2, "n": 16, "every": 2, "final": "wither_skeleton_skull"}],
           "cameras": [cam("push", [(0, [0.6, 1.9, -8.5], [0, 1.4, 0]), (56, [0.15, 1.8, -2.0], [0, 1.62, 0]),
                                    (84, [0.1, 1.78, -1.7], [0, 1.64, 0])], 55)],
           "export": {**SHADERS, "timeOfDay": 3000}})


# 12. Number trail: from a die on the ground, a chain of zeros shoots up into the dusk sky; the camera chases the tip.
def trail():
    sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
    import visuals
    tv = {"type": "number_trail", "id": "nt", "at": [0, 0, 0], "t": 4, "n": 44, "per_tick": 0.9, "ease": 0.55, "height": 100,
          "radius": 5, "turns": 0.7, "size": 1.8, "text": "1" + "0" * 43, "color": "white"}
    t0, n, per = tv["t"], tv["n"], tv["per_tick"]
    end = t0 + int((n - 1) / per)
    keys = [{"t": 0, "pos": [2.4, 0.9, -7.0], "look": [0, 2.2, 0], "fov": 64}]
    for t in range(t0 + 4, end + 1, 3):     # chase: just behind and below the tip, looking at it
        u = visuals.trail_tip(tv, t)
        tip, behind = visuals.trail_point(tv, u), visuals.trail_point(tv, max(0.0, u - 0.15))
        keys.append({"t": t, "pos": [round(behind[0] + 2.4, 2), round(max(1.0, behind[1] - 1.5), 2), round(behind[2] - 7.5, 2)],
                     "look": [round(c, 2) for c in tip], "fov": 66})
    top = visuals.trail_point(tv, 1.0)
    keys.append({"t": end + 26, "pos": [round(top[0] + 4.0, 2), round(top[1] - 14.0, 2), round(top[2] - 16.0, 2)],
                 "look": [round(c, 2) for c in top], "fov": 70})
    comp = {"minecraft:profile": {"texture": "sceneengine:entity/die"}}
    write({"name": "sc_trail", "length": end + 26, "stage": NATURAL,
           "player": {"pos": [-2.2, 0, 0.6], "face": [0, 1, -5]},
           "setup": ["gamerule mob_griefing false"],
           "props": [{"id": "die", "item": "player_head", "components": comp, "size": 1.6, "pivot": [0, 0.4, 0], "at": [0, 0, 0],
                      "rot": [0, 20, 0], "in": {"t": 0, "anim": "none"}}],
           "visuals": [tv],
           "cameras": [{"name": "chase", "keys": keys}],
           "export": {**SHADERS, "timeOfDay": 12500}})


# 13. Dice pile: 140 dice rain onto a heap beside the player while the roll counter races to a million.
def pile():
    steps = [[2 + 3 * k, f"{round(10 ** (6 * k / 23)):,}"] for k in range(24)]
    write({"name": "sc_pile", "length": 110, "stage": NATURAL,
           "player": {"pos": [-2.8, 0, 0.4], "face": [0, 1.5, -6]},
           "setup": ["gamerule mob_griefing false", "fill ~-4 ~-1 ~-3 ~4 ~-1 ~3 smooth_stone"],
           "visuals": [{"type": "dice_pile", "id": "dp", "at": [0.6, 0, 0.4], "n": 140, "radius": 2.3, "size": 0.6, "t": 2, "ticks": 72,
                        "height": 8},
                       {"type": "counter", "id": "rolls", "at": [-0.15, 4.2, 0.2], "steps": steps, "color": "green", "size": 0.62}],
           "cameras": [cam("push", [(0, [3.2, 2.8, -8.8], [0, 1.6, 0.4]), (110, [2.2, 2.3, -6.4], [-0.3, 1.7, 0.4])], 62)],
           "export": {**SHADERS, "timeOfDay": 4000}})


# 14. Camera moves: one set, every drone-style move from tools/moves.py filmed on it (a camera each).
def moves():
    S = [0, 1.2, 0]
    setup = ["gamerule mob_griefing false", "fill ~-12 ~ ~-24 ~12 ~14 ~12 air", "fill ~-12 ~-1 ~-24 ~12 ~-1 ~12 grass_block",
             "fill ~-2 ~-1 ~-2 ~2 ~-1 ~2 chiseled_stone_bricks", "setblock ~2 ~ ~1 campfire[lit=true]",
             "setblock ~-2 ~ ~1 lantern", "setblock ~2 ~ ~-2 lantern",
             # the arch to fly through (gap x -1..1, y 0..3)
             "fill ~-2 ~ ~-9 ~-2 ~3 ~-9 stone_bricks", "fill ~2 ~ ~-9 ~2 ~3 ~-9 stone_bricks", "fill ~-2 ~4 ~-9 ~2 ~4 ~-9 stone_brick_slab",
             "setblock ~-2 ~4 ~-9 stone_bricks", "setblock ~2 ~4 ~-9 stone_bricks",
             # the wall to rise over (east side)
             "fill ~5 ~ ~-3 ~5 ~2 ~3 mossy_stone_bricks", "fill ~5 ~3 ~-3 ~5 ~3 ~3 mossy_stone_brick_wall"]
    shots = [("pull_up", {"heading": -25, "dist": 5, "rise": 14}),
             ("over_reveal", {"heading": -90, "dist": 11, "rise": 5}),
             ("dronie", {"heading": 25, "dist": [2.2, 18], "rise": 10}),
             ("fly_through", {"gap": [0, 1.8, -9], "before": 12, "after": 4.5}),
             ("warp", {"heading": 40, "dist": [28, 3.5]}),
             ("orbit", {"turn": [-60, 60], "dist": 7, "height": 1.5, "bank": 10}),
             ("spiral", {"turn": [120, 390], "dist": [6, 13], "height": [3.5, 17]}),
             ("fly_by", {"heading": 0}),
             ("top_down", {"height": [8, 26], "spin": 120}),
             ("dolly_zoom", {"heading": -20, "dist": [3, 8], "fov": 75}),
             ("swoop", {"heading": 60}),
             ("slide", {"heading": 0, "width": 8, "dist": 6}),
             ("push_in", {"heading": 45, "roll": [0, 360], "dist": [12, 3]})]
    cams = [dict({"name": m if m != "push_in" else "barrel_roll", "move": m, "subject": S, "from": 0, "to": 100}, **o) for m, o in shots]
    write({"name": "sc_moves", "length": 100, "stage": NATURAL,
           "player": {"pos": [0, 0, 0], "face": [0, 1.6, -6]},
           "setup": setup,
           "cameras": cams,
           "export": {**SHADERS, "timeOfDay": 1200}})


# 9. Museum showcase: a red carpet up to a glass case on a gold stand, the item spinning inside, lanterns either side.
def showcase():
    setup = ["gamerule mob_griefing false", "fill ~-3 ~-1 ~-7 ~3 ~-1 ~2 polished_deepslate", "fill ~ ~-1 ~-7 ~ ~-1 ~-1 red_wool"]
    for z in (-6, -3):
        for x in (-2, 2):
            setup += [f"setblock ~{x} ~ ~{z} polished_blackstone_wall", f"setblock ~{x} ~1 ~{z} lantern"]
    setup += ["setblock ~1 ~1 ~-1 light[level=15]", "setblock ~-1 ~2 ~-1 light[level=12]"]
    write({"name": "sc_showcase", "length": 140, "stage": NATURAL,
           "player": {"pos": [0, 0, -18], "face": [0, 1, 0]},
           "setup": setup,
           "visuals": [{"type": "showcase", "id": "sh", "at": [0, 0, 0], "item": "netherite_sword", "glint": True, "t": 6, "ticks": 134, "size": 1.0}],
           "events": [{"t": 6, "cmd": "playsound minecraft:block.beacon.activate block @a ~ ~1 ~-3 4 1.2"}] +
                     [{"t": 14 + 13 * k, "cmd": f"playsound minecraft:block.amethyst_block.chime block @a ~ ~1.5 ~-3 4 {(0.9, 1.2, 1.0, 1.35, 1.1)[k % 5]}"}
                      for k in range(9)],
           "cameras": [cam("dolly", [(0, [0, 1.3, -7.5], [0, 1.6, 0]), (140, [0.5, 1.8, -1.7], [0, 1.65, 0])], 58)],
           "export": {**SHADERS, "timeOfDay": 12600}})


write_pointer_png()
for f in (tower, balance, pour, xray, wheel, rain, heatmap, ring, showcase, dice, heads, trail, pile, moves):
    f()
