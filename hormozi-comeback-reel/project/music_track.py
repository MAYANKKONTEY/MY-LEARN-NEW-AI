"""Music edit of "A Good Man with a Broken Heart" (client-supplied track) for the 60 s cut.

The track (118.7 s, E minor, 92.0 BPM, bar = 2.6084 s, first downbeat after the intro at 10.48 s)
is re-arranged on its own bar grid so every join lands on a downbeat:

  video 0.00 – 8.21   piano intro (src 2.23 – 10.44)          dip just before the drop
  video 8.21          REAL DROP on "TWICE."   (src 10.44)     beat under Part I
  video 18.34         tape-stop as the timeline snaps ("lost everything")
  video 19.14 – 29.6  piano intro again (src 0 – 10.48), low-passed + distant; filter opens with the riser
  video 29.62         second drop on the flash (src bar 4 = 20.914)
  video 40.05         lift into the brighter layer on "MILLIONS" (src bar 12 = 41.781)
  video 47.40         beat stops on the cut to Part V (reverb tail)
  video 47.40 – 60    piano outro (src 105.04 – ); its last chord (src 113.24) lands on "BUILD AGAIN." (55.60)
"""
import numpy as np, subprocess
from scipy import signal

SR = 48000
BAR = 4 * 0.65211
SRC = None

def load(path):
    b = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ar", str(SR), "-ac", "2", "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.float32).reshape(-1, 2).copy()

def seg(src, s0, s1):
    return src[int(round(s0 * SR)): int(round(s1 * SR))].copy()

def fades(x, fi=0.0, fo=0.0):
    n = len(x)
    if fi > 0:
        k = min(n, int(fi * SR)); x[:k] *= (np.sin(np.linspace(0, np.pi / 2, k)) ** 2)[:, None]
    if fo > 0:
        k = min(n, int(fo * SR)); x[-k:] *= (np.cos(np.linspace(0, np.pi / 2, k)) ** 2)[:, None]
    return x

def put(buf, x, v0, gain=1.0):
    i = int(round(v0 * SR)); j = min(len(buf), i + len(x))
    if j > i: buf[i:j] += x[: j - i] * gain

def sweep_lp(x, f_of_t, block=512):
    """Time-varying low-pass (f_of_t: seconds-from-start -> cutoff Hz), stereo, click-free block filter."""
    y = np.zeros_like(x); zi = None
    for i in range(0, len(x), block):
        fc = float(np.clip(f_of_t(i / SR), 60, SR * 0.45))
        sos = signal.butter(2, fc, "low", fs=SR, output="sos")
        if zi is None: zi = np.zeros((sos.shape[0], 2, 2))
        for ch in range(2):
            y[i:i + block, ch], zi[:, ch] = signal.sosfilt(sos, x[i:i + block, ch], zi=zi[:, ch])
    return y

def tape_stop(x, dur=0.55):
    """Play x while the 'tape' decelerates to a stop over `dur` seconds (pitch + speed fall together)."""
    n = int(dur * SR); t = np.arange(n) / SR
    rate = (1 - t / dur) ** 1.6
    pos = np.cumsum(rate)                       # source sample positions
    idx = np.clip(pos, 0, len(x) - 2); i0 = idx.astype(int); fr = (idx - i0)[:, None]
    y = x[i0] * (1 - fr) + x[i0 + 1] * fr
    y *= (1 - t / dur)[:, None] ** 0.7
    return y.astype(np.float32)

def hall_tail(x, rt=2.2, wet=1.0):
    n = int(rt * 1.2 * SR); t = np.arange(n) / SR; rng = np.random.default_rng(9)
    ir = np.stack([rng.standard_normal(n), rng.standard_normal(n)], 1) * np.exp(-6.9 * t / rt)[:, None]
    ir = signal.sosfilt(signal.butter(2, 4500, fs=SR, output="sos"), ir, axis=0)
    ir /= np.abs(ir).sum(0).max() / 5
    return np.stack([signal.fftconvolve(x[:, k], ir[:, k]) for k in range(2)], 1).astype(np.float32) * wet

def db(g): return 10 ** (g / 20)

def build(path, N):
    src = load(path)
    mus = np.zeros((N, 2), np.float32)
    D0 = 10.48                                   # first downbeat of the beat section (source)
    # A+B: intro -> real drop on TWICE (src 10.44 transient lands at 8.21)
    o = 8.21 - 10.44
    a = seg(src, 2.23, 10.44); a = fades(a, 0.35, 0.0)
    env = np.ones(len(a), np.float32)                                       # small "suck" before the drop
    k0 = int((7.80 - 0.0) * SR); env[k0:] = np.linspace(1, db(-7), len(a) - k0)
    put(mus, a * env[:, None], 0.0, db(+6.5))                               # piano is ~12 dB quieter than the beat in the source
    b = seg(src, 10.44, 20.57); put(mus, b, 8.21, db(0))                     # contiguous with A: no fade
    ts = tape_stop(seg(src, 20.57, 21.6), 0.55)                            # "lost everything": the beat dies
    put(mus, ts, 18.34, db(0)); put(mus, hall_tail(ts[-int(0.25 * SR):], 1.6, 0.35), 18.34 + 0.55 - 0.25, db(0))
    # C: struggle — intro again, dark + distant, filter opens with the riser into the flash
    c = seg(src, 0.0, 10.44)
    c = sweep_lp(c, lambda tt: 650 if tt < 27.55 - 19.14 else 650 * (5200 / 650) ** min(1, (tt - (27.55 - 19.14)) / 2.0))
    c = c + 0.32 * hall_tail(c, 2.8)[: len(c)]
    c = fades(c, 0.3, 0.02)
    put(mus, c, 19.14, db(+7.5))
    # D: second drop on the flash — src bar 4 (20.914) on 29.62, until bar 8
    d0, d1 = D0 + 4 * BAR - 0.04, D0 + 8 * BAR - 0.04
    vD = 29.62 - 0.04
    d = fades(seg(src, d0, d1), 0.004, 0.012); put(mus, d, vD, db(0))
    # E: comeback — jump to the brighter layer at bar 12, on the bar-8 line (~40.05, on "MILLIONS")
    vE = vD + (d1 - d0)
    e0 = D0 + 12 * BAR - 0.04
    e = seg(src, e0, e0 + (47.40 - vE)); e = fades(e, 0.012, 0.05)
    put(mus, e, vE, db(+0.5))
    put(mus, hall_tail(e[-int(0.30 * SR):], 2.0, 0.45), 47.40 - 0.30, db(0))   # the beat stops; let it ring
    # F: outro — last chord (src 113.24) on "BUILD AGAIN." (55.60)
    oF = 55.60 - 113.24
    f = seg(src, 47.40 - oF, min(len(src) / SR, 60.0 - oF)); f = fades(f, 0.25, 0.0)
    put(mus, f, 47.40, db(+7.0))
    # let the last chord ring out to the end card (cinematic tail instead of a dead stop)
    lc = f[int((55.60 - 0.02 - 47.40) * SR): int((57.2 - 47.40) * SR)]
    put(mus, hall_tail(lc * db(+7.0), 3.6, 0.55), 55.58, db(0))
    fade = np.ones(N, np.float32); fi = int(59.2 * SR); fade[fi:] = np.linspace(1, 0, N - fi) ** 1.5
    mus *= fade[:, None]
    marks = dict(drop1=8.21, stop=18.34, piano2=19.14, drop2=29.62, lift=vE, stop2=47.40, outro=47.40, last_chord=55.60)
    return mus, marks
