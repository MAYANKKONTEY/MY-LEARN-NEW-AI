#!/usr/bin/env python3
"""Original background music (synthesised here, no samples), sound effects,
and the final mix: narration on top, music ducked under the voice."""
import json, os, wave
import numpy as np
from scipy.signal import butter, lfilter, resample_poly

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 44100
tl = json.load(open(os.path.join(HERE, "timeline.json")))
DUR = tl["duration"]
N = int(DUR * SR) + SR
rng = np.random.default_rng(3)
t_all = np.arange(N) / SR


def lp(x, f, order=2):
    b, a = butter(order, f / (SR / 2), "low")
    return lfilter(b, a, x)


def hp(x, f, order=2):
    b, a = butter(order, f / (SR / 2), "high")
    return lfilter(b, a, x)


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def saw(f, t):
    return 2 * ((f * t) % 1.0) - 1


def add(buf, at, sig, gain=1.0):
    i = int(at * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * gain


# ---------------------------------------------------------------- music
BPM = 96
beat = 60 / BPM
bar = 4 * beat
# A minor -> F -> C -> G   (voicings as MIDI notes)
CHORDS = [([57, 60, 64, 67], 45), ([53, 57, 60, 64], 41), ([55, 60, 64, 67], 48), ([55, 59, 62, 67], 43)]
nbars = int(DUR / bar) + 2
pad = np.zeros(N); bass = np.zeros(N); arp = np.zeros(N); kick = np.zeros(N); hats = np.zeros(N)
ln = int(bar * SR)
tb = np.arange(ln) / SR
env_pad = np.minimum(1, tb / 0.35) * np.minimum(1, (bar - tb) / 0.3 + 0.0)
for k in range(nbars):
    notes, root = CHORDS[k % 4]
    s = np.zeros(ln)
    for n in notes:
        f = midi(n)
        s += saw(f * 1.003, tb) + saw(f * 0.997, tb) + 0.5 * np.sin(2 * np.pi * f * tb)
    add(pad, k * bar, s * env_pad / len(notes), 0.22)
    # bass: root on 8ths with soft pluck envelope
    for e in range(8):
        lb = int(beat / 2 * SR)
        tt = np.arange(lb) / SR
        f = midi(root)
        sig = np.tanh(1.6 * np.sin(2 * np.pi * f * tt)) * np.exp(-tt * 6)
        add(bass, k * bar + e * beat / 2, sig, 0.5 if e % 2 == 0 else 0.32)
    # arp: chord tones up an octave, 8th notes
    for e in range(8):
        n = notes[[0, 1, 2, 3, 2, 1, 2, 3][e]] + 12
        la = int(0.5 * SR)
        tt = np.arange(la) / SR
        f = midi(n)
        sig = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)) * np.exp(-tt * 9)
        add(arp, k * bar + e * beat / 2, sig, 0.16)
pad = lp(pad, 1400)
arp = arp + 0.35 * np.concatenate([np.zeros(int(beat * 0.75 * SR)), arp[: N - int(beat * 0.75 * SR)]])  # dotted-8th echo
# drums
lk = int(0.35 * SR); tk = np.arange(lk) / SR
kick_s = np.sin(2 * np.pi * (45 * tk + (120 - 45) / 18 * (1 - np.exp(-18 * tk)))) * np.exp(-tk * 9)
lh = int(0.06 * SR)
hat_s = hp(rng.standard_normal(lh), 7000) * np.exp(-np.arange(lh) / SR * 70)
for b in range(int(DUR / beat) + 1):
    add(kick, b * beat, kick_s, 0.9)
    add(hats, b * beat + beat / 2, hat_s, 0.22)

# arrangement: sparse intro, full groove, pad-only breaks, soft ending
S = {s["id"]: s for s in tl["scenes"]}
hook_q = S["hook"]["sentences"][8]["start"]
outro = S["outro"]
end_card = outro["sentences"][4]["end"] + 0.5


def ramp(t, a, b):
    return np.clip((t - a) / (b - a), 0, 1)


