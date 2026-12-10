#!/usr/bin/env python3
"""Greedy-mesh the Claude Code City voxels into a few big quads (much faster to
render than one cube per block). Writes stage/mesh.js."""
import base64, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "claude-code-city", "preview"))
OPS = os.path.join(HERE, "..", "claude-code-city", "dist", "ops.json")

# reuse the palette / classification from the preview simulator
import importlib.util
spec = importlib.util.spec_from_file_location("simcfg", os.path.join(HERE, "..", "claude-code-city", "preview", "simulate.py"))
src = open(os.path.join(HERE, "..", "claude-code-city", "preview", "simulate.py")).read()
cfg_src = src.split("names = [\"air\"]")[0]          # only the constants part
cfg = {"__file__": os.path.join(HERE, "..", "claude-code-city", "preview", "simulate.py"), "sys": sys}
exec(cfg_src, cfg)
COLORS, FLOWER, TRANSPARENT, GLOW = cfg["COLORS"], cfg["FLOWER"], cfg["TRANSPARENT"], cfg["GLOW"]
X0, X1, Y0, Y1, Z0, Z1 = cfg["X0"], cfg["X1"], cfg["Y0"], cfg["Y1"], cfg["Z0"], cfg["Z1"]
NX, NY, NZ = X1 - X0 + 1, Y1 - Y0 + 1, Z1 - Z0 + 1
THIN = {"spruce_fence", "andesite_wall", "iron_bars", "end_rod", "lightning_rod"}

names = ["air"]; index = {"air": 0}


def bid(block):
    n = block.split("[")[0].replace("minecraft:", "")
    if n not in index:
        index[n] = len(names); names.append(n)
    return index[n]


grid = np.zeros((NX, NY, NZ), dtype=np.uint8)
grid[:, 0:3, :] = bid("grass_block")
for op in json.load(open(OPS))["ops"]:
    b = bid(op["block"])
    if op["kind"] == "fill":
        x1, y1, z1, x2, y2, z2 = op["box"]
        sl = (slice(x1 - X0, x2 - X0 + 1), slice(y1 - Y0, y2 - Y0 + 1), slice(z1 - Z0, z2 - Z0 + 1))
        if op["mode"] == "keep":
            reg = grid[sl]; reg[reg == 0] = b
        else:
            grid[sl] = b
    else:
        x, y, z = op["pos"]; grid[x - X0, y - Y0, z - Z0] = b

skip = np.array([COLORS.get(n, "#ff00ff") is None for n in names])
trans = np.array([n in TRANSPARENT for n in names])
thin = np.array([n in THIN or n in FLOWER for n in names])
glow = np.array([n in GLOW for n in names])
opaque = ~skip[grid] & ~trans[grid] & ~thin[grid] & (grid != 0)
glassm = trans[grid] & (grid != 0)


def greedy(mask_ids):
    """mask_ids: 2D array of ids (0 = no face). Returns list of (r0, c0, h, w, id)."""
    used = np.zeros(mask_ids.shape, dtype=bool)
    out = []
    R, C = mask_ids.shape
    rows = np.nonzero(mask_ids.any(axis=1))[0]
    for r in rows:
        row = mask_ids[r]
        c = 0
        nz = np.nonzero((row != 0) & ~used[r])[0]
        i = 0
        while i < len(nz):
            c0 = nz[i]
            if used[r, c0]:
                i += 1; continue
            v = row[c0]
            c1 = c0
            while c1 + 1 < C and row[c1 + 1] == v and not used[r, c1 + 1]:
                c1 += 1
            h = 1
            while r + h < R and np.all(mask_ids[r + h, c0:c1 + 1] == v) and not used[r + h, c0:c1 + 1].any():
                h += 1
            used[r:r + h, c0:c1 + 1] = True
            out.append((r, c0, h, c1 - c0 + 1, v))
            i += 1
    return out


