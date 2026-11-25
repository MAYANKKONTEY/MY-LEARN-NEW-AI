#!/usr/bin/env python3
"""Soundtrack for The Comeback: music + sound design + VO chain + mix.

  python3 audio.py                 -> music = client track "A Good Man with a Broken Heart", re-cut on its bar grid (music_track.py)
  python3 audio.py --music synth   -> music = original synthesised score (no licence needed)
Sound effects are synthesised (no samples).
Layers (written to exports/stems/):
  vo.wav     processed voiceover (EQ, de-ess, compression)            -> always dominant
  music.wav  score: dark drone -> storytelling plucks -> tension pulse -> rise -> build -> resolution
  sfx.wav    impacts, whooshes, risers, ticks, heartbeat, debris
  mix.wav    VO + ducked music + SFX, loudness-normalised to -14 LUFS / -1 dBTP
"""
import numpy as np, subprocess, json, os
from scipy import signal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR, DUR = 48000, 60.0
N = int(SR * DUR)
rng = np.random.default_rng(5)
T = json.load(open(f"{ROOT}/project/timing.json"))
OUT = f"{ROOT}/exports/stems"; os.makedirs(OUT, exist_ok=True)

def wt(word, after=0.0):
    for w in T["words"]:
        if w["w"].lower().strip(".,") == word and w["s"] >= after: return w["s"]
    raise KeyError(word)

# ---------------------------------------------------------------- primitives
def ta(d): return (np.arange(int(d * SR)) / SR).astype(np.float32)
def noise(d): return rng.standard_normal(int(d * SR)).astype(np.float32)
def filt(x, fc, kind="low", order=2):
    sos = signal.butter(order, fc, kind, fs=SR, output="sos"); return signal.sosfilt(sos, x, axis=0).astype(np.float32)
def hz(n):
    names = {"C": -9, "C#": -8, "Db": -8, "D": -7, "D#": -6, "Eb": -6, "E": -5, "F": -4, "F#": -3, "Gb": -3,
             "G": -2, "G#": -1, "Ab": -1, "A": 0, "A#": 1, "Bb": 1, "B": 2}
    p, o = n[:-1], int(n[-1]); return 440.0 * 2 ** ((names[p] + (o - 4) * 12) / 12)

def place(buf, x, t0, gain=1.0, pan=0.0):
    if x.ndim == 1:
        a = (pan + 1) * np.pi / 4; x = np.stack([x * np.cos(a), x * np.sin(a)], 1) * 1.4142
    i = int(round(t0 * SR))
    if i < 0: x, i = x[-i:], 0
    j = min(N, i + len(x))
    if j > i: buf[i:j] += x[: j - i] * gain

def sweep(x, f_of_p, kind="band", width=0.8, block=256):
    """Time-varying 2nd-order filter (cutoff/centre follows f_of_p(progress 0..1))."""
    y = np.zeros_like(x); zi = None
    for i in range(0, len(x), block):
        fc = float(np.clip(f_of_p(i / len(x)), 40, SR * 0.45))
        if kind == "band":
            sos = signal.butter(1, [fc / (1 + width), min(fc * (1 + width), SR * 0.47)], "band", fs=SR, output="sos")
        else:
            sos = signal.butter(2, fc, kind, fs=SR, output="sos")
        if zi is None: zi = np.zeros((sos.shape[0], 2))
        y[i:i + block], zi = signal.sosfilt(sos, x[i:i + block], zi=zi)
    return y

def make_ir(rt=2.6, pre=0.02, damp=5000):
    n = int(rt * 1.3 * SR); t = np.arange(n) / SR
    env = np.exp(-6.9 * t / rt)
    ir = np.stack([filt(rng.standard_normal(n).astype(np.float32), damp) * env,
                   filt(rng.standard_normal(n).astype(np.float32), damp) * env], 1)
    ir = np.concatenate([np.zeros((int(pre * SR), 2), np.float32), ir]); return ir / np.abs(ir).sum(0).max() * 6
