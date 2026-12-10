#!/usr/bin/env python3
"""Generate the "Claude Code City" Minecraft Java datapack.

Everything is built relative to where the player stands when they run
/function claudecity:build. The build is split into small steps that run a
few ticks apart so the game does not freeze.

Usage: python3 generate.py [--debug] [--out DIR]
"""
import argparse
import json
import math
import os
import random
import zipfile

NS = "claudecity"
LIMIT = 32768          # vanilla /fill limit per command
STEP_BLOCKS = 260_000  # blocks touched per build step
STEP_CMDS = 320        # commands per build step
STEP_DELAY = "8t"      # delay between build steps

# ---------------------------------------------------------------- layout
N = 4                  # 4x4 grid of city blocks
CELL = 32
ROAD = 7
HALF = (N * CELL + ROAD) // 2      # 67 -> city spans -67..67 on x and z
HILL_X = 100                       # hill spans -100..100 on x
HILL_Z1, HILL_Z2 = -140, -HALF - 1 # hill spans -140..-68 on z
SIGN_Z = -86                       # z of the CLAUDE CODE letters
FORCE = (-HILL_X, HILL_Z1, HILL_X, HALF)  # forceload box x1 z1 x2 z2


def cell_origin(i):
    return -HALF + CELL * i


def lot(i, j):
    cx, cz = cell_origin(i), cell_origin(j)
    return (cx + ROAD, cz + ROAD, cx + CELL - 1, cz + CELL - 1)


def plot(i, j):
    x1, z1, x2, z2 = lot(i, j)
    return (x1 + 2, z1 + 2, x2 - 2, z2 - 2)


# ---------------------------------------------------------------- builder
def split_box(xa, ya, za, xb, yb, zb):
    dx, dy, dz = xb - xa + 1, yb - ya + 1, zb - za + 1
    if dx * dy * dz <= LIMIT:
        yield (xa, ya, za, xb, yb, zb)
        return
    area = dx * dz
    if area <= LIMIT:
        h = LIMIT // area
        for y in range(ya, yb + 1, h):
            yield (xa, y, za, xb, min(y + h - 1, yb), zb)
        return
    if dx >= dz:
        m = xa + dx // 2 - 1
        yield from split_box(xa, ya, za, m, yb, zb)
        yield from split_box(m + 1, ya, za, xb, yb, zb)
    else:
        m = za + dz // 2 - 1
        yield from split_box(xa, ya, za, xb, yb, m)
        yield from split_box(xa, ya, m + 1, xb, yb, zb)


class Builder:
    def __init__(self):
        self.ops = []       # dicts: phase, kind, box/pos, block, mode
        self.phase = "Preparing"

    def set_phase(self, name):
        self.phase = name

    def fill(self, x1, y1, z1, x2, y2, z2, block, mode=None):
        xa, xb = sorted((x1, x2))
        ya, yb = sorted((y1, y2))
        za, zb = sorted((z1, z2))
        for box in split_box(xa, ya, za, xb, yb, zb):
            self.ops.append({"phase": self.phase, "kind": "fill", "box": box,
                             "block": block, "mode": mode})

    def set(self, x, y, z, block):
        self.ops.append({"phase": self.phase, "kind": "set", "pos": (x, y, z),
                         "block": block, "mode": None})

    def ring(self, x1, z1, x2, z2, y, block, y2=None):
        """Outline of a rectangle (4 thin fills), optionally several high."""
        y2 = y if y2 is None else y2
        self.fill(x1, y, z1, x2, y2, z1, block)
        self.fill(x1, y, z2, x2, y2, z2, block)
        if z2 - z1 > 1:
            self.fill(x1, y, z1 + 1, x1, y2, z2 - 1, block)
            self.fill(x2, y, z1 + 1, x2, y2, z2 - 1, block)


def r(v):
    if isinstance(v, float):
        return "~" + ("%g" % v)
    return "~" if v == 0 else "~%d" % v


def op_to_cmd(op):
    if op["kind"] == "fill":
        x1, y1, z1, x2, y2, z2 = op["box"]
        c = "fill %s %s %s %s %s %s %s" % (r(x1), r(y1), r(z1), r(x2), r(y2), r(z2), op["block"])
        if op["mode"]:
            c += " " + op["mode"]
        return c
    x, y, z = op["pos"]
    return "setblock %s %s %s %s" % (r(x), r(y), r(z), op["block"])


def op_cost(op):
    if op["kind"] == "fill":
        x1, y1, z1, x2, y2, z2 = op["box"]
        return (x2 - x1 + 1) * (y2 - y1 + 1) * (z2 - z1 + 1)
    return 1


# ---------------------------------------------------------------- pieces
SLAB_TOP = "smooth_stone_slab[type=top]"
PANE_X = "glass_pane[east=true,west=true]"     # pane running along x
PANE_Z = "glass_pane[north=true,south=true]"   # pane running along z
BARS_X = "iron_bars[east=true,west=true]"


def lamp(b, x, z, h=4):
    b.fill(x, 0, z, x, h - 1, z, "andesite_wall")
    b.set(x, h, z, "sea_lantern")


def tree(b, x, y0, z, kind="oak"):
    if kind == "spruce":
        b.fill(x, y0, z, x, y0 + 7, z, "spruce_log")
        lv = "spruce_leaves[persistent=true]"
        b.fill(x - 2, y0 + 2, z - 2, x + 2, y0 + 2, z + 2, lv, "keep")
        b.fill(x - 1, y0 + 3, z - 1, x + 1, y0 + 3, z + 1, lv, "keep")
        b.fill(x - 2, y0 + 4, z - 2, x + 2, y0 + 4, z + 2, lv, "keep")
        b.fill(x - 1, y0 + 5, z - 1, x + 1, y0 + 6, z + 1, lv, "keep")
        b.set(x, y0 + 8, z, lv)
        return
    log, lv = ("birch_log", "birch_leaves[persistent=true]") if kind == "birch" else \
              ("oak_log", "oak_leaves[persistent=true]")
    b.fill(x, y0, z, x, y0 + 4, z, log)
    b.fill(x - 2, y0 + 2, z - 2, x + 2, y0 + 3, z + 2, lv, "keep")
    b.fill(x - 1, y0 + 4, z - 1, x + 1, y0 + 5, z + 1, lv, "keep")


