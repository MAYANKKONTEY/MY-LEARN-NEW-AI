#!/usr/bin/env python3
"""Replay the datapack's commands into a voxel grid and export the visible
surface as compact JSON for the 3D preview page (preview/index.html)."""
import base64
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ops_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "dist", "ops.json")
out_path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "voxels.js")

X0, X1 = -104, 104
Y0, Y1 = -3, 170
Z0, Z1 = -144, 70
NX, NY, NZ = X1 - X0 + 1, Y1 - Y0 + 1, Z1 - Z0 + 1

COLORS = {
    "air": None, "light": None,
    "stone": "#7d7d7d", "grass_block": "#5f9f3a", "gray_concrete": "#3b3f44",
    "yellow_concrete": "#f1af15", "white_concrete": "#e9ecec", "smooth_stone": "#a3a3a3",
    "smooth_quartz": "#ece6df", "orange_terracotta": "#a2552a", "orange_concrete": "#e8762c",
    "quartz_pillar": "#ebe5de", "stone_bricks": "#7a7a7a", "water": "#3f6fd8",
    "sea_lantern": "#d8ebe6", "andesite_wall": "#888888", "oak_log": "#6b5233",
    "oak_leaves": "#3f7f22", "birch_log": "#d8d4c8", "birch_leaves": "#6b9a3f",
    "spruce_log": "#3d2a17", "spruce_leaves": "#2f4f2f", "polished_andesite": "#868a8a",
    "oak_stairs": "#a2834f", "glass": "#cfe8f0", "gray_stained_glass": "#4c4c4c",
    "light_blue_stained_glass": "#6b98c9", "cyan_stained_glass": "#4c7f99",
    "black_stained_glass": "#1d1d21", "light_gray_stained_glass": "#999999",
    "blue_stained_glass": "#334cb2", "orange_stained_glass": "#d87f33",
    "black_concrete": "#08090d", "cyan_concrete": "#157788", "blue_concrete": "#2c2e8f",
    "light_gray_concrete": "#7d7d73", "iron_block": "#dcdcdc", "iron_bars": "#8a8a8a",
    "lightning_rod": "#c06a4a", "shroomlight": "#f09a4a", "beacon": "#7fe8e8",
    "end_rod": "#f2ecdf", "lantern": "#e8b04a", "azalea_leaves": "#5a7a2c",
    "flowering_azalea_leaves": "#9a6aa0", "iron_trapdoor": "#cfcfcf",
    "bricks": "#966253", "terracotta": "#985e44", "white_terracotta": "#d1b2a1",
    "glowstone": "#f4d27a", "glass_pane": "#cfe8f0", "smooth_stone_slab": "#a3a3a3",
    "oak_door": "#8a6a3a", "spruce_fence": "#5a4126", "spruce_planks": "#73553a",
    "spruce_slab": "#73553a", "light_blue_concrete": "#3aafd9", "red_wool": "#a12722",
    "white_wool": "#e9ecec", "lime_wool": "#70b919", "red_concrete": "#8e2121",
    "sand": "#dbcfa3", "dirt_path": "#94793f", "lily_pad": "#208030",
    "green_concrete": "#495b24", "stone_brick_stairs": "#7a7a7a",
    "red_nether_brick_stairs": "#451013", "lime_concrete": "#5ea918",
    "andesite": "#888888", "coarse_dirt": "#77553b", "gravel": "#837f7e",
    "black_concrete_powder": "#191a1f",
}
FLOWER = {"poppy", "dandelion", "oxeye_daisy", "cornflower", "azure_bluet", "allium",
          "blue_orchid", "red_tulip", "orange_tulip"}
TRANSPARENT = {"glass", "gray_stained_glass", "light_blue_stained_glass", "cyan_stained_glass",
               "black_stained_glass", "light_gray_stained_glass", "blue_stained_glass",
               "orange_stained_glass", "glass_pane", "water", "white_stained_glass"}
GLOW = {"sea_lantern", "glowstone", "shroomlight", "beacon", "end_rod", "lantern",
        "orange_stained_glass"}
