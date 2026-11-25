#!/usr/bin/env python3
"""Analyse a music track so it can be re-cut on its own bar grid (used for "A Good Man with a Broken Heart").

  python3 analyze_music.py track.wav

Reports: duration, tempo, fitted beat period/phase, downbeat phase, energy/brightness curve per 2 s,
key estimate (Krumhansl–Schmuckler), section boundaries (agglomerative MFCC clustering) and piano-note
onsets in the intro/outro. These numbers fed project/music_track.py:
  92.01 BPM, bar = 2.6084 s, first beat-section downbeat 10.48 s, E minor,
  sections ≈ 0 | 10.5 | 41.4 | 62.1 | 84.0 | 104.4 | 113.8, outro chord 113.24 s.
"""
import sys
import numpy as np
import librosa

path = sys.argv[1]
y, sr = librosa.load(path, sr=22050, mono=True)
dur = len(y) / sr

# 1) Tempo + beat grid -------------------------------------------------------------
hop = 256
onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
tempo, bf = librosa.beat.beat_track(onset_envelope=onset, sr=sr, hop_length=hop, start_bpm=92, tightness=200)
bt = librosa.frames_to_time(bf, sr=sr, hop_length=hop)
inner = bt[(bt > 10.4) & (bt < dur - 15)]                       # ignore soft intro/outro
k = np.arange(len(inner))
(period, phase), *_ = np.linalg.lstsq(np.vstack([k, np.ones_like(k)]).T, inner, rcond=None)   # beat_i = period*i + phase
res = inner - (period * k + phase)
print(f"duration {dur:.2f}s | tracked {np.round(tempo, 2)} BPM | fitted period {period:.5f}s = {60 / period:.2f} BPM "
      f"| residual std {res.std() * 1000:.1f} ms")
bar = 4 * period

# 2) Downbeat phase: maximise low-band (kick) + full-band onset energy on a bar grid -----
hop2 = 128
S = np.abs(librosa.stft(y, hop_length=hop2, n_fft=2048)); f = librosa.fft_frequencies(sr=sr, n_fft=2048)
low = librosa.onset.onset_strength(S=librosa.amplitude_to_db(S[f < 120]), sr=sr, hop_length=hop2, lag=1)
full = librosa.onset.onset_strength(S=librosa.amplitude_to_db(S), sr=sr, hop_length=hop2, lag=1)
tt = librosa.frames_to_time(np.arange(len(low)), sr=sr, hop_length=hop2)
guess = 10.49                                                   # from the intro piano chord spacing (every ~2.6 s)
n_bars = int((dur - 15 - guess) / bar)
scores = []
for off in np.arange(-0.30, 0.31, 0.01):
    g = guess + off + bar * np.arange(n_bars)
    scores.append((np.interp(g, tt, low).mean() + 0.5 * np.interp(g, tt, full).mean(), off))
best_off = max(scores)[1]; D0 = guess + best_off
print(f"first downbeat of the beat section: {D0:.3f}s | bar = {bar:.4f}s")
for b in range(4):
    g = D0 + b * period + bar * np.arange(n_bars)
    print(f"  beat {b + 1}: kick-band {np.interp(g, tt, low).mean():.2f}  full-band {np.interp(g, tt, full).mean():.2f}")
print("  bars 0/4/8/12/36 at", [round(float(D0 + n * bar), 3) for n in (0, 4, 8, 12, 36)])

# 3) Energy + brightness curve -----------------------------------------------------
rms = librosa.feature.rms(y=y, hop_length=512)[0]; cent = librosa.feature.spectral_centroid(y=y, sr=sr, hop_length=512)[0]
tr = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=512)
print("energy (2 s windows):")
row = ""
for s in range(0, int(dur), 2):
    m = (tr >= s) & (tr < s + 2)
    row += f"{s:3d}s {20 * np.log10(rms[m].mean() + 1e-9):5.1f}dB {cent[m].mean() / 1000:3.1f}kHz | "
    if s % 12 == 10: print(" ", row); row = ""
print(" ", row)

# 4) Key (Krumhansl–Schmuckler profiles against mean chroma) --------------------------
chroma = librosa.feature.chroma_cqt(y=y, sr=sr).mean(1)
major = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
minor = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
cands = [(np.corrcoef(np.roll(major, i), chroma)[0, 1], names[i] + " major") for i in range(12)] + \
        [(np.corrcoef(np.roll(minor, i), chroma)[0, 1], names[i] + " minor") for i in range(12)]
print("key candidates:", [(n, round(c, 3)) for c, n in sorted(cands, reverse=True)[:3]])

# 5) Sections + intro/outro note onsets ----------------------------------------------
mf = librosa.feature.mfcc(S=librosa.power_to_db(np.abs(librosa.stft(y, hop_length=512)) ** 2), n_mfcc=13)
bounds = librosa.frames_to_time(librosa.segment.agglomerative(mf, 9), sr=sr, hop_length=512)
print("section boundaries (s):", np.round(bounds, 1))
ons = librosa.onset.onset_detect(onset_envelope=onset, sr=sr, hop_length=hop, units="time", backtrack=True)
print("intro onsets:", np.round(ons[ons < 11], 2))
print("outro onsets:", np.round(ons[ons > dur - 20], 2))