def glass_box(b, x1, z1, x2, z2, ybase, ytop, glass, frame, floor_mat,
              fin=4, floor_h=4, light="sea_lantern", accent=None, accent_every=0,
              roof=None):
    """Glass skyscraper section: floors every floor_h, vertical fins, lit rooms."""
    assert (ytop - ybase) % floor_h == 0, (ybase, ytop, floor_h)
    w1, w2 = ybase + 1, ytop - 1
    b.fill(x1, w1, z1, x2, w2, z1, glass)
    b.fill(x1, w1, z2, x2, w2, z2, glass)
    b.fill(x1, w1, z1 + 1, x1, w2, z2 - 1, glass)
    b.fill(x2, w1, z1 + 1, x2, w2, z2 - 1, glass)
    for k, y in enumerate(range(ybase, ytop, floor_h)):
        b.fill(x1, y, z1, x2, y, z2, floor_mat)
        if light and x2 - x1 >= 6:
            for z in range(z1 + 2, z2 - 1, 4):
                b.fill(x1 + 2, y, z, x2 - 2, y, z, light)
        if accent and accent_every and k and k % accent_every == 0:
            b.ring(x1, z1, x2, z2, y, accent)
    b.fill(x1, ytop, z1, x2, ytop, z2, roof or frame)
    xs = sorted(set(list(range(x1, x2 + 1, fin)) + [x2]))
    zs = sorted(set(list(range(z1, z2 + 1, fin)) + [z2]))
    for x in xs:
        b.fill(x, w1, z1, x, w2, z1, frame)
        b.fill(x, w1, z2, x, w2, z2, frame)
    for z in zs:
        b.fill(x1, w1, z, x1, w2, z, frame)
        b.fill(x2, w1, z, x2, w2, z, frame)


def office(b, pl, height_floors, glass, frame, floor_mat, size=15, fin=2,
           accent=None, accent_every=0, setback=0, roof="ac"):
    px1, pz1, px2, pz2 = pl
    cx, cz = (px1 + px2) // 2, (pz1 + pz2) // 2
    hs = size // 2
    x1, x2, z1, z2 = cx - hs, cx + hs, cz - hs, cz + hs
    ytop = -1 + 4 * height_floors
    glass_box(b, x1, z1, x2, z2, -1, ytop, glass, frame, floor_mat, fin=fin,
              accent=accent, accent_every=accent_every)
    # entrance + canopy on the street (south) side
    b.fill(cx - 1, 0, z2, cx + 1, 2, z2, "air")
    b.fill(cx - 2, 3, z2 + 1, cx + 2, 3, z2 + 2, frame)
    b.set(cx - 2, 2, z2 + 2, "lantern[hanging=true]")
    b.set(cx + 2, 2, z2 + 2, "lantern[hanging=true]")
    top = ytop
    if setback:
        s2 = hs - 2
        ytop2 = ytop + 4 * setback
        glass_box(b, cx - s2, cz - s2, cx + s2, cz + s2, ytop, ytop2, glass, frame,
                  floor_mat, fin=fin, accent=accent, accent_every=accent_every)
        b.ring(x1, z1, x2, z2, ytop + 1, frame)
        x1, x2, z1, z2, top = cx - s2, cx + s2, cz - s2, cz + s2, ytop2
    b.ring(x1, z1, x2, z2, top + 1, frame)
    if roof == "helipad":
        b.fill(cx - 4, top, cz - 4, cx + 4, top, cz + 4, "gray_concrete")
        b.fill(cx - 2, top, cz - 2, cx - 2, top, cz + 2, "yellow_concrete")
        b.fill(cx + 2, top, cz - 2, cx + 2, top, cz + 2, "yellow_concrete")
        b.fill(cx - 1, top, cz, cx + 1, top, cz, "yellow_concrete")
        for dx in (-4, 4):
            for dz in (-4, 4):
                b.set(cx + dx, top, cz + dz, "sea_lantern")
    elif roof == "antenna":
        b.fill(cx - 1, top + 1, cz - 1, cx + 1, top + 2, cz + 1, "iron_block")
        b.fill(cx, top + 3, cz, cx, top + 12, cz, "iron_bars")
        b.set(cx, top + 13, cz, "lightning_rod")
        b.set(cx, top + 3, cz, "shroomlight")
    elif roof == "garden":
        b.fill(x1 + 1, top, z1 + 1, x2 - 1, top, z2 - 1, "grass_block")
        b.fill(cx - 2, top + 1, cz - 2, cx + 2, top + 1, cz + 2, "azalea_leaves[persistent=true]")
        b.set(cx, top + 2, cz, "flowering_azalea_leaves[persistent=true]")
    else:  # ac units
        b.fill(x1 + 2, top + 1, z1 + 2, x1 + 3, top + 2, z1 + 4, "light_gray_concrete")
        b.fill(x2 - 3, top + 1, z2 - 4, x2 - 2, top + 2, z2 - 2, "light_gray_concrete")
        b.set(x1 + 2, top + 3, z1 + 2, "iron_trapdoor[half=bottom]")


def apartment(b, pl, floors, wall, trim, sx=17, sz=13, light="glowstone"):
    px1, pz1, px2, pz2 = pl
    cx, cz = (px1 + px2) // 2, (pz1 + pz2) // 2
    x1, x2 = cx - sx // 2, cx + sx // 2
    z1, z2 = cz - sz // 2, cz + sz // 2
    ytop = -1 + 4 * floors
    b.fill(x1, 0, z1, x2, ytop - 1, z1, wall)
    b.fill(x1, 0, z2, x2, ytop - 1, z2, wall)
    b.fill(x1, 0, z1 + 1, x1, ytop - 1, z2 - 1, wall)
    b.fill(x2, 0, z1 + 1, x2, ytop - 1, z2 - 1, wall)
    for k in range(floors):
        yf = -1 + 4 * k
        b.fill(x1, yf, z1, x2, yf, z2, trim)
        for z in range(z1 + 2, z2 - 1, 4):
            b.fill(x1 + 3, yf, z, x2 - 3, yf, z, light)
        wy1, wy2 = yf + 2, yf + 3
        b.fill(x1 + 1, wy1, z1, x2 - 1, wy2, z1, PANE_X)
        b.fill(x1 + 1, wy1, z2, x2 - 1, wy2, z2, PANE_X)
        b.fill(x1, wy1, z1 + 1, x1, wy2, z2 - 1, PANE_Z)
        b.fill(x2, wy1, z1 + 1, x2, wy2, z2 - 1, PANE_Z)
        if k >= 1:  # balconies on the street side
            b.fill(x1 + 1, yf, z2 + 1, x2 - 1, yf, z2 + 1, SLAB_TOP)
            b.fill(x1 + 1, yf + 1, z2 + 1, x2 - 1, yf + 1, z2 + 1, BARS_X)
    b.fill(x1, ytop, z1, x2, ytop, z2, trim)
    for x in range(x1, x2 + 1, 4):
        b.fill(x, 0, z1, x, ytop - 1, z1, wall)
        b.fill(x, 0, z2, x, ytop - 1, z2, wall)
    for z in range(z1, z2 + 1, 4):
        b.fill(x1, 0, z, x1, ytop - 1, z, wall)
        b.fill(x2, 0, z, x2, ytop - 1, z, wall)
    b.set(cx, 0, z2, "oak_door[facing=south,half=lower]")
    b.set(cx, 1, z2, "oak_door[facing=south,half=upper]")
    b.ring(x1, z1, x2, z2, ytop + 1, wall)
    # water tank
    tx, tz = x1 + 4, z1 + 3
    for dx in (0, 2):
        for dz in (0, 2):
            b.set(tx + dx, ytop + 1, tz + dz, "spruce_fence")
    b.fill(tx, ytop + 2, tz, tx + 2, ytop + 4, tz + 2, "spruce_planks")
    b.fill(tx, ytop + 5, tz, tx + 2, ytop + 5, tz + 2, "spruce_slab[type=bottom]")