COLORS["white_stained_glass"] = "#f0f0f0"
for f in FLOWER:
    COLORS[f] = "#d04040" if f in ("poppy", "red_tulip") else "#e8d040"

names = ["air"]
index = {"air": 0}


def bid(block):
    name = block.split("[")[0].replace("minecraft:", "")
    if name not in index:
        index[name] = len(names)
        names.append(name)
    return index[name]


grid = np.zeros((NX, NY, NZ), dtype=np.uint8)
# surrounding natural ground (flat) for context
grid[:, 0:3, :] = bid("grass_block")

data = json.load(open(ops_path))
for op in data["ops"]:
    b = bid(op["block"])
    if op["kind"] == "fill":
        x1, y1, z1, x2, y2, z2 = op["box"]
        sl = (slice(x1 - X0, x2 - X0 + 1), slice(y1 - Y0, y2 - Y0 + 1), slice(z1 - Z0, z2 - Z0 + 1))
        if op["mode"] == "keep":
            region = grid[sl]
            region[region == 0] = b
        else:
            grid[sl] = b
    else:
        x, y, z = op["pos"]
        grid[x - X0, y - Y0, z - Z0] = b

skip = np.array([COLORS.get(n, "#ff00ff") is None for n in names])
trans = np.array([n in TRANSPARENT or n in FLOWER for n in names])
solid = ~skip[grid] & ~trans[grid]
# a voxel is visible if any 6-neighbour is not solid
pad = np.pad(solid, 1, constant_values=False)
hidden = (pad[2:, 1:-1, 1:-1] & pad[:-2, 1:-1, 1:-1] & pad[1:-1, 2:, 1:-1] &
          pad[1:-1, :-2, 1:-1] & pad[1:-1, 1:-1, 2:] & pad[1:-1, 1:-1, :-2])
visible = (grid != 0) & ~skip[grid] & ~(hidden & solid)
xs, ys, zs = np.nonzero(visible)
ids = grid[xs, ys, zs]
order = np.argsort(trans[ids], kind="stable")      # opaque first, then glass/water
xs, ys, zs, ids = xs[order], ys[order], zs[order], ids[order]
n_opaque = int((~trans[ids]).sum())
pos = np.stack([xs + X0, ys + Y0, zs + Z0], axis=1).astype(np.int16).ravel()
print("visible voxels:", len(ids), "opaque:", n_opaque)
palette = [COLORS.get(n, "#ff00ff") or "#000000" for n in names]
glow = [1 if n in GLOW else 0 for n in names]
THIN = {"spruce_fence", "andesite_wall", "iron_bars", "end_rod", "lightning_rod"}
thin = [1 if n in THIN else 0 for n in names]
with open(out_path, "w") as f:
    f.write("window.VOX=" + json.dumps({
        "pos": base64.b64encode(pos.tobytes()).decode(),
        "ids": base64.b64encode(ids.astype(np.uint8).tobytes()).decode(),
        "nOpaque": n_opaque, "palette": palette, "glow": glow, "thin": thin, "names": names,
        "views": data["views"],
    }) + ";\n")
# random spot checks for server tests: blocks the datapack placed inside its footprint
import random as _r
rng = _r.Random(7)
cand = np.argwhere((grid != 0) & ~skip[grid])
checks = []
while len(checks) < 120:
    gx, gy, gz = cand[rng.randrange(len(cand))]
    x, y, z = gx + X0, gy + Y0, gz + Z0
    inside = (-67 <= x <= 67 and -67 <= z <= 67) or (-100 <= x <= 100 and -140 <= z <= -68)
    if not inside or y < -3 or (x <= -90 and -15 <= z <= -5):
        continue
    nm = names[grid[gx, gy, gz]]
    checks.append("~%d ~%d ~%d %s" % (x, y, z, "#minecraft:dirt" if nm == "grass_block" else nm))
open(os.path.join(HERE, "checks.txt"), "w").write("\n".join(checks) + "\n")
print("wrote", out_path, os.path.getsize(out_path) // 1024, "KB")
