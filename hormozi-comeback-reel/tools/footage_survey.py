#!/usr/bin/env python3
"""Survey source footage: timestamped contact sheets + continuous-shot spans (scene-cut detection).

  python3 footage_survey.py clip.mp4 [clip2.mp4 ...] [--every 2]

For each clip it writes review/sheet_<name>.jpg (one tile every N seconds, time-stamped) and prints the
continuous spans between hard cuts (ffmpeg scene score > 0.25). A shot used in the edit must sit inside
one span, otherwise a source cut appears mid-shot. Example output for the stage clip:
  [18.71–22.00] arms crossed  · [24.88–31.92] writing on the flip chart · [93.25–98.42] at the podium …
"""
import os, re, sys, subprocess, argparse

ap = argparse.ArgumentParser(); ap.add_argument("clips", nargs="+"); ap.add_argument("--every", type=float, default=2.0)
A = ap.parse_args()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(f"{ROOT}/review", exist_ok=True)
font = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
for clip in A.clips:
    name = os.path.splitext(os.path.basename(clip))[0]
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", clip],
                               capture_output=True, text=True).stdout)
    out = f"{ROOT}/review/sheet_{name}.jpg"
    label = f"drawtext=fontfile={font}:text='%{{pts\\:hms}}':x=4:y=4:fontsize=20:fontcolor=yellow:box=1:boxcolor=black@0.6"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", clip, "-vf",
                    f"fps=1/{A.every},scale=144:256,{label},tile=10x{max(1, int(dur / A.every / 10) + 1)}",
                    "-frames:v", "1", out])
    log = subprocess.run(["ffmpeg", "-i", clip, "-vf", "scale=180:320,select='gt(scene,0.25)',showinfo", "-an", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    cuts = [0.0] + [float(x) for x in re.findall(r"pts_time:([0-9.]+)", log)] + [dur]
    spans = [f"[{a:.2f}–{b:.2f}]" for a, b in zip(cuts, cuts[1:]) if b - a >= 1.0]
    print(f"== {name} ({dur:.1f}s) sheet: {out}\n  continuous spans ≥1 s: {' '.join(spans)}")