def shops(b, pl, rng):
    px1, pz1, px2, pz2 = pl
    z1, z2 = pz1 + 8, pz2
    styles = [("white_concrete", "red_wool", 2), ("light_blue_concrete", "white_wool", 3),
              ("yellow_concrete", "lime_wool", 2)]
    for idx, (wallc, awn, floors) in enumerate(styles):
        x1 = px1 + 7 * idx
        x2 = x1 + 6
        cx = (x1 + x2) // 2
        ytop = -1 + 4 * floors
        b.fill(x1, 0, z1, x2, ytop - 1, z1, wallc)
        b.fill(x1, 0, z2, x2, ytop - 1, z2, wallc)
        b.fill(x1, 0, z1, x1, ytop - 1, z2, wallc)
        b.fill(x2, 0, z1, x2, ytop - 1, z2, wallc)
        for k in range(floors):
            yf = -1 + 4 * k
            b.fill(x1, yf, z1, x2, yf, z2, "smooth_stone")
            b.fill(x1 + 2, yf, z1 + 2, x2 - 2, yf, z2 - 2, "glowstone")
            if k:
                b.fill(x1 + 1, yf + 2, z2, x2 - 1, yf + 3, z2, "glass")
                b.fill(x1, yf + 2, z1 + 2, x1, yf + 3, z2 - 2, "glass")
        b.fill(x1, ytop, z1, x2, ytop, z2, "smooth_stone")
        b.ring(x1, z1, x2, z2, ytop + 1, wallc)
        b.fill(x1 + 1, 0, z2, x2 - 1, 2, z2, "glass")          # shop window
        b.fill(cx, 0, z2, cx, 1, z2, "air")                      # door
        for x in range(x1, x2 + 1):                               # striped awning
            b.set(x, 3, z2 + 1, awn if (x - x1) % 2 == 0 else "white_wool")
    # parking lot behind the shops
    b.fill(px1, -1, pz1, px2, -1, pz1 + 6, "gray_concrete")
    for x in range(px1 + 3, px2, 4):
        b.fill(x, -1, pz1, x, -1, pz1 + 3, "white_concrete")
    for k, x in enumerate((px1 + 1, px1 + 9, px1 + 17)):
        car(b, x, pz1, "z", ["red_concrete", "blue_concrete", "black_concrete"][k])


def car(b, x, z, axis, color):
    if axis == "z":
        b.fill(x, 0, z, x + 1, 0, z + 3, color)
        b.fill(x, 1, z + 1, x + 1, 1, z + 2, "black_stained_glass")
    else:
        b.fill(x, 0, z, x + 3, 0, z + 1, color)
        b.fill(x + 1, 1, z, x + 2, 1, z + 1, "black_stained_glass")


FLOWERS = ["poppy", "dandelion", "oxeye_daisy", "cornflower", "azure_bluet",
           "allium", "blue_orchid", "red_tulip", "orange_tulip"]


def bench(b, x, z, facing, length=3, axis="x"):
    for k in range(length):
        bx, bz = (x + k, z) if axis == "x" else (x, z + k)
        b.set(bx, 0, bz, "oak_stairs[facing=%s]" % facing)


def park_pond(b, pl, rng):
    px1, pz1, px2, pz2 = pl
    cx, cz = (px1 + px2) // 2, (pz1 + pz2) // 2
    a, bb = 7, 5
    for dz in range(-bb - 1, bb + 2):
        w = int((a + 1) * math.sqrt(max(0.0, 1 - (dz / (bb + 1.0)) ** 2)))
        b.fill(cx - w, -1, cz + dz, cx + w, -1, cz + dz, "sand")
    for dz in range(-bb, bb + 1):
        w = int(a * math.sqrt(max(0.0, 1 - (dz / (bb + 0.5)) ** 2)))
        if w:
            b.fill(cx - w, -1, cz + dz, cx + w, -1, cz + dz, "water")
    for (dx, dz) in ((-3, -1), (2, 2), (4, -2)):
        b.set(cx + dx, 0, cz + dz, "lily_pad")
    b.fill(cx, -1, cz + bb + 2, cx, -1, pz2, "dirt_path")
    b.fill(cx, -1, pz1, cx, -1, cz - bb - 2, "dirt_path")
    for (tx, tz, k) in ((px1 + 3, pz1 + 3, "oak"), (px2 - 3, pz1 + 3, "birch"),
                        (px1 + 3, pz2 - 3, "birch"), (px2 - 3, pz2 - 3, "oak")):
        tree(b, tx, 0, tz, k)
    bench(b, cx + 2, cz + bb + 3, "south", 1)
    bench(b, cx - 2, cz + bb + 3, "south", 1)
    lamp(b, cx + 1, pz2 - 1)
    lamp(b, cx - 1, pz1 + 1)
    for _ in range(18):
        fx, fz = rng.randint(px1, px2), rng.randint(pz1, pz2)
        dx, dz = (fx - cx) / (a + 2.0), (fz - cz) / (bb + 2.0)
        if dx * dx + dz * dz < 1 or fx == cx:
            continue
        if min(abs(fx - tx) + abs(fz - tz) for tx, tz in
               ((px1 + 3, pz1 + 3), (px2 - 3, pz1 + 3), (px1 + 3, pz2 - 3), (px2 - 3, pz2 - 3))) < 3:
            continue
        b.set(fx, 0, fz, rng.choice(FLOWERS))