IR_HALL, IR_ROOM = make_ir(3.2, 0.03, 4200), make_ir(1.1, 0.01, 6000)
def reverb(x, ir, wet=0.35):
    if x.ndim == 1: x = np.stack([x, x], 1)
    w = np.stack([signal.fftconvolve(x[:, k], ir[:, k])[: len(x)] for k in range(2)], 1)
    return (x * (1 - wet) + w * wet).astype(np.float32)

def env_ar(n, att, rel):
    e = np.ones(n, np.float32); a, r = int(att * SR), int(rel * SR)
    if a: e[:a] = np.linspace(0, 1, a) ** 2
    if r: e[-r:] *= np.linspace(1, 0, r) ** 1.5
    return e

# ---------------------------------------------------------------- instruments
def pad_note(f, d, cutoff=1200, att=1.2, rel=1.6, voices=3, det=0.0045):
    t = ta(d + rel); y = np.zeros_like(t)
    for v in range(voices):
        fv = f * (1 + det * (v - (voices - 1) / 2)); ph = rng.random() * 6.283
        for k in range(1, int(min(28, cutoff * 1.6 / fv)) + 1):
            y += np.sin(6.2832 * k * fv * t + ph * k).astype(np.float32) / k / (1 + (k * fv / cutoff) ** 2)
    y += 0.6 * np.sin(6.2832 * f * t)                       # body
    return (y * env_ar(len(t), att, rel) / voices * 0.5).astype(np.float32)

def pluck(f, d=3.0, tau=0.9, hard=1.0):
    t = ta(d)
    y = (np.sin(6.2832 * f * t) * np.exp(-t / tau) + 0.35 * hard * np.sin(6.2832 * 2 * f * t) * np.exp(-t / (tau * .45))
         + 0.12 * hard * np.sin(6.2832 * 3.003 * f * t) * np.exp(-t / (tau * .3)))
    y[: int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
    y += filt(noise(d), 1800) * np.exp(-t / 0.012) * 0.06 * hard
    return y.astype(np.float32)

def arp_note(f, d=0.6, tau=0.22):
    t = ta(d); y = np.zeros_like(t)
    for k in range(1, 14):
        y += np.sin(6.2832 * k * f * t) / k * np.exp(-t / (tau / (1 + 0.45 * k)))
    y[: int(0.003 * SR)] *= np.linspace(0, 1, int(0.003 * SR)); return (y * 0.6).astype(np.float32)

def kick(g=1.0):
    t = ta(0.7); f = 44 + 80 * np.exp(-t / 0.035); ph = 6.2832 * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-t / 0.3) + filt(noise(0.7), 3000, "high") * np.exp(-t / 0.004) * 0.25
    return (np.tanh(y * 1.6) * g).astype(np.float32)

def tom(f0=92):
    t = ta(0.9); f = f0 * (1 + 0.6 * np.exp(-t / 0.05)); ph = 6.2832 * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-t / 0.42) + filt(noise(0.9), 900) * np.exp(-t / 0.06) * 0.35
    return np.tanh(y * 1.3).astype(np.float32)

def snare():
    t = ta(0.5)
    y = sweep(noise(0.5), lambda p: 2600, "band", 0.9) * np.exp(-t / 0.11) + 0.4 * np.sin(6.2832 * 185 * t) * np.exp(-t / 0.07)
    return y.astype(np.float32)

def boom(size=1.0):
    d = 1.2 + 2.8 * size; t = ta(d)
    f = 34 + 66 * np.exp(-t / (0.10 + 0.06 * size)); ph = 6.2832 * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-t / (0.45 + 0.9 * size))
    y += sweep(noise(d), lambda p: 1400 * (1 - p) + 120, "band", 1.2) * np.exp(-t / (0.05 + 0.05 * size)) * 0.9
    if size > 0.7:                                                       # metallic body on the big hits
        for fr, a in [(196, .12), (311, .08), (467, .06), (743, .04), (1187, .025)]:
            y += a * np.sin(6.2832 * fr * t + rng.random() * 6) * np.exp(-t / 1.1)
    return np.tanh(y * 1.5).astype(np.float32)

