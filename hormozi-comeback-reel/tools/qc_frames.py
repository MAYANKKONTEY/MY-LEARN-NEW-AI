#!/usr/bin/env python3
"""Pull frames from a rendered video at given times into one labelled sheet (cut-boundary / continuity QC).

  python3 qc_frames.py video.mp4 0.25,0.32,3.98,4.02,... [--out review/qc.jpg] [--w 180]

Checking frames either side of every cut catches caption overlaps, a shot starting a frame late, overlays
that linger, and transitions that collide (e.g. two words of the "FAILURE → REBUILD" stack overlapping).
"""
import os, argparse, subprocess
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser(); ap.add_argument("video"); ap.add_argument("times")
ap.add_argument("--out", default="review/qc.jpg"); ap.add_argument("--w", type=int, default=180)
A = ap.parse_args()
ts = [float(x) for x in A.times.split(",")]; w, h = A.w, A.w * 16 // 9
cols = min(8, len(ts)); rows = (len(ts) + cols - 1) // cols
sheet = Image.new("RGB", (w * cols, (h + 20) * rows), (40, 40, 40)); d = ImageDraw.Draw(sheet)
for i, t in enumerate(ts):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", A.video, "-frames:v", "1", "-vf", f"scale={w}:{h}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    x, y = (i % cols) * w, (i // cols) * (h + 20)
    sheet.paste(Image.frombytes("RGB", (w, h), raw), (x, y + 20)); d.text((x + 4, y + 4), f"{t:.2f}s", fill=(255, 220, 0))
os.makedirs(os.path.dirname(A.out) or ".", exist_ok=True); sheet.save(A.out, quality=88); print(A.out)