def fountain(b, cx, cz, rad=3, rim="stone_bricks", top="sea_lantern"):
    b.ring(cx - rad, cz - rad, cx + rad, cz + rad, 0, rim)
    b.fill(cx - rad + 1, -1, cz - rad + 1, cx + rad - 1, -1, cz + rad - 1, "stone_bricks")
    b.fill(cx - rad + 1, 0, cz - rad + 1, cx + rad - 1, 0, cz + rad - 1, "water")
    b.fill(cx, 0, cz, cx, 1, cz, "quartz_pillar")
    b.set(cx, 2, cz, "water")
    b.set(cx - rad, 1, cz - rad, top)
    b.set(cx + rad, 1, cz - rad, top)
    b.set(cx - rad, 1, cz + rad, top)
    b.set(cx + rad, 1, cz + rad, top)


def park_fountain(b, pl, rng):
    px1, pz1, px2, pz2 = pl
    cx, cz = (px1 + px2) // 2, (pz1 + pz2) // 2
    b.fill(cx - 1, -1, pz1, cx + 1, -1, pz2, "dirt_path")
    b.fill(px1, -1, cz - 1, px2, -1, cz + 1, "dirt_path")
    fountain(b, cx, cz, 3)
    spots = [(px1 + 3, pz1 + 3), (px2 - 3, pz1 + 3), (px1 + 3, pz2 - 3), (px2 - 3, pz2 - 3),
             (px1 + 3, cz - 6), (px2 - 3, cz + 6), (cx - 6, pz1 + 3), (cx + 6, pz2 - 3)]
    for k, (tx, tz) in enumerate(spots):
        tree(b, tx, 0, tz, "birch" if k % 2 else "oak")
    bench(b, cx - 1, cz - 5, "north", 3)
    bench(b, cx - 1, cz + 5, "south", 3)
    lamp(b, cx + 2, pz1 + 1)
    lamp(b, cx - 2, pz2 - 1)
    for _ in range(14):
        fx, fz = rng.randint(px1, px2), rng.randint(pz1, pz2)
        if abs(fx - cx) <= 4 or abs(fz - cz) <= 4:
            continue
        if min(abs(fx - tx) + abs(fz - tz) for tx, tz in spots) < 3:
            continue
        b.set(fx, 0, fz, rng.choice(FLOWERS))


def arena(b, pl):
    px1, pz1, px2, pz2 = pl
    cx, cz = (px1 + px2) // 2, (pz1 + pz2) // 2
    b.fill(px1, -1, pz1, px2, -1, pz2, "smooth_stone")
    b.fill(cx - 6, -1, cz - 6, cx + 6, -1, cz + 6, "green_concrete")
    b.ring(cx - 6, cz - 6, cx + 6, cz + 6, -1, "white_concrete")
    b.fill(cx - 6, -1, cz, cx + 6, -1, cz, "white_concrete")
    for gz in (cz - 6, cz + 6):  # goals
        b.fill(cx - 1, 0, gz, cx - 1, 1, gz, "white_concrete")
        b.fill(cx + 1, 0, gz, cx + 1, 1, gz, "white_concrete")
        b.fill(cx - 1, 2, gz, cx + 1, 2, gz, "white_concrete")
    seats = ["stone_brick_stairs", "red_nether_brick_stairs"]
    for t in range(4):
        rr, y = 7 + t, t
        if y:
            b.ring(cx - rr, cz - rr, cx + rr, cz + rr, 0, "stone_bricks", y2=y - 1)
        s = seats[t % 2]
        b.fill(cx - rr, y, cz - rr, cx + rr, y, cz - rr, s + "[facing=north]")
        b.fill(cx - rr, y, cz + rr, cx + rr, y, cz + rr, s + "[facing=south]")
        b.fill(cx - rr, y, cz - rr + 1, cx - rr, y, cz + rr - 1, s + "[facing=west]")
        b.fill(cx + rr, y, cz - rr + 1, cx + rr, y, cz + rr - 1, s + "[facing=east]")
    # entrance gap on the south side
    b.fill(cx - 1, 0, cz + 7, cx + 1, 3, cz + 10, "air")
    b.fill(cx - 1, -1, cz + 7, cx + 1, -1, cz + 10, "smooth_stone")
    for dx in (-10, 10):  # floodlights
        for dz in (-10, 10):
            b.fill(cx + dx, 4, cz + dz, cx + dx, 13, cz + dz, "andesite_wall")
            b.fill(cx + dx - (1 if dx > 0 else -1), 14, cz + dz, cx + dx, 14, cz + dz, "sea_lantern")


# ---------------------------------------------------------------- hill + sign
def hill_h(x, z):
    d = -HALF - 1 - z
    if d < 0 or z < HILL_Z1 or abs(x) > HILL_X:
        return 0
    peak = 44 + 5 * math.sin(x / 19.0 + 0.5) + 3 * math.sin(x / 7.3 + 1.3)
    s = min(d / 42.0, 1.0)
    rise = s * s * (3 - 2 * s)
    fall = 1.0 if d <= 54 else max(0.0, 1 - ((d - 54) / 18.0) ** 1.5 * 0.75)
    ax = abs(x)
    side = 1.0 if ax <= 76 else max(0.0, (HILL_X - ax) / 24.0)
    side = side * side * (3 - 2 * side)
    return int(round(peak * rise * fall * side))


W, H, T = 12, 18, 3   # letter size and stroke