def whoosh(d=0.6, f0=350, f1=2800, f2=500):
    t = ta(d); p = t / d
    x = sweep(noise(d), lambda q: f0 * (f1 / f0) ** min(q * 1.8, 1) if q < 0.55 else f1 * (f2 / f1) ** ((q - 0.55) / 0.45), "band", 0.7)
    return (x * np.sin(np.pi * p) ** 2.2 * 0.9).astype(np.float32)

def riser(d=2.0, f0=180, f1=1600):
    t = ta(d); p = t / d
    x = sweep(noise(d), lambda q: 300 * (9000 / 300) ** q, "high") * 0.5
    x += np.sin(6.2832 * np.cumsum(f0 * (f1 / f0) ** p) / SR) * 0.25
    x += np.sin(6.2832 * np.cumsum(f0 * 1.5 * (f1 / f0) ** p) / SR) * 0.12
    return (x * p ** 2.2).astype(np.float32)

def tick(f=2400, g=1.0):
    t = ta(0.08)
    return ((np.sin(6.2832 * f * t) * np.exp(-t / 0.007) + filt(noise(0.08), 4000, "high") * np.exp(-t / 0.002) * 0.4) * g).astype(np.float32)

def pop(g=1.0):
    t = ta(0.12); f = 600 + 600 * np.exp(-t / 0.012); ph = 6.2832 * np.cumsum(f) / SR
    return (np.sin(ph) * np.exp(-t / 0.035) * g).astype(np.float32)

def thump(f=52, g=1.0):
    t = ta(0.4); return (np.sin(6.2832 * f * t) * np.exp(-t / 0.13) * (1 - np.exp(-t / 0.004)) * g).astype(np.float32)

def crack():
    t = ta(0.5)
    return (filt(noise(0.5), 1200, "high") * np.exp(-t / 0.025) * 0.8 + boom(0.25)[: len(t)] * 0.6).astype(np.float32)

def shimmer(d=3.0, notes=("D5", "A5", "D6", "F#6")):
    t = ta(d); y = np.zeros_like(t)
    for n in notes:
        f = hz(n); y += np.sin(6.2832 * f * t + rng.random() * 6) * (0.5 + 0.5 * np.sin(6.2832 * (0.7 + rng.random()) * t))
    return (y * np.exp(-t / (d * 0.35)) * (1 - np.exp(-t / 0.05)) * 0.15).astype(np.float32)

def reverse_swell(d=1.3, size=0.8):
    x = reverb(boom(size), IR_HALL, 0.8)[:, 0]
    x = x[: int(d * SR)][::-1].copy(); return (x / (np.abs(x).max() + 1e-9) * 0.8).astype(np.float32)

