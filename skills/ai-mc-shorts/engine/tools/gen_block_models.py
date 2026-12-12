#!/usr/bin/env python3
"""Dev tool (run once per Minecraft version): lets props show any block with its real 3D model.

Reads the block states of the Minecraft client jar that the build already downloaded, and writes into the mod's
resources:
  assets/sceneengine/items/<model>.json   an item definition per block model ("render this block model as an item")
  sceneengine/block_models.json           block -> its variants: [state, model, x rotation, y rotation]
These are only references to the game's own model names: no Mojang art or models are copied.
Usage: python3 tools/gen_block_models.py [path/to/minecraft-client.jar]
"""
import json
import os
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
mc = [l.split("=", 1)[1].strip() for l in open(ROOT / "gradle.properties") if l.startswith("minecraft_version")][0]
jar = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / f".gradle/caches/fabric-loom/{mc}/minecraft-client.jar"
items_dir = ROOT / "src/main/resources/assets/sceneengine/items"
items_dir.mkdir(parents=True, exist_ok=True)
index, models = {}, set()
with zipfile.ZipFile(jar) as z:
    for n in z.namelist():
        if not (n.startswith("assets/minecraft/blockstates/") and n.endswith(".json")):
            continue
        block = n.rsplit("/", 1)[1][:-5]
        d = json.loads(z.read(n))
        rows = []
        if "variants" in d:
            for state, v in d["variants"].items():
                v = v[0] if isinstance(v, list) else v
                rows.append([state, v["model"], v.get("x", 0), v.get("y", 0)])
        elif "multipart" in d:   # fences, walls, redstone...: the first part (usually the post)
            v = d["multipart"][0]["apply"]
            v = v[0] if isinstance(v, list) else v
            rows.append(["", v["model"], v.get("x", 0), v.get("y", 0)])
        for r in rows:
            r[1] = r[1].replace("minecraft:", "")
            models.add(r[1])
            r[1] = r[1].replace("/", "__")
        index[block] = rows
for m in models:
    (items_dir / (m.replace("/", "__") + ".json")).write_text(
        json.dumps({"model": {"type": "minecraft:model", "model": "minecraft:" + m}}))
out = ROOT / "src/main/resources/sceneengine/block_models.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(index, separators=(",", ":")))
print(f"{len(index)} blocks, {len(models)} models from {jar.name}")