def glyph(ch):
    S = set()

    def rect(x1, y1, x2, y2):
        for x in range(x1, x2 + 1):
            for y in range(y1, y2 + 1):
                S.add((x, y))

    def chamfer(corners):
        for cx_, cy_, sx, sy in corners:
            for p in ((cx_, cy_), (cx_ + sx, cy_), (cx_, cy_ + sy)):
                S.discard(p)
    TL, TR = (0, 0, 1, 1), (W - 1, 0, -1, 1)
    BL, BR = (0, H - 1, 1, -1), (W - 1, H - 1, -1, -1)
    if ch == "C":
        rect(0, 0, T - 1, H - 1); rect(0, 0, W - 1, T - 1); rect(0, H - T, W - 1, H - 1)
        chamfer([TL, BL])
    elif ch == "L":
        rect(0, 0, T - 1, H - 1); rect(0, H - T, W - 1, H - 1)
    elif ch == "A":
        rect(0, 0, T - 1, H - 1); rect(W - T, 0, W - 1, H - 1); rect(0, 0, W - 1, T - 1)
        rect(0, 9, W - 1, 9 + T - 1)
        chamfer([TL, TR])
    elif ch == "U":
        rect(0, 0, T - 1, H - 1); rect(W - T, 0, W - 1, H - 1); rect(0, H - T, W - 1, H - 1)
        chamfer([BL, BR])
    elif ch == "D":
        rect(0, 0, T - 1, H - 1); rect(0, 0, W - 3, T - 1); rect(0, H - T, W - 3, H - 1)
        rect(W - T, 2, W - 1, H - 3)
    elif ch == "E":
        rect(0, 0, T - 1, H - 1); rect(0, 0, W - 1, T - 1); rect(0, H - T, W - 1, H - 1)
        rect(0, 7, W - 3, 7 + T - 1)
    elif ch == "O":
        rect(0, 0, T - 1, H - 1); rect(W - T, 0, W - 1, H - 1)
        rect(0, 0, W - 1, T - 1); rect(0, H - T, W - 1, H - 1)
        chamfer([TL, TR, BL, BR])
    return S


SPARKLE = [
    "#....#....#",
    ".#...#...#.",
    "..#..#..#..",
    "...#.#.#...",
    "....###....",
    "###########",
    "....###....",
    "...#.#.#...",
    "..#..#..#..",
    ".#...#...#.",
    "#....#....#",
]