# ---------------------------------------------------------------- score (original synthesized version, --music synth)
def synth_score():
    mus = np.zeros((N, 2), np.float32)
    def chord(notes, t0, t1, gain, cutoff=1200, att=1.2, rel=1.6, spread=0.5):
        for i, n in enumerate(notes):
            pan = spread * ((i / max(1, len(notes) - 1)) * 2 - 1)
            place(mus, pad_note(hz(n), t1 - t0, cutoff, att, rel), t0, gain, pan)

    # hook: dark drone
    chord(["D1", "D2", "A2"], 0.0, 6.3, 0.22, 380, 0.4, 1.0)
    chord(["D1", "D2", "A2", "D3"], 6.1, 9.3, 0.20, 300, 0.05, 0.6)
    # beginning: storytelling plucks over a soft bed (Dm - Bb - F - C)
    prog_b = [(["D2", "A2", "F3"], ["D4", "F4", "A4", "F4"]), (["Bb1", "F2", "D3"], ["D4", "F4", "Bb4", "F4"]),
              (["F2", "C3", "A3"], ["C4", "F4", "A4", "F4"]), (["C2", "G2", "E3"], ["C4", "E4", "G4", "E4"])]
    t, step = 9.15, 0.357
    for rep in range(2):
        for bed, arp in prog_b:
            if t >= 19.2: break
            chord(bed, t, min(t + 2.6, 19.5), 0.10, 900, 0.5, 1.0)
            for k in range(8):
                tt = t + k * step
                if tt < 19.1: place(mus, pluck(hz(arp[k % 4]), 2.5, 0.75, 0.8), tt, 0.10 * (1.0 if k % 4 == 0 else 0.7), 0.25 * ((k % 4) - 1.5) / 1.5)
            t += 2.6
    # struggle: low tension pad + wind (heartbeat lives in sfx)
    chord(["D1", "D2", "A2", "Eb3"], 19.4, 29.5, 0.16, 320, 1.0, 0.25)
    w = filt(noise(10.3), 700) * 0.05
    place(mus, w * env_ar(len(w), 1.5, 0.3), 19.3, 1.0, -0.2)
    # turning point + comeback: 100.7 bpm grid, downbeat on the flash (29.62) and on the chart cut (39.15)
    BEAT = (39.15 - 29.62) / 16
    tp = [(["F2", "C3", "A3", "F4"], "F"), (["C2", "G2", "E3", "C4"], "C"), (["D2", "A2", "F3", "D4"], "Dm"), (["Bb1", "F2", "D3", "Bb3"], "Bb")]
    arps = {"F": ["F3", "A3", "C4", "A3"], "C": ["C3", "G3", "E4", "G3"], "Dm": ["D3", "A3", "F4", "A3"], "Bb": ["Bb2", "F3", "D4", "F3"]}
    for ci in range(4):
        t0 = 29.62 + ci * 8 * BEAT; t1 = min(t0 + 8 * BEAT, 47.4)
        notes, name = tp[ci]
        build = ci >= 2
        chord(notes, t0, t1, 0.13 if not build else 0.15, 1300 if not build else 2000, 0.3, 0.8)
        place(mus, pad_note(hz(notes[0]) / 2, t1 - t0, 300, 0.05, 0.5, 1), t0, 0.22)       # bass
        n16 = int((t1 - t0) / (BEAT / 2))
        for k in range(n16):                                                                 # 8th-note arp
            tt = t0 + k * BEAT / 2
            if tt >= t1: break
            g = (0.05 + 0.05 * (k / n16)) if not build else 0.075
            place(mus, arp_note(hz(arps[name][k % 4]) * (2 if build else 1), 0.6, 0.18 if not build else 0.26), tt, g, 0.3 * (1 if k % 2 else -1))
    # drums in the comeback (39.15 -> 47.4)
    k = 0
    while 39.15 + k * BEAT < 47.3:
        tb = 39.15 + k * BEAT
        place(mus, kick(), tb, 0.24)
        if k % 4 == 2: place(mus, reverb(snare(), IR_ROOM, 0.3)[:, 0], tb, 0.16, 0.1)
        if k % 4 == 3: place(mus, tom(78), tb + BEAT / 2, 0.20, -0.3)
        if k % 2 == 1: place(mus, filt(noise(0.06), 7000, "high") * np.exp(-ta(0.06) / 0.015), tb + BEAT / 2, 0.05, 0.4)
        k += 1
    # lesson / ending: Bb - F - Gm - A -> D major on "build again"
    tb = wt("build", 54)
    for notes, t0, t1, g in [(["Bb1", "F2", "D3", "F3"], 47.3, 49.6, .13), (["F2", "C3", "A3"], 49.5, 52.2, .12),
                             (["G2", "D3", "Bb3"], 52.1, 53.85, .12), (["A2", "E3", "C#4"], 53.75, tb + 0.02, .12)]:
        chord(notes, t0, t1, g, 900, 0.8, 0.9)
    chord(["D2", "A2", "D3", "F#3", "A3", "D4"], tb, 59.6, 0.15, 1500, 0.08, 2.4)
    for n, tt in [("D4", wt("losing")), ("F4", wt("doesn't")), ("A4", wt("finished")), ("Bb4", wt("better")), ("A4", wt("you", 54.5))]:
        place(mus, pluck(hz(n), 3.0, 1.1, 0.6), tt, 0.12, 0.15)
    place(mus, shimmer(4.5), tb, 1.0, 0.0)
    mus = reverb(mus, IR_HALL, 0.32)

    return mus

