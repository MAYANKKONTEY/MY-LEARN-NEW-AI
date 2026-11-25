#!/usr/bin/env python3
"""Preview candidate crop windows on the source footage before committing them to render.py's SHOTS.

The source clips have burned-in captions (≈44–52 % of frame height on the stage/Q&A clips, ≈61–66 % on the
desk clip). Each crop must stay ABOVE that band. This draws every candidate crop on its source frame and
tiles them into review/crops.jpg so the caption band can be checked by eye.

  python3 shots_preview.py
"""
import os, subprocess
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOOT = f"{ROOT}/assets/footage/"
SRC = {"stage": FOOT + "Hormozi_StageTalk_PurpleSet.mp4", "qa": FOOT + "Hormozi_QandA_NavySet.mp4",
       "desk": FOOT + "Hormozi_Desk_WhiteStudio.mp4"}
# name, source, time (s), crop (x, y, w, h) in 1440x2560 source pixels
CANDIDATES = [("F1", "stage", 19.0, (150, 0, 1060, 1158)), ("F2", "desk", 76.5, (217, 380, 1006, 1100)),
              ("F3", "qa", 38.5, (200, 0, 1000, 1092)), ("F4", "qa", 50.0, (180, 0, 1050, 1147)),
              ("F5", "stage", 27.0, (280, 0, 960, 1048)), ("F6", "qa", 31.0, (120, 0, 1098, 1200)),
              ("F7", "stage", 47.5, (200, 0, 1060, 1158)), ("F8", "qa", 75.5, (150, 0, 1060, 1158)),
              ("F10", "stage", 60.0, (250, 0, 1060, 1158)), ("F11", "stage", 95.0, (150, 0, 1060, 1158))]
os.makedirs(f"{ROOT}/review", exist_ok=True)
tiles = []
for name, src, t, (x, y, w, h) in CANDIDATES:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", SRC[src], "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    im = Image.frombytes("RGB", (1440, 2560), raw); d = ImageDraw.Draw(im)
    d.rectangle([x, y, x + w, y + h], outline=(0, 255, 0), width=8); d.text((20, 20), name, fill=(255, 255, 0))
    tiles.append(im.resize((288, 512)))
cols = 5
sheet = Image.new("RGB", (288 * cols, 512 * ((len(tiles) + cols - 1) // cols)))
for i, tile in enumerate(tiles): sheet.paste(tile, ((i % cols) * 288, (i // cols) * 512))
sheet.save(f"{ROOT}/review/crops.jpg", quality=85); print(f"{ROOT}/review/crops.jpg")