drums_on = ramp(t_all, 2.0, 2.6) * (1 - ramp(t_all, hook_q - 0.4, hook_q)) + ramp(t_all, S["build"]["start"], S["build"]["start"] + 0.4)
drums_on = np.clip(drums_on, 0, 1) * (1 - ramp(t_all, outro["start"], outro["start"] + 1.0) * 0.6) * (1 - ramp(t_all, end_card - 0.5, end_card))
music = pad + bass * np.clip(drums_on + 0.25, 0, 1) + arp + (kick * 0.55 + hats) * drums_on
music *= ramp(t_all, 0, 1.2) * (1 - ramp(t_all, DUR - 2.5, DUR - 0.2))

# ---------------------------------------------------------------- narration
voice = np.zeros(N)
for s in tl["scenes"]:
    with wave.open(os.path.join(HERE, "tts", s["id"] + ".wav")) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
        sr = w.getframerate()
    a = resample_poly(a, SR, sr)
    add(voice, s["narr"], a, 1.0)
voice = hp(voice, 80)
voice /= np.max(np.abs(voice)) + 1e-9
voice *= 0.89

# ducking from the voice envelope
env = np.abs(voice)
env = lp(env, 6, 1)
env = env / (env.max() + 1e-9)
speaking = np.clip(env * 6, 0, 1)
# smooth release
win = int(0.35 * SR)
cs = np.concatenate([[0.0], np.cumsum(speaking)])
idx = np.arange(len(speaking))
lo = np.clip(idx - win // 2, 0, len(speaking)); hi = np.clip(idx + win // 2, 0, len(speaking))
speaking = (cs[hi] - cs[lo]) / np.maximum(1, hi - lo)
speaking = np.clip(speaking * 1.4, 0, 1)
music_gain = 0.30 * (1 - 0.62 * speaking)
music = music / (np.max(np.abs(music)) + 1e-9) * music_gain

# ---------------------------------------------------------------- sfx
sfx = np.zeros(N)
lw = int(0.7 * SR); tw = np.arange(lw) / SR
noise = rng.standard_normal(lw)
whoosh = np.zeros(lw)
for i, f in enumerate(np.linspace(400, 5000, 8)):
    seg = slice(i * lw // 8, (i + 1) * lw // 8)
    whoosh[seg] = hp(noise, f)[seg]
whoosh = lp(whoosh, 7000) * np.sin(np.pi * tw / 0.7) ** 2
whoosh /= np.max(np.abs(whoosh))
for s in tl["scenes"][1:]:
    add(sfx, s["start"] - 0.25, whoosh, 0.12)


def cap(phrase, after):
    for c in tl["captions"]:
        if c["start"] >= after - 0.01 and phrase in c["text"]:
            return c["start"]
    return None


lc = int(0.03 * SR)
click = hp(rng.standard_normal(lc), 2500) * np.exp(-np.arange(lc) / SR * 220)


def typing(a, b, rate=13):
    t = a
    while t < b:
        add(sfx, t, click, rng.uniform(0.05, 0.09))
        t += 1 / rate * rng.uniform(0.7, 1.3)


h = S["hook"]["sentences"]; bs = S["build"]["sentences"]; rs = S["research"]["sentences"]
m0 = h[5]["start"]
typing(m0 + 0.3, (cap("servers", m0) or m0 + 3))
typing(h[7]["start"] - 0.2, h[7]["start"] + 0.9)
typing(bs[1]["start"], bs[1]["start"] + 2.4)
typing(rs[1]["start"] - 0.2, rs[1]["start"] + 1.4)
# success chime on "All 120 did."
lch = int(1.2 * SR); tc = np.arange(lch) / SR
chime = sum(np.sin(2 * np.pi * midi(n) * tc) * np.exp(-tc * 4) for n in (76, 81, 88)) / 3
add(sfx, bs[4]["start"], chime, 0.22)
# subscribe click
sc = cap("subscribe", outro["sentences"][4]["start"])
if sc:
    add(sfx, sc + 1.05, click * 3, 0.25)

mix = voice + music + sfx
mix = mix[: int(DUR * SR)]
mix /= max(1.0, np.max(np.abs(mix)) / 0.97)
st = np.stack([mix, mix], axis=1)
with wave.open(os.path.join(HERE, "mix.wav"), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((st * 32767).astype(np.int16).tobytes())
mus = np.stack([music[: int(DUR * SR)]] * 2, axis=1)
with wave.open(os.path.join(HERE, "music_only.wav"), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mus / (np.max(np.abs(mus)) + 1e-9) * 0.8 * 32767).astype(np.int16).tobytes())
print("mix.wav", round(len(mix) / SR, 2), "s")