# ---------------------------------------------------------------- music
import argparse, sys
ap = argparse.ArgumentParser(); ap.add_argument("--music", choices=["track", "synth"], default="track")
MUSIC = ap.parse_args().music
fade = np.ones(N, np.float32); fi = int(58.6 * SR); fade[fi:] = np.linspace(1, 0, N - fi) ** 1.6
TRACK = f"{ROOT}/assets/music/A_Good_Man_with_a_Broken_Heart_source.wav"
if MUSIC == "track":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import music_track
    mus, MARKS = music_track.build(TRACK, N)
else:
    mus = synth_score() * fade[:, None]; MARKS = {}

# ---------------------------------------------------------------- sound design
sfx = np.zeros((N, 2), np.float32)
place(sfx, reverb(boom(0.9), IR_HALL, 0.35), 0.05, 0.55)                       # cold open impact
place(sfx, whoosh(1.2, 500, 5000, 1500), 0.5, 0.10, -0.5)                      # light sweep air
place(sfx, whoosh(0.5, 200, 900, 300), 3.82, 0.12)                             # into B&W close-up
place(sfx, reverb(boom(0.45), IR_HALL, 0.3), wt("lost"), 0.40)                 # LOST
place(sfx, reverse_swell(1.15, 0.9), wt("twice") - 1.15, 0.30)                 # swell into TWICE
place(sfx, reverb(boom(1.0), IR_HALL, 0.4), wt("twice"), 0.62 if MUSIC == "track" else 0.75)  # TWICE (+ the music drop)
place(sfx, whoosh(0.55, 300, 3500, 700), 8.95, 0.22, 0.4)                      # into timeline
for tt in [wt("23"), wt("consulting"), wt("first")]: place(sfx, tick(2200), tt, 0.10)
place(sfx, whoosh(0.8, 250, 1800, 400), 12.9, 0.12, 0.6)                       # timeline pan
place(sfx, tick(2000), wt("opened") + 0.0, 0.10)
for i in range(5): place(sfx, pop(), wt("multiple", 12) + i * 0.085, 0.10, -0.4 + i * 0.2)
place(sfx, whoosh(0.8, 250, 2000, 400), 16.72, 0.14, 0.6)                      # back to timeline
place(sfx, tick(1900), wt("26"), 0.11)
place(sfx, reverb(crack(), IR_ROOM, 0.3), wt("lost", 18), 0.45)              # line snaps
for i in range(9): place(sfx, tick(3000 + rng.random() * 2500, 0.6), wt("lost", 18) + 0.25 + i * 0.07 + rng.random() * 0.05, 0.05, rng.random() - 0.5)
place(sfx, reverb(boom(0.6), IR_HALL, 0.4), 19.55, 0.40)                       # enter the struggle
if MUSIC == "track":                                                            # heartbeat locked to the track's grid
    beats = [19.22 + k * 1.30422 for k in range(6)] + [27.05 + k * 0.65211 for k in range(4)]
else:
    beats, hb = [], 19.9
    while hb < 29.2: beats.append(hb); hb += 1.0 if hb < 26 else 0.85
for hb in beats:
    gg = 0.5 + 0.5 * min(1, (hb - 19.2) / 8)
    place(sfx, thump(52, gg), hb, 0.55); place(sfx, thump(46, gg * 0.7), hb + 0.17, 0.55)
for i in range(22):                                                             # gyms popping in
    place(sfx, pop(0.7), wt("launched") + 0.08 + i * 0.045 + rng.random() * 0.03, 0.05, rng.random() * 1.4 - 0.7)
