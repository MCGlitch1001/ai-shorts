#!/usr/bin/env python3
"""Test sets for tools/kit.py (block props after the @enclippych study). Writes kit_rig.json, kit_props.json and kit_wave.json.
Run:  python3 plans/kit/make.py && python3 tools/scene.py run plans/kit/kit_rig.json --wait-lock 60"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPORT = {"width": 720, "height": 1280, "fps": 30}
HOUSE = "village/plains/houses/plains_small_house_1"   # 7 x 7 x 7, 153 blocks


def cam(name, pos, look, fov=60):
    return {"name": name, "pos": pos, "look": look, "fov": fov}


rig = {
    "name": "kit_rig", "length": 110, "player": {"pos": [0, 0, -40], "face": [0, 0, 0]},
    "setup": ["gamerule mob_griefing false"],
    "visuals": [
        # A: shakes, drops half a block in one frame, holds, then tips over and sinks (the house in the mud)
        {"type": "rig", "id": "tip", "structure": HOUSE, "at": [-20, 0, 0], "t": 18,
         "moves": [{"type": "wobble", "part": "all", "dir": [1, 0, 0], "amp": 2, "cycles": 2, "t": 22, "ticks": 18},
                   {"type": "move", "part": "all", "by": [0, -0.5, 0], "t": 44, "ticks": 1, "ease": "linear"},
                   {"type": "tip", "part": "all", "dir": [1, 0, 0], "angle": 40, "by": [0, -1.0, 0], "t": 53, "ticks": 20, "ease": "in"}]},
        # B: one shudder, then the house splits down the middle, both halves leaning out
        {"type": "rig", "id": "split", "structure": HOUSE, "at": [0, 0, 0], "t": 18,
         "parts": {"left": {"x": [0, 3]}, "right": {"x": [4, 6]}},
         "moves": [{"type": "wobble", "part": "all", "dir": [1, 0, 0], "amp": 1.5, "cycles": 2, "t": 22, "ticks": 14},
                   {"type": "tip", "part": "left", "dir": [-1, 0, 0], "angle": 14, "t": 40, "ticks": 7, "ease": "out"},
                   {"type": "tip", "part": "right", "dir": [1, 0, 0], "angle": 14, "t": 40, "ticks": 7, "ease": "out"}]},
        # C: a log frame under a roof sways once, then racks flat like a parallelogram, the roof staying level
        {"type": "rig", "id": "fold", "at": [20, 0, 0], "t": 18,
         "fill": [[[x, 0, z], [x, 3, z], "oak_log"] for x in (0, 3, 6) for z in (0, 6)] +
                 [[[0, 4, 0], [6, 4, 6], "oak_planks"], [[1, 5, 1], [5, 5, 5], "oak_planks"], [[2, 6, 2], [4, 6, 4], "spruce_planks"]],
         "parts": {"roof": {"y": [4, 99]}},
         "moves": [{"type": "fold", "part": "rest", "top": "roof", "dir": [1, 0, 0], "angle": 9, "t": 22, "ticks": 6, "ease": "out"},
                   {"type": "fold", "part": "rest", "top": "roof", "dir": [1, 0, 0], "angle": -9, "t": 28, "ticks": 8, "ease": "inout"},
                   {"type": "fold", "part": "rest", "top": "roof", "dir": [1, 0, 0], "angle": 60, "t": 44, "ticks": 12, "ease": "in"}]},
        # D: a stone wall cracks, then bursts toward the camera
        {"type": "rig", "id": "wall", "at": [36, 0, 0], "t": 39,
         "fill": [[[0, 0, 0], [8, 4, 0], "stone_bricks"], [[2, 1, 0], [3, 2, 0], "cracked_stone_bricks"], [[6, 3, 0], [6, 3, 0], "mossy_stone_bricks"]],
         "moves": [{"type": "scatter", "part": "all", "from": [4.5, 1.5, 4], "power": 0.55, "up": 0.3, "spin": 20, "floor": 0,
                    "seed": 2, "vanish": 30, "t": 40, "ticks": 1}]},
    ],
    "events": [{"t": 18 + k * 2, "cmd": f"!crack {36 + x} {y} 0 {min(9, 2 + k)}"} for k, (x, y) in
               enumerate([(4, 2), (4, 1), (5, 2), (3, 2), (4, 3), (5, 1), (3, 1), (4, 0), (6, 2), (2, 2)])],
    "cameras": [cam("tip", [-13.5, 4.5, -12], [-16, 2.5, 3]), cam("split", [3, 4.2, -11], [3, 3.2, 3]),
                cam("fold", [24.5, 3.6, -11], [25.5, 2.5, 3]), cam("wall", [40.5, 2.2, -9], [40.5, 2.0, 0])],
    "export": EXPORT,
}

props = {
    "name": "kit_props", "length": 150, "player": {"pos": [0, 0, 40], "face": [0, 0, 0]},
    "setup": ["gamerule mob_griefing false", "gamerule random_tick_speed 0",
              "fill ~53 ~-1 ~-3 ~61 ~-1 ~5 farmland[moisture=7]", "fill ~53 ~0 ~-3 ~61 ~0 ~5 wheat[age=2]"],
    "visuals": [
        {"type": "score_bar", "id": "bar", "at": [0, 0, 0], "block": "gold_block", "steps": [[10, 4], [24, 6.25], [38, 7.75], [52, 10]],
         "cut": {"t": 80, "to": 5, "block": "redstone_block", "dir": [1, 0, 0]}},
        {"type": "block_clock", "id": "clk", "at": [14, 4, 0], "facing": "south", "t": 10, "spin": [{"t": 30, "ticks": 70, "turns": 3}]},
        {"type": "slot_board", "id": "cap", "at": [28, 1, 0], "facing": "south", "rows": 7, "cols": 10, "t": 8,
         "steps": [[30, 22], [48, 48], [66, 68], [84, 70]]},
        {"type": "pole", "id": "pole", "at": [42, 0, 0], "height": 14, "t": 10, "every": 2, "label": "14"},
        {"type": "rig", "id": "soil", "at": [56, 0, 0], "t": 20,
         "fill": [[[0, -2, 0], [2, -2, 2], "dirt"], [[0, -1, 0], [2, -1, 2], "farmland[moisture=7]"], [[0, 0, 0], [2, 0, 2], "wheat[age=2]"]],
         "moves": [{"type": "move", "part": "all", "by": [0, 2.4, -1.8], "t": 30, "ticks": 6, "ease": "out3"},
                   {"type": "move", "part": "all", "by": [0, -2.4, 1.8], "t": 80, "ticks": 6, "ease": "in"}],
         "settle": {"t": 88}},
    ],
    "cameras": [cam("bar", [3.5, 6.5, 16], [1.5, 5.6, 0]), cam("clock", [14, 4, 8.5], [14, 4, 0], 50),
                cam("board", [28, 3.6, 15], [28, 3.3, 0], 50), cam("pole", [45, 7.5, 16], [42, 7.5, 0]),
                cam("soil", [57, 8.0, 7.5], [57, 0.3, 0.5], 55)],
    "export": EXPORT,
}

wave = {
    "name": "kit_wave", "length": 110, "player": {"pos": [30, 0, -30], "face": [0, 0, 0]},
    "setup": ["gamerule mob_griefing false", "fill ~-12 ~-1 ~6 ~12 ~-1 ~40 sand"],
    "visuals": [
        {"type": "wave", "id": "w", "at": [0, 0, 30], "dir": [0, 0, -1], "width": 21, "height": 9, "t": 5, "ticks": 60,
         "distance": 24, "curl": 50, "crash": 66, "debris": {"blocks": ["oak_log", "oak_planks", "spruce_log"], "n": 9}},
        {"type": "rig", "id": "logwall", "at": [-6, 0, 0], "t": 64,
         "fill": [[[0, 0, 0], [12, 3, 0], "oak_planks"]] + [[[x, 0, 0], [x, 3, 0], "oak_log"] for x in (0, 4, 8, 12)],
         "moves": [{"type": "scatter", "part": "all", "from": [6.5, 1.0, 3], "power": 0.7, "up": 0.35, "spin": 22, "floor": 0,
                    "seed": 5, "vanish": 25, "t": 66, "ticks": 1}]},
    ],
    "cameras": [cam("front", [5, 2.6, -11], [0, 4.5, 14], 62), cam("side", [-22, 6, 6], [0, 4, 8], 55)],
    "export": EXPORT,
}

for plan in (rig, props, wave):
    (HERE / f"{plan['name']}.json").write_text(json.dumps(plan, indent=1))
    print("wrote", plan["name"])