def sign_layout():
    gap, word_gap = 3, 10
    words = ["CLAUDE", "CODE"]
    total = sum(len(w) * W + (len(w) - 1) * gap for w in words) + word_gap
    x = -(total // 2)
    out = []
    for wi, w in enumerate(words):
        for li, ch in enumerate(w):
            out.append((ch, x))
            x += W + (gap if li < len(w) - 1 else 0)
        x += word_gap
    return out


def build_hill_and_sign(b, rng):
    b.set_phase("Raising the hills")
    hmap = {}
    for x in range(-HILL_X, HILL_X + 1):
        for z in range(HILL_Z1, HILL_Z2 + 1):
            hmap[(x, z)] = hill_h(x, z)
    # greedy merge: runs along x per row, then stack identical runs along z
    rows = {}
    for z in range(HILL_Z1, HILL_Z2 + 1):
        runs, x = [], -HILL_X
        while x <= HILL_X:
            h = hmap[(x, z)]
            x2 = x
            while x2 + 1 <= HILL_X and hmap[(x2 + 1, z)] == h:
                x2 += 1
            if h > 0:
                runs.append((x, x2, h))
            x = x2 + 1
        rows[z] = runs
    open_rects = {}
    rects = []
    for z in range(HILL_Z1, HILL_Z2 + 2):
        cur = set(rows.get(z, []))
        for key in list(open_rects):
            if key not in cur:
                rects.append((key, open_rects.pop(key), z - 1))
        for key in cur:
            if key not in open_rects:
                open_rects[key] = z
    for (x1, x2, h), z1, z2 in rects:
        b.fill(x1, 0, z1, x2, h - 1, z2, "grass_block")
    # rocky patches
    for _ in range(60):
        x, z = rng.randint(-HILL_X + 10, HILL_X - 10), rng.randint(HILL_Z1 + 2, HILL_Z2 - 6)
        h = hmap[(x, z)]
        flat = all(hmap[(x + dx, z + dz)] == h for dx in (-1, 0, 1) for dz in (-1, 0, 1))
        if h > 3 and flat and not (SIGN_Z - 4 <= z <= SIGN_Z + 3):
            b.fill(x - 1, h - 1, z - 1, x + 1, h - 1, z + 1,
                   rng.choice(["stone", "andesite", "coarse_dirt", "gravel"]))

    b.set_phase("Writing CLAUDE CODE on the hill")
    letters = sign_layout()
    x_min = letters[0][1] - 2
    x_max = letters[-1][1] + W + 1
    for ch, x0 in letters:
        cols = range(x0, x0 + W)
        base = max(hmap[(x, SIGN_Z)] for x in cols) + 1 + rng.choice([0, 0, 1])
        px = sorted(glyph(ch))
        # letter face, merged into vertical runs per column
        by_col = {}
        for gx, gy in px:
            by_col.setdefault(gx, []).append(gy)
        for gx, ys in by_col.items():
            ys.sort()
            start = prev = ys[0]
            for gy in ys[1:] + [None]:
                if gy is not None and gy == prev + 1:
                    prev = gy
                    continue
                b.fill(x0 + gx, base + (H - 1 - prev), SIGN_Z, x0 + gx, base + (H - 1 - start),
                       SIGN_Z, "white_concrete")
                if gy is not None:
                    start = prev = gy
        # legs under the bottom row
        bottom = {gx for gx, gy in px if gy == H - 1}
        for gx in sorted(bottom):
            x = x0 + gx
            if (gx % 3 == 1 or gx in (0, W - 1)) and hmap[(x, SIGN_Z)] <= base - 1:
                b.fill(x, hmap[(x, SIGN_Z)], SIGN_Z, x, base - 1, SIGN_Z, "spruce_fence")
        # scaffolding behind
        zb = SIGN_Z - 1
        for gx in (1, 5, 9, W - 2):
            x = x0 + gx
            g = hmap[(x, zb)]
            if g <= base + H - 2:
                b.fill(x, g, zb, x, base + H - 2, zb, "spruce_fence")
        for yy in (base + 5, base + 11):
            lo = max(hmap[(x, zb)] for x in cols)
            if yy >= lo:
                b.fill(x0 + 1, yy, zb, x0 + W - 2, yy, zb,
                       "spruce_fence[east=true,west=true]")
        # hidden light blocks in front so the letters glow at night
        zf = SIGN_Z + 1
        for x in range(x0, x0 + W, 3):
            for yy in range(base + 1, base + H, 4):
                if yy >= hmap[(x, zf)]:
                    b.set(x, yy, zf, "light[level=15]")

    b.set_phase("Planting the hills")
    placed = []
    tries = 0
    while len(placed) < 55 and tries < 2000:
        tries += 1
        x = rng.randint(-HILL_X + 4, HILL_X - 4)
        z = rng.randint(HILL_Z1 + 3, HILL_Z2 - 3)
        if SIGN_Z - 6 <= z <= SIGN_Z + 4 and x_min - 3 <= x <= x_max + 3:
            continue
        h = hmap[(x, z)]
        if h < 2 or any(abs(x - a) + abs(z - c) < 7 for a, c in placed):
            continue
        # all four neighbours must be ground at least this high (no floating trunks)
        if min(hmap[(x + 1, z)], hmap[(x - 1, z)], hmap[(x, z + 1)], hmap[(x, z - 1)]) < h - 1:
            continue
        placed.append((x, z))
        tree(b, x, h, z, "spruce" if (HILL_Z2 - z) > 30 else rng.choice(["oak", "spruce", "birch"]))
    return hmap


# ---------------------------------------------------------------- tower
def claude_tower(b):
    b.set_phase("Raising the Claude Tower")
    glass, frame, floor_mat, accent = "gray_stained_glass", "smooth_quartz", "white_concrete", "orange_concrete"
    # lobby podium
    glass_box(b, -12, -12, 12, 12, -1, 14, "glass", frame, floor_mat, fin=4, floor_h=5)
    b.fill(-2, 0, 12, 2, 4, 12, "air")
    b.fill(-3, 5, 12, 3, 5, 14, accent)
    b.fill(-3, 0, 13, -3, 4, 13, accent)
    b.fill(3, 0, 13, 3, 4, 13, accent)
    b.ring(-12, -12, 12, 12, 15, "glass")
    # shafts
    glass_box(b, -10, -10, 10, 10, 14, 78, glass, frame, floor_mat, fin=4, accent=accent, accent_every=5)
    b.ring(-10, -10, 10, 10, 79, "glass")
    glass_box(b, -8, -8, 8, 8, 78, 114, glass, frame, floor_mat, fin=4, accent=accent, accent_every=5)
    b.ring(-8, -8, 8, 8, 115, "glass")
    glass_box(b, -6, -6, 6, 6, 114, 142, glass, frame, floor_mat, fin=4)
    b.ring(-6, -6, 6, 6, 143, "glass")
    # glass-floored skywalk sticking out of the north face
    b.fill(-2, 142, -10, 2, 142, -7, "glass")
    b.fill(-2, 143, -10, 2, 143, -10, PANE_X)
    b.fill(-2, 143, -9, -2, 143, -7, PANE_Z)
    b.fill(2, 143, -9, 2, 143, -7, PANE_Z)
    b.fill(-1, 143, -6, 1, 143, -6, "air")
    # Claude sparkle on all four faces of the top section
    ytop_logo = 138
    for gy, row in enumerate(SPARKLE):
        y = ytop_logo - gy
        x = 0
        while x < len(row):
            if row[x] != "#":
                x += 1
                continue
            x2 = x
            while x2 + 1 < len(row) and row[x2 + 1] == "#":
                x2 += 1
            a, c = x - 5, x2 - 5
            b.fill(a, y, -6, c, y, -6, accent)
            b.fill(a, y, 6, c, y, 6, accent)
            b.fill(-6, y, a, -6, y, c, accent)
            b.fill(6, y, a, 6, y, c, accent)
            x = x2 + 1
    # glowing orange crown
    glass_box(b, -4, -4, 4, 4, 142, 155, "orange_stained_glass", accent, accent,
              fin=2, floor_h=13, light=None)
    b.fill(-3, 143, -3, 3, 154, 3, "sea_lantern")
    b.fill(-1, 156, -1, 1, 156, 1, "iron_block")
    b.set(0, 157, 0, "beacon")
    b.set(0, 158, 0, "orange_stained_glass")
    for dx in (-4, 4):
        for dz in (-4, 4):
            b.fill(dx, 156, dz, dx, 163, dz, "end_rod[facing=up]")


def plaza(b, rng):
    b.set_phase("Laying out Claude Plaza")
    b.fill(-28, -1, -28, 28, -1, 28, "smooth_stone")
    b.fill(-26, -1, -26, 26, -1, 26, "smooth_quartz")
    for rr in (14, 19, 24):
        b.ring(-rr, -rr, rr, rr, -1, "orange_terracotta")
    for gy, row in enumerate(SPARKLE):     # sparkle mosaic in front of the tower
        for gx, ch in enumerate(row):
            if ch == "#":
                b.set(gx - 5, -1, 15 + gy, "orange_concrete")
    for fx in (-20, 20):
        for fz in (-20, 20):
            fountain(b, fx, fz, 3, rim="smooth_quartz", top="sea_lantern")
    for (tx, tz) in ((-20, -7), (20, -7), (-20, 7), (20, 7), (-8, -20), (8, -20), (-9, 20), (9, 20)):
        b.fill(tx - 1, -1, tz - 1, tx + 1, -1, tz + 1, "grass_block")
        b.ring(tx - 2, tz - 2, tx + 2, tz + 2, -1, "polished_andesite")
        tree(b, tx, 0, tz, "oak")
    for x in (-16, 14):
        bench(b, x, 16, "south", 3)
    bench(b, -1, -16, "north", 3)
    for p in range(-28, 29, 8):
        for (lx, lz) in ((p, -28), (p, 28), (-28, p), (28, p)):
            lamp(b, lx, lz)


# ---------------------------------------------------------------- city
def build_city(b, rng):
    b.set_phase("Clearing the land")
    b.fill(-HALF, 0, -HALF, HALF, 92, HALF, "air")
    b.fill(-HILL_X, 0, HILL_Z1, HILL_X, 72, HILL_Z2, "air")
    b.fill(-13, 93, -13, 13, 170, 13, "air")

    b.set_phase("Pouring foundations")
    for (x1, z1, x2, z2) in ((-HALF, -HALF, HALF, HALF), (-HILL_X, HILL_Z1, HILL_X, HILL_Z2)):
        b.fill(x1, -3, z1, x2, -2, z2, "stone")
        b.fill(x1, -1, z1, x2, -1, z2, "grass_block")

    b.set_phase("Paving the roads")
    for i in range(N + 1):
        c = cell_origin(i)
        b.fill(c, -1, -HALF, c + 6, -1, HALF, "gray_concrete")
        b.fill(-HALF, -1, c, HALF, -1, c + 6, "gray_concrete")
    for k in range(N + 1):
        c = cell_origin(k)
        for seg in range(N):
            s = cell_origin(seg) + ROAD
            e = s + CELL - ROAD - 1
            for z in range(s + 2, e - 1, 6):
                b.fill(c + 3, -1, z, c + 3, -1, min(z + 2, e - 2), "yellow_concrete")
                b.fill(z, -1, c + 3, min(z + 2, e - 2), -1, c + 3, "yellow_concrete")
    for i in range(N + 1):
        for j in range(N + 1):
            cx, cz = cell_origin(i), cell_origin(j)
            for s in (0, 2, 4, 6):
                if j > 0:
                    b.fill(cx + s, -1, cz - 3, cx + s, -1, cz - 2, "white_concrete")
                if j < N:
                    b.fill(cx + s, -1, cz + 8, cx + s, -1, cz + 9, "white_concrete")
                if i > 0:
                    b.fill(cx - 3, -1, cz + s, cx - 2, -1, cz + s, "white_concrete")
                if i < N:
                    b.fill(cx + 8, -1, cz + s, cx + 9, -1, cz + s, "white_concrete")

    b.set_phase("Building sidewalks")
    plaza_cells = {(1, 1), (1, 2), (2, 1), (2, 2)}
    for i in range(N):
        for j in range(N):
            if (i, j) in plaza_cells:
                continue
            x1, z1, x2, z2 = lot(i, j)
            b.fill(x1, -1, z1, x2, -1, z2, "smooth_stone")
            px1, pz1, px2, pz2 = plot(i, j)
            b.fill(px1, -1, pz1, px2, -1, pz2, "grass_block")
            for x in (x1, x1 + 8, x1 + 16, x2):
                lamp(b, x, z1)
                lamp(b, x, z2)
            for z in (z1 + 8, z1 + 16):
                lamp(b, x1, z)
                lamp(b, x2, z)

    plaza(b, rng)
    claude_tower(b)

    b.set_phase("Building offices")
    office(b, plot(0, 1), 16, "light_blue_stained_glass", "white_concrete", "smooth_stone",
           size=15, fin=2, accent="cyan_concrete", accent_every=4, roof="antenna")
    office(b, plot(3, 1), 13, "cyan_stained_glass", "black_concrete", "gray_concrete",
           size=17, fin=4, setback=5, roof="ac")
    office(b, plot(0, 2), 12, "black_stained_glass", "smooth_quartz", "smooth_quartz",
           size=13, fin=3, accent="orange_concrete", accent_every=3, roof="garden")
    office(b, plot(1, 3), 10, "light_gray_stained_glass", "polished_andesite", "smooth_stone",
           size=15, fin=2, roof="helipad")
    office(b, plot(2, 3), 8, "blue_stained_glass", "white_concrete", "white_concrete",
           size=17, fin=4, accent="blue_concrete", accent_every=2, roof="ac")

    b.set_phase("Building homes")
    apartment(b, plot(2, 0), 3, "bricks", "smooth_stone")
    apartment(b, plot(3, 2), 7, "white_terracotta", "smooth_quartz")
    apartment(b, plot(0, 3), 6, "terracotta", "smooth_stone", light="shroomlight")

    b.set_phase("Opening shops and parks")
    shops(b, plot(1, 0), rng)
    park_pond(b, plot(0, 0), rng)
    park_fountain(b, plot(3, 0), rng)
    arena(b, plot(3, 3))

    b.set_phase("Parking cars")
    colors = ["red_concrete", "blue_concrete", "white_concrete", "black_concrete",
              "yellow_concrete", "lime_concrete", "orange_concrete", "light_blue_concrete"]
    placed = 0
    tries = 0
    while placed < 26 and tries < 500:
        tries += 1
        k = rng.randint(0, N)
        seg = rng.randint(0, N - 1)
        c = cell_origin(k)
        s = cell_origin(seg) + ROAD + 5
        e = cell_origin(seg) + CELL - 9
        along = rng.randint(s, e)
        lane = c + rng.choice([1, 4])
        if rng.random() < 0.5:
            x, z, axis = lane, along, "z"
            if -29 <= x <= 29 and -29 <= z + 3 and z <= 29:
                continue
        else:
            x, z, axis = along, lane, "x"
            if -29 <= z <= 29 and -29 <= x + 3 and x <= 29:
                continue
        car(b, x, z, axis, rng.choice(colors))
        placed += 1

    b.set_phase("Building the skyline deck")
    vx, vy, vz = DECK
    b.fill(vx - 4, vy - 1, vz - 4, vx + 4, vy + 3, vz + 4, "air")
    b.fill(vx - 4, vy - 1, vz - 4, vx + 4, vy - 1, vz + 4, "smooth_quartz")
    b.fill(vx - 3, vy - 1, vz - 3, vx + 3, vy - 1, vz + 3, "white_concrete")
    b.set(vx, vy - 1, vz, "sea_lantern")
    b.fill(vx - 4, vy, vz - 4, vx + 4, vy, vz - 4, PANE_X)
    b.fill(vx - 4, vy, vz + 4, vx + 4, vy, vz + 4, PANE_X)
    b.fill(vx - 4, vy, vz - 3, vx - 4, vy, vz + 3, PANE_Z)
    b.fill(vx + 4, vy, vz - 3, vx + 4, vy, vz + 3, PANE_Z)
    for dx in (-4, 4):
        for dz in (-4, 4):
            b.set(vx + dx, vy, vz + dz, "sea_lantern")
    b.fill(vx, -3, vz, vx, vy - 2, vz, "quartz_pillar")


# ---------------------------------------------------------------- viewpoints
DECK = (-95, 85, -10)


def look(frm, to):
    dx, dy, dz = to[0] - frm[0], to[1] - (frm[1] + 1.62), to[2] - frm[2]
    yaw = math.degrees(math.atan2(-dx, dz))
    pitch = -math.degrees(math.atan2(dy, math.hypot(dx, dz)))
    return round(yaw, 1), round(pitch, 1)


VIEWS = {
    # name: (position, look-at point, description)
    "view": ((DECK[0] + 0.5, DECK[1], DECK[2] + 0.5), (-13, 35, -67), "skyline viewing deck"),
    "top": ((0.5, 143, -8.5), (0, 25, -86), "glass skywalk at the top of the Claude Tower"),
    "sign": ((0.5, 15, -10.5), (0, 30, -86), "tower terrace facing the sign"),
    "plaza": ((0.5, 0, 26.5), (0, 45, 0), "Claude Plaza"),
}


def tp_cmd(name, who="@s"):
    pos, target, _ = VIEWS[name]
    yaw, pitch = look(pos, target)
    return "execute at @e[type=marker,tag=cc_origin,limit=1] run tp %s %s %s %s %s %s" % (
        who, r(pos[0]), r(pos[1]), r(pos[2]), yaw, pitch)


# ---------------------------------------------------------------- pack
def text(s, color="gold", bold=False):
    d = {"text": s, "color": color}
    if bold:
        d["bold"] = True
    return json.dumps(d)


def chunk_points():
    x1, z1, x2, z2 = FORCE
    xs = sorted(set(list(range(x1, x2 + 1, 16)) + [x2]))
    zs = sorted(set(list(range(z1, z2 + 1, 16)) + [z2]))
    return [(x, z) for x in xs for z in zs]


def make_pack(out_dir, debug=False):
    rng = random.Random(2026)
    b = Builder()
    build_city(b, rng)
    hmap = build_hill_and_sign(b, rng)

    # pack ops into steps
    steps, cur, cost = [], [], 0
    for op in b.ops:
        c = op_cost(op)
        if cur and (cost + c > STEP_BLOCKS or len(cur) >= STEP_CMDS):
            steps.append(cur)
            cur, cost = [], 0
        cur.append(op)
        cost += c
    if cur:
        steps.append(cur)

    files = {}
    M = "@e[type=marker,tag=cc_origin,limit=1]"
    x1, z1, x2, z2 = FORCE
    fl = "%s %s %s %s" % (r(x1), r(z1), r(x2), r(z2))
    files["load"] = [
        "scoreboard objectives add cc_city dummy",
        "tellraw @a " + text("[Claude Code City] ready. Stand on flat ground and type /function claudecity:build"),
    ]
    files["build"] = [
        "# Builds Claude Code City around the player who runs it.",
        "kill @e[type=marker,tag=cc_origin]",
        "scoreboard objectives add cc_city dummy",
        "scoreboard players set #done cc_city 0",
        "scoreboard players set #fails cc_city 0",
        "execute align xyz run summon marker ~ ~ ~ {Tags:[\"cc_origin\"]}",
        "execute as %s at @s run forceload add %s" % (M, fl),
        "execute unless entity %s run tellraw @a " % M + text("[Claude Code City] Could not start here. Stand on the ground in a loaded area and try again.", "red"),
        "execute if entity %s run tellraw @a " % M + text("[Claude Code City] Loading the area... stay close, this takes about a minute."),
        "execute if entity %s run schedule function %s:internal/wait 20t" % (M, NS),
    ]
    wait = ["scoreboard players set #ready cc_city 1"]
    for (x, z) in chunk_points():
        wait.append("execute as %s at @s unless loaded %s ~ %s run scoreboard players set #ready cc_city 0"
                    % (M, r(x), r(z)))
    wait += [
        "execute if score #ready cc_city matches 0 run title @a actionbar " + text("Loading chunks for Claude Code City...", "gray"),
        "execute if score #ready cc_city matches 0 run schedule function %s:internal/wait 20t" % NS,
        "execute if score #ready cc_city matches 1 run function %s:internal/s000" % NS,
    ]
    files["internal/wait"] = wait
    n = len(steps)
    for k, ops in enumerate(steps):
        body = []
        for idx, op in enumerate(ops):
            cmd = op_to_cmd(op)
            if debug and op["block"] != "air":
                body.append("execute store success score #ok cc_city run " + cmd)
                body.append("execute if score #ok cc_city matches 0 run say FAIL s%03d-%d %s" % (k, idx, cmd))
            else:
                body.append(cmd)
        files["internal/b%03d" % k] = body
        pct = int(100 * (k + 1) / n)
        nxt = ("schedule function %s:internal/s%03d %s" % (NS, k + 1, STEP_DELAY)) if k + 1 < n else \
              ("schedule function %s:internal/finish 20t" % NS)
        files["internal/s%03d" % k] = [
            "execute as %s at @s run function %s:internal/b%03d" % (M, NS, k),
            "title @a actionbar " + text("%s...  %d%%" % (ops[0]["phase"], pct)),
            nxt,
        ]
    files["internal/finish"] = [
        "execute as %s at @s run forceload remove %s" % (M, fl),
        "execute as %s at @s run forceload add ~ ~" % M,
        "scoreboard players set #done cc_city 1",
        tp_cmd("view", "@a"),
        "title @a times 10 80 20",
        "title @a subtitle " + text("Welcome to Claude Code City", "white"),
        "title @a title " + text("CLAUDE CODE", "gold", True),
        "tellraw @a " + text("[Claude Code City] Done! Try these:"),
        "tellraw @a " + text("  /function claudecity:view   - skyline viewing deck", "yellow"),
        "tellraw @a " + text("  /function claudecity:top    - top of the Claude Tower", "yellow"),
        "tellraw @a " + text("  /function claudecity:sign   - look at the CLAUDE CODE sign", "yellow"),
        "tellraw @a " + text("  /function claudecity:plaza  - street level at Claude Plaza", "yellow"),
        "tellraw @a " + text("  /function claudecity:night  - see the city lights", "yellow"),
        "tellraw @a " + text("  /function claudecity:day    - back to daytime", "yellow"),
    ]
    for name in VIEWS:
        files[name] = [tp_cmd(name)]
    files["night"] = ["time set midnight"]
    files["day"] = ["time set noon"]
    files["forget"] = [
        "# Stops tracking the city (keeps the buildings). Run this before building a second city.",
        "execute as %s at @s run forceload remove ~ ~" % M,
        "kill @e[type=marker,tag=cc_origin]",
    ]

    mcmeta = {"pack": {
        "description": "Claude Code City - a whole city with the Claude Tower and a giant CLAUDE CODE sign",
        "pack_format": 15,
        "supported_formats": [15, 121],
        "min_format": 15,
        "max_format": 121,
    }}

    os.makedirs(out_dir, exist_ok=True)
    zpath = os.path.join(out_dir, "ClaudeCodeCity.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("pack.mcmeta", json.dumps(mcmeta, indent=2))
        for folder in ("function", "functions"):          # 1.21+ and 1.20.x names
            for name, lines in files.items():
                zf.writestr("data/%s/%s/%s.mcfunction" % (NS, folder, name), "\n".join(lines) + "\n")
        for folder in ("function", "functions"):
            zf.writestr("data/minecraft/tags/%s/load.json" % folder,
                        json.dumps({"values": ["%s:load" % NS]}))
    with open(os.path.join(out_dir, "ops.json"), "w") as f:
        json.dump({"ops": b.ops, "views": VIEWS}, f)
    total_cmds = sum(len(s) for s in steps)
    total_blocks = sum(op_cost(o) for o in b.ops)
    print("steps=%d commands=%d blocks=%d -> %s" % (n, total_cmds, total_blocks, zpath))
    return zpath


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--debug", action="store_true", help="report every failed command with /say")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist"))
    a = ap.parse_args()
    make_pack(a.out, a.debug)