place(sfx, reverb(boom(0.7), IR_HALL, 0.35), wt("setback") - 0.03, 0.55)       # setback
for i in range(16):                                                             # debris
    place(sfx, tick(1500 + rng.random() * 3000, 0.7), wt("setback") + 0.15 + i * 0.05 + rng.random() * 0.06, 0.06, rng.random() * 1.6 - 0.8)
place(sfx, riser(1.95), 29.62 - 1.95, 0.42)                                     # build into the turn
place(sfx, reverb(boom(1.0), IR_HALL, 0.45), 29.62, 0.70)                       # the turn (flash)
place(sfx, reverb(shimmer(3.0, ("E5", "B5", "E6", "G6") if MUSIC == "track" else ("F5", "C6", "F6", "A6")), IR_HALL, 0.5), 29.62, 0.9)
place(sfx, reverb(boom(0.35), IR_HALL, 0.3), wt("gym", 30), 0.30)              # GYM LAUNCH
place(sfx, whoosh(0.6, 300, 2600, 600), 31.75, 0.18, -0.5)                     # into diagram
place(sfx, whoosh(0.35, 1500, 5000, 2500), wt("gyms", 32) + 0.1, 0.10, 0.5)    # strike-through
for tt in [wt("owners") - 0.2, 34.95, wt("licensing"), wt("licensing") + 0.42]:
    place(sfx, tick(1800, 0.9), tt, 0.10); place(sfx, whoosh(0.3, 600, 2400, 900), tt - 0.12, 0.05)
place(sfx, reverb(boom(0.5), IR_HALL, 0.4), wt("everything", 37), 0.40)        # everything changed
place(sfx, reverse_swell(0.9, 0.6), wt("everything", 37) - 0.9, 0.18)
place(sfx, whoosh(0.45, 300, 3000, 600), 39.0, 0.16, 0.4)
place(sfx, reverb(boom(0.4), IR_HALL, 0.3), wt("millions", 39), 0.30)          # MILLIONS
place(sfx, whoosh(0.3, 400, 3500, 800), 41.5, 0.12, -0.6)                      # fast cuts
place(sfx, whoosh(0.3, 400, 3500, 800), 42.15, 0.12, 0.6)
for i in range(3): place(sfx, whoosh(0.35, 800, 4500, 1200), wt("expanded") - 0.1 + i * 0.16, 0.07, 0.6 - i * 0.3)
place(sfx, whoosh(0.4, 500, 4000, 900), 44.2, 0.14, -0.6)
place(sfx, riser(1.4, 220, 1800), wt("acquisition") - 1.4, 0.28)
place(sfx, reverb(boom(0.85), IR_HALL, 0.45), wt("acquisition"), 0.55)          # ACQUISITION.COM
place(sfx, reverse_swell(0.8, 0.5), 47.4 - 0.8, 0.14)                           # into the lesson
if MUSIC == "track": place(sfx, reverb(boom(0.45), IR_HALL, 0.5), 47.40, 0.30)  # the beat stops
place(sfx, reverb(boom(0.6), IR_HALL, 0.6), wt("build", 54), 0.42)              # BUILD AGAIN
sfx *= fade[:, None]

# ---------------------------------------------------------------- voice
VO_IN = f"{ROOT}/assets/vo/VO_edited_tightened.wav"
chain = ("highpass=f=75,equalizer=f=220:t=q:w=1.0:g=-2,equalizer=f=3200:t=q:w=1.2:g=2.5,"
         "equalizer=f=9000:t=h:w=0.7:g=1.5,deesser=i=0.4:m=0.5:f=0.5,"
         "acompressor=threshold=-22dB:ratio=3:attack=8:release=140:makeup=4,"
         "loudnorm=I=-16:TP=-2:LRA=7")
pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", VO_IN, "-af", chain, "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"],
                     capture_output=True).stdout
v = np.frombuffer(pcm, np.float32)
vo = np.zeros((N, 2), np.float32); place(vo, v, T["vo_offset"], 1.0, 0.0)
vo /= 1.4142                                                                     # centre-pan compensation

