#!/usr/bin/env python3
"""Audio QC for the mix (no listening required, but always listen too).

  python3 qc_audio.py [stems_dir] [--video final.mp4]

Checks:
  1. Integrated loudness / LRA / true peak of every stem and the mix (EBU R128 via ffmpeg ebur128).
  2. VO vs music vs SFX level in 2 s windows across the timeline.
  3. Speech-gated balance: average music level *while the voice is speaking* vs the voice (target ≈ 10–12 dB gap).
  4. Click check at every music edit point: max sample-to-sample jump within ±5 ms vs the 99.5th percentile
     of jumps just before it (ratio ≫ 1 on a quiet passage = a click, unless it is an intended drop transient).
  5. Linear-frequency spectrograms (log-frequency views can show fake horizontal bands; check linear before "fixing" a tone).
  6. Optional: A/V file audio vs mix.wav cross-correlation offset (should be 0 samples).
"""
import os, sys, argparse, subprocess
import numpy as np
from scipy import signal

ap = argparse.ArgumentParser(); ap.add_argument("stems", nargs="?", default=None); ap.add_argument("--video")
A = ap.parse_args()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ST = A.stems or f"{ROOT}/exports/stems"
SR = 48000
EDITS = [("drop1", 8.21), ("tape-stop", 18.34), ("piano2", 19.14), ("drop2", 29.58), ("lift", 40.014),
         ("stop/outro", 47.40), ("last chord", 55.58)]

def load(path, ch=1, extra=()):
    b = subprocess.run(["ffmpeg", "-v", "error", "-i", path, *extra, "-ac", str(ch), "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True).stdout
    x = np.frombuffer(b, np.float32); return x.reshape(-1, ch) if ch > 1 else x

for name in ["vo", "music", "sfx", "mix"]:
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", f"{ST}/{name}.wav", "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr.splitlines()
    print(f"{name:6s}", " ".join(l.strip() for l in log if l.strip().startswith(("I:", "LRA:", "Peak:"))))

v, m, s = load(f"{ST}/vo.wav"), load(f"{ST}/music.wav"), load(f"{ST}/sfx.wav")
db = lambda x: 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9)
print("\n2 s windows (dBFS RMS):")
row = ""
for t in range(0, int(len(v) / SR), 2):
    a, b = t * SR, (t + 2) * SR
    row += f"{t:02d}s V{db(v[a:b]):4.0f} M{db(m[a:b]):4.0f} S{db(s[a:b]):4.0f} | "
    if t % 10 == 8: print(" ", row); row = ""
vs = np.sqrt(np.convolve(v ** 2, np.ones(4800) / 4800, "same")); ms = np.sqrt(np.convolve(m ** 2, np.ones(4800) / 4800, "same"))
act = vs > 10 ** (-30 / 20)
print(f"\nwhile speaking: VO {20 * np.log10(vs[act].mean()):.1f} dB, music {20 * np.log10(ms[act].mean()):.1f} dB "
      f"-> gap {20 * np.log10(vs[act].mean() / ms[act].mean()):.1f} dB")

mus = load(f"{ST}/music_edit_unducked.wav") if os.path.exists(f"{ST}/music_edit_unducked.wav") else m
print("\nedit-point click check:")
for name, t in EDITS:
    i = int(t * SR); w = mus[max(0, i - 240): i + 240]; ref = mus[max(0, i - 24000): i - 2400]
    jump = np.abs(np.diff(w)).max(); typ = np.percentile(np.abs(np.diff(ref)), 99.5) if len(ref) > 10 else 0
    print(f"  {name:11s} {t:6.2f}s jump {jump:.4f} vs local p99.5 {typ:.4f} (ratio {jump / (typ + 1e-9):.1f})")

os.makedirs(f"{ROOT}/review", exist_ok=True)
for name in ["mix", "music"]:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{ST}/{name}.wav", "-lavfi",
                    "showspectrumpic=s=1800x360:legend=0:scale=log:fscale=lin:stop=5000", f"{ROOT}/review/spectrum_{name}.png"])
print(f"\nspectrograms -> {ROOT}/review/spectrum_mix.png, spectrum_music.png")

if A.video:
    a = load(A.video, extra=("-vn",)); b = load(f"{ST}/mix.wav")
    seg = slice(5 * SR, 15 * SR)
    c = signal.correlate(a[seg], b[seg], mode="full", method="fft"); lag = int(np.argmax(c) - (len(b[seg]) - 1))
    print(f"video audio vs mix.wav offset: {lag} samples ({lag / 48:.2f} ms)")
