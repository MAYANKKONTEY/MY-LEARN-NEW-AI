"""Tighten VO pauses and apply section-based tempo.

Usage: python3 vo_edit.py takeA.wav ../assets/vo/VO_edited_tightened.wav
(takeA.wav = assets/vo/VO_raw_ElevenLabs_takeA_USED.mp3 converted to 48 kHz mono WAV)
Then: python3 transcribe.py ../assets/vo/VO_edited_tightened.wav  -> word timestamps for timing.py
"""
import subprocess, numpy as np, json, sys
SR = 48000
VO = sys.argv[1]; OUT = sys.argv[2]
raw = subprocess.run(["ffmpeg","-v","error","-i",VO,"-ar",str(SR),"-ac","1","-f","f32le","-"],capture_output=True).stdout
x = np.frombuffer(raw, dtype=np.float32).copy()
# (gap_start, gap_end, target_gap_seconds) from silencedetect -40dB/0.35s
gaps = [(3.417,3.988,.30),(5.693,6.279,.50),(7.760,8.553,.62),(9.183,9.786,.45),(13.376,13.884,.32),
        (17.579,18.059,.32),(19.011,19.386,.28),(20.555,21.205,.55),(22.071,22.591,.40),(27.472,27.980,.35),
        (31.425,31.867,.42),(34.028,34.419,.30),(39.188,39.663,.30),(40.341,40.741,.32),(41.721,42.081,.34),
        (50.176,50.639,.55),(52.210,52.850,.55),(55.066,55.527,.40),(57.771,58.303,.55)]
ENDING_START = 50.4   # "His story proves one thing" onward stays at 1.0x
M = 0.05              # margin kept inside each silence edge
# chunk boundaries
starts = [0.0] + [g[1]-M for g in gaps]
ends   = [g[0]+M for g in gaps] + [len(x)/SR]
targets = [g[2]-2*M for g in gaps] + [0]
def tempo(seg, r):
    if abs(r-1) < 1e-3: return seg
    p = subprocess.run(["ffmpeg","-v","error","-f","f32le","-ar",str(SR),"-ac","1","-i","-","-af",f"atempo={r}","-f","f32le","-"],
                       input=seg.tobytes(), capture_output=True).stdout
    return np.frombuffer(p, dtype=np.float32)
out = []; tmap = []  # (orig_t, new_t) anchor pairs
cur = 0.0
for s,e,g in zip(starts, ends, targets):
    r = 1.0 if s >= ENDING_START-0.1 else 1.05
    seg = x[int(s*SR):int(e*SR)]
    fl = int(0.008*SR); seg = seg.copy(); seg[:fl] *= np.linspace(0,1,fl); seg[-fl:] *= np.linspace(1,0,fl)
    y = tempo(seg, r)
    tmap.append((s, cur, r))
    out.append(y); cur += len(y)/SR
    if g > 0:
        out.append(np.zeros(int(max(g,0)*SR), np.float32)); cur += max(g,0)
y = np.concatenate(out)
# trim trailing silence to 0.4 s after last sound
thr = 10**(-45/20); nz = np.where(np.abs(y) > thr)[0]
y = y[:nz[-1] + int(0.4*SR)]
subprocess.run(["ffmpeg","-v","error","-y","-f","f32le","-ar",str(SR),"-ac","1","-i","-","-c:a","pcm_s24le",OUT], input=y.tobytes())
json.dump(tmap, open(OUT.replace('.wav','_tmap.json'),'w'))
print("new duration %.2f s" % (len(y)/SR))