# ducking: 3-band. Mids (where the voice lives) dip ~10 dB under speech, lows/highs ~5 dB, so the
# music keeps its weight and air while the narration stays on top. Attack 40 ms, release 320 ms.
fr = 1000                                                           # envelope rate (Hz)
x = np.abs(vo[:, 0]).reshape(-1, SR // fr).max(1)
x = x / (np.percentile(x[x > 1e-4], 90) + 1e-9)
tgt = np.clip((20 * np.log10(x + 1e-6) + 30) / 18, 0, 1)            # ~-30 dB rel -> 0, ~-12 dB rel -> 1
env, a_up, a_dn = np.zeros_like(tgt), 1 - np.exp(-1 / (0.040 * fr)), 1 - np.exp(-1 / (0.320 * fr))
for i in range(1, len(tgt)):
    c = a_up if tgt[i] > env[i - 1] else a_dn
    env[i] = env[i - 1] + c * (tgt[i] - env[i - 1])
d = np.interp(np.arange(N) / SR, np.arange(len(env)) / fr, env).astype(np.float32)
lo = signal.sosfiltfilt(signal.butter(4, 250, "low", fs=SR, output="sos"), mus, axis=0).astype(np.float32)
hi = signal.sosfiltfilt(signal.butter(4, 4500, "high", fs=SR, output="sos"), mus, axis=0).astype(np.float32)
mid = mus - lo - hi
DEPTH = {"low": 0.45, "mid": 0.68, "high": 0.50}
music = (lo * (1 - DEPTH["low"] * d)[:, None] + mid * (1 - DEPTH["mid"] * d)[:, None] + hi * (1 - DEPTH["high"] * d)[:, None])

def save(name, x):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-c:a", "pcm_s24le", f"{OUT}/{name}"], input=np.ascontiguousarray(x, np.float32).tobytes())

# level the beds relative to the voice, then sum
def lufs(x):
    log = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", "ebur128", "-f", "null", "-"],
                         input=np.ascontiguousarray(x, np.float32).tobytes(), capture_output=True).stderr.decode()
    return float(log.rsplit("I:", 1)[1].split("LUFS")[0])
lv, lm, ls = lufs(vo), lufs(music), lufs(sfx)
music *= 10 ** (((lv - (12.0 if MUSIC == "track" else 13.0)) - lm) / 20)   # music bed ~12 LU under the voice (integrated, post-duck)
sfx *= 10 ** (((lv - 11.0) - ls) / 20)          # effects ~11 LU under (they are short and punchy)
save("vo.wav", vo); save("music.wav", music); save("sfx.wav", sfx)
save("music_edit_unducked.wav", mus / (np.abs(mus).max() + 1e-9) * 0.7)      # the music edit alone, before ducking
mix = vo + music + sfx
# master: gain to -14 LUFS, then a 4x-oversampled limiter so true peaks stay under -1 dBTP
mix *= 10 ** ((-14.0 - lufs(mix)) / 20)
def master(x, ceiling):
    b = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af",
                        f"aresample=192000,alimiter=limit={ceiling}:level=disabled:attack=1.5:release=80,aresample={SR}",
                        "-f", "f32le", "-"], input=np.ascontiguousarray(x, np.float32).tobytes(), capture_output=True).stdout
    return np.frombuffer(b, np.float32).reshape(-1, 2)[:N]
def true_peak(x):
    log = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", "ebur128=peak=true",
                          "-f", "null", "-"], input=np.ascontiguousarray(x, np.float32).tobytes(), capture_output=True).stderr.decode()
    return float(log.rsplit("Peak:", 1)[1].split("dBFS")[0])
ceiling = 0.85
for _ in range(4):
    out = master(mix, ceiling)
    tp = true_peak(out)
    if tp <= -1.0: break
    ceiling *= 10 ** ((-1.1 - tp) / 20)
save("mix.wav", out)
print(f"master: {lufs(out):.1f} LUFS, true peak {tp:.1f} dBTP (limiter ceiling {ceiling:.3f})")
print(f"VO {lv:.1f} LUFS | music(ducked, pre-gain) {lm:.1f} | sfx {ls:.1f}")