def faces(solid_mask, block_mask_for_neighbor):
    """Yield quads (4 corner points, normal, id) for faces of solid voxels whose
    neighbour in that direction is not in block_mask_for_neighbor."""
    quads = []
    ids = np.where(solid_mask, grid, 0)
    for axis in range(3):
        for sign in (1, -1):
            nb = np.zeros_like(block_mask_for_neighbor)
            if sign == 1:
                sl_dst = [slice(None)] * 3; sl_src = [slice(None)] * 3
                sl_dst[axis] = slice(0, -1); sl_src[axis] = slice(1, None)
            else:
                sl_dst = [slice(None)] * 3; sl_src = [slice(None)] * 3
                sl_dst[axis] = slice(1, None); sl_src[axis] = slice(0, -1)
            nb[tuple(sl_dst)] = block_mask_for_neighbor[tuple(sl_src)]
            exposed = np.where(nb, 0, ids)
            n = grid.shape[axis]
            for k in range(n):
                sl = [slice(None)] * 3; sl[axis] = k
                m = exposed[tuple(sl)]
                if not m.any():
                    continue
                ax = [a for a in range(3) if a != axis]   # 2D array dims (ax[0], ax[1])
                for r0, c0, h, w, v in greedy(m):
                    plane = k + (1 if sign == 1 else 0)
                    def P(a, b):
                        p = [0, 0, 0]; p[axis] = plane; p[ax[0]] = a; p[ax[1]] = b
                        return p
                    corners = [P(r0, c0), P(r0 + h, c0), P(r0 + h, c0 + w), P(r0, c0 + w)]
                    nrm = [0, 0, 0]; nrm[axis] = sign
                    quads.append((corners, nrm, v))
    return quads


def pack(quads):
    pos, nrm, col = [], [], []
    for corners, n, v in quads:
        # winding so the face points along n
        a, b, c, d = corners
        e1 = np.subtract(b, a); e2 = np.subtract(c, a)
        if np.dot(np.cross(e1, e2), n) < 0:
            a, b, c, d = a, d, c, b
        for p in (a, b, c, a, c, d):
            pos += [p[0] + X0, p[1] + Y0, p[2] + Z0]
            nrm += n
            col.append(int(v))
    return (np.array(pos, dtype=np.int16), np.array(nrm, dtype=np.int8), np.array(col, dtype=np.uint8))


solid_nb = opaque.copy()
oq = faces(opaque, solid_nb)
gq = faces(glassm, opaque | glassm)
print("opaque quads", len(oq), "glass quads", len(gq))
o_glow = [q for q in oq if glow[q[2]]]
o_norm = [q for q in oq if not glow[q[2]]]
g_glow = [q for q in gq if glow[q[2]]]
g_norm = [q for q in gq if not glow[q[2]]]
out = {}
for key, qs in (("solid", o_norm), ("glow", o_glow), ("glass", g_norm), ("glassGlow", g_glow)):
    p, n, c = pack(qs)
    out[key] = {"pos": base64.b64encode(p.tobytes()).decode(), "nrm": base64.b64encode(n.tobytes()).decode(),
                "col": base64.b64encode(c.tobytes()).decode(), "count": len(c)}
# thin pieces stay as small instanced posts
tx, ty, tz = np.nonzero(thin[grid] & (grid != 0))
tid = grid[tx, ty, tz]
out["thin"] = {"pos": base64.b64encode(np.stack([tx + X0, ty + Y0, tz + Z0], 1).astype(np.int16).ravel().tobytes()).decode(),
               "ids": base64.b64encode(tid.astype(np.uint8).tobytes()).decode(), "count": int(len(tid))}
out["palette"] = [COLORS.get(n, "#ff00ff") or "#000000" for n in names]
out["names"] = names
out["glowIds"] = [int(g) for g in glow]
open(os.path.join(HERE, "stage", "mesh.js"), "w").write("window.MESH=" + json.dumps(out) + ";\n")
print({k: out[k]["count"] for k in ("solid", "glow", "glass", "glassGlow", "thin")},
      os.path.getsize(os.path.join(HERE, "stage", "mesh.js")) // 1024, "KB")
