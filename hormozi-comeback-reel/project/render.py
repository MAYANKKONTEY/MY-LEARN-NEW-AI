#!/usr/bin/env python3
"""Alex Hormozi — The Comeback. 60 s vertical documentary, rendered frame by frame.

Picture is built in Skia (vector type, anti-aliased motion graphics, sub-pixel camera moves),
footage is decoded/cropped by ffmpeg, grain is added in numpy, frames are piped to x264.

  python3 render.py --stills 1.0,7.5,...      -> review/stills_*.jpg (contact sheet)
  python3 render.py --chunk 0/4 [--clean]     -> build/chunk_0.mp4  (frames 0..449)
  --clean = no captions (clean master). Everything else is identical.

Edit the SHOTS list / scene functions below to re-cut. All times are seconds on the output timeline.
"""
import skia, numpy as np, subprocess, json, math, os, sys, argparse, random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOOTAGE = f"{ROOT}/assets/footage/"
SRC = {"stage": FOOTAGE + "Hormozi_StageTalk_PurpleSet.mp4",   # stage talk, purple set (24 fps, 1440x2560)
       "qa":    FOOTAGE + "Hormozi_QandA_NavySet.mp4",         # Q&A, navy set (24 fps)
       "desk":  FOOTAGE + "Hormozi_Desk_WhiteStudio.mp4"}      # desk, white studio (30 fps)
W, H, FPS, DUR = 1080, 1920, 30, 60.0
NF = int(DUR * FPS)
WIN_Y, WIN_H = 150, 1270          # footage window (soft-edged) y-range 150..1420
CAP_Y = 1500                      # caption centre line (inside IG safe area)

T = json.load(open(f"{ROOT}/project/timing.json"))
def wt(word, after=0.0):
    """Start time of the first spoken `word` at or after `after` (case/punctuation-insensitive)."""
    for w in T["words"]:
        if w["w"].lower().strip(".,") == word and w["s"] >= after:
            return w["s"]
    raise KeyError(word)

# ---------------------------------------------------------------- palette / type
INK, WHITE, GOLD, GREY = (10, 10, 11), (244, 241, 234), (242, 193, 78), (128, 128, 128)
FD = "/usr/share/fonts/opentype/inter/"
TF = {"anton": skia.Typeface.MakeFromFile(f"{ROOT}/assets/fonts/Anton.ttf"),
      "sb": skia.Typeface.MakeFromFile(FD + "Inter-SemiBold.otf"),
      "b": skia.Typeface.MakeFromFile(FD + "Inter-Bold.otf"),
      "m": skia.Typeface.MakeFromFile(FD + "Inter-Medium.otf")}
_fc = {}
def font(name, size):
    k = (name, round(size, 1))
    if k not in _fc:
        f = skia.Font(TF[name], k[1]); f.setSubpixel(True); f.setEdging(skia.Font.Edging.kAntiAlias)
        _fc[k] = f
    return _fc[k]

def paint(rgb, a=1.0, **kw):
    p = skia.Paint(AntiAlias=True, **kw)
    p.setColor4f(skia.Color4f(rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, max(0.0, min(1.0, a))))
    return p

def argb(rgb, a):
    return skia.ColorSetARGB(int(max(0, min(1, a)) * 255), *rgb)

# ---------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def prog(t, a, b): return clamp((t - a) / (b - a)) if b > a else float(t >= a)
def lerp(a, b, x): return a + (b - a) * x
def eo(x): return 1 - (1 - x) ** 3
def eio(x): return x * x * (3 - 2 * x)
def eexp(x): return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)
def eback(x, s=1.5): x -= 1; return 1 + (s + 1) * x ** 3 + s * x ** 2
def win(t, a, b, fi=0.25, fo=0.25):          # 0..1 envelope: fade in at a, out at b
    return clamp(min(prog(t, a, a + fi), 1 - prog(t, b - fo, b)))

def scale_at(c, s, px, py):
    c.translate(px, py); c.scale(s, s); c.translate(-px, -py)

# ---------------------------------------------------------------- text
def text_w(s, f, tr=0.0):
    return f.measureText(s) if not tr else sum(f.measureText(ch) for ch in s) + tr * (len(s) - 1)

def draw_text(c, s, x, y, f, rgb, a=1.0, tr=0.0, align="left", shadow=0.0):
    w = text_w(s, f, tr)
    x = x - w / 2 if align == "center" else (x - w if align == "right" else x)
    passes = []
    if shadow > 0:
        sp = paint((0, 0, 0), a * shadow); sp.setMaskFilter(skia.MaskFilter.MakeBlur(skia.BlurStyle.kNormal_BlurStyle, f.getSize() * 0.12))
        passes.append((sp, 0, f.getSize() * 0.04))
    passes.append((paint(rgb, a), 0, 0))
    for p, dx, dy in passes:
        if not tr:
            c.drawString(s, x + dx, y + dy, f, p)
        else:
            cx = x
            for ch in s:
                c.drawString(ch, cx + dx, y + dy, f, p); cx += f.measureText(ch) + tr
    return w

def reveal(c, s, x, y, f, rgb, t, t0, dur=0.5, a=1.0, tr=0.0, align="left", shadow=0.0, exit=None):
    """Masked rise-in (text slides up out of an invisible slot). exit=(t1, dur) fades out."""
    p = prog(t, t0, t0 + dur)
    if p <= 0: return
    if exit:
        a *= 1 - prog(t, exit[0], exit[0] + exit[1])
        if a <= 0: return
    m = f.getMetrics(); top, bot = y + m.fAscent * 1.08, y + m.fDescent * 1.25
    e = eexp(p)
    c.save(); c.clipRect(skia.Rect(-50, top, W + 50, bot))
    draw_text(c, s, x, y + (1 - e) * (bot - top), f, rgb, a * clamp(p * 3), tr, align, shadow)
    c.restore()

def kicker(c, s, x, y, t, t0, rgb=GOLD, a=0.95, size=28, tr=9, align="left", exit=None):
    f = font("b", size)
    p = prog(t, t0, t0 + 0.6)
    if p <= 0: return
    if exit: a *= 1 - prog(t, exit[0], exit[0] + exit[1])
    n = max(1, int(round(len(s) * eo(p))))           # quick type-on
    draw_text(c, s[:n], x, y, f, rgb, a, tr, align)

# ---------------------------------------------------------------- grading
def grade_filter(sat=1.0, gain=(1, 1, 1), ev=0.0, contrast=0.0, lift=0.0, gamma=1.0, bw=False):
    lr, lg, lb = 0.2126, 0.7152, 0.0722
    s = 0.0 if bw else sat
    rows = [[lr * (1 - s) + s, lg * (1 - s), lb * (1 - s)],
            [lr * (1 - s), lg * (1 - s) + s, lb * (1 - s)],
            [lr * (1 - s), lg * (1 - s), lb * (1 - s) + s]]
    m = []
    for i in range(3):
        m += [v * gain[i] for v in rows[i]] + [0, 0]
    m += [0, 0, 0, 1, 0]
    x = np.linspace(0, 1, 256)
    y = np.clip(x * 2 ** ev, 0, None)
    y = y / (1 + 0.25 * np.clip(y - 0.8, 0, None))            # soft highlight roll-off
    y = lift + (1 - lift) * np.clip(y, 0, 1)
    y = y ** (1 / gamma)
    y = y + contrast * (y * y * (3 - 2 * y) - y)               # S-curve, keeps shadow detail
    lut = [int(v) for v in np.clip(y * 255 + 0.5, 0, 255)]
    return skia.ColorFilters.Compose(skia.TableColorFilter.MakeARGB(None, lut, lut, lut),
                                     skia.ColorFilters.Matrix(m))

GRADES = {
    "hook":     grade_filter(sat=.42, gain=(1.03, .99, .93), ev=-.30, contrast=.45, lift=.015),
    "bw":       grade_filter(bw=True, ev=-.75, contrast=.55, lift=.02, gamma=.95),
    "muted":    grade_filter(sat=.45, gain=(1.0, .99, .97), ev=-.35, contrast=.35, lift=.015),
    "struggle": grade_filter(sat=.30, gain=(.96, .99, 1.04), ev=-.50, contrast=.40, lift=.02),
    "deep":     grade_filter(sat=.25, gain=(.96, .99, 1.04), ev=-.62, contrast=.45, lift=.02),
    "bright":   grade_filter(sat=.72, gain=(1.05, 1.0, .91), ev=-.02, contrast=.30, lift=.01),
    "brightdk": grade_filter(sat=.80, gain=(1.04, 1.0, .94), ev=-.30, contrast=.30, lift=.01),
    "lesson":   grade_filter(sat=.28, gain=(1.03, 1.0, .95), ev=-.45, contrast=.35, lift=.02),
    "ghost":    grade_filter(sat=.25, gain=(1.0, .98, .96), ev=-2.4, contrast=.1),
    "ghostw":   grade_filter(sat=.35, gain=(1.08, .98, .85), ev=-1.95, contrast=.1),
}
SAMP = skia.SamplingOptions(skia.CubicResampler.Mitchell())
SAMP_L = skia.SamplingOptions(skia.FilterMode.kLinear)

# ---------------------------------------------------------------- footage
class Reader:
    """Sequential ffmpeg decode of a cropped span at the output frame rate."""
    def __init__(self, src, ss, crop, speed=1.0, size=None):
        x, y, w, h = crop
        self.w, self.h = size or (w, h)
        vf = f"crop={w}:{h}:{x}:{y},setpts=(PTS-STARTPTS)/{speed},fps={FPS}"
        if size: vf += f",scale={size[0]}:{size[1]}:flags=area"
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{ss:.3f}", "-i", SRC[src], "-vf", vf,
                                   "-an", "-f", "rawvideo", "-pix_fmt", "rgba", "-"],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.k, self.img = -1, None
    def get(self, k):
        n = self.w * self.h * 4
        while self.k < k:
            buf = self.p.stdout.read(n)
            if len(buf) < n: break                     # EOF -> hold last frame
            arr = np.frombuffer(buf, np.uint8).reshape(self.h, self.w, 4)
            self.img = skia.Image.fromarray(arr, colorType=skia.ColorType.kRGBA_8888_ColorType)
            self.k += 1
        return self.img
    def close(self):
        try: self.p.kill()
        except Exception: pass

_readers = {}
def frame_of(key, src, ss, crop, speed, t, t0, size=None):
    """Image for shot `key` at time t (t0 = shot start). Opens the decoder lazily at the right offset."""
    k = int(round((t - t0) * FPS))
    r = _readers.get(key)
    if r is None or k < r.base:
        if r: r.close()
        r = Reader(src, ss + k / FPS * speed, crop, speed, size); r.base = k
        _readers[key] = r
    return r.get(k - r.base)

def close_unused(active):
    for key in list(_readers):
        if key not in active:
            _readers[key].close(); del _readers[key]

def draw_window(c, img, sh, t):
    """Footage in the soft-edged editorial window with slow push-in and an ambient backdrop."""
    cw, ch = img.width(), img.height()
    lt = prog(t, sh["t0"], sh["t1"])
    z = lerp(sh.get("zoom", (1, 1.06))[0], sh.get("zoom", (1, 1.06))[1], lt)
    fx, fy = sh.get("focus", (0.5, 0.35))
    s = max(W / cw, WIN_H / ch) * z
    tx = W / 2 - fx * cw * s + sh.get("drift", 0) * lt
    ty = WIN_Y + WIN_H * fy - fy * ch * s
    tx = clamp(tx, W - cw * s, 0); ty = clamp(ty, WIN_Y + WIN_H - ch * s, WIN_Y)
    g = GRADES[sh["grade"]]
    # ambient: tiny copy of the frame, stretched + darkened behind everything
    tiny = img.resize(24, 26)
    c.drawImageRect(tiny, skia.Rect(0, 0, 24, 26), skia.Rect(-60, -60, W + 60, H + 60), SAMP,
                    skia.Paint(ColorFilter=GRADES["ghost"], Alphaf=0.9))
    c.saveLayer()
    m = skia.Matrix(); m.setScaleTranslate(s, s, tx, ty)
    c.save(); c.concat(m); c.drawImage(img, 0, 0, SAMP, skia.Paint(ColorFilter=g)); c.restore()
    top = skia.GradientShader.MakeLinear([skia.Point(0, WIN_Y), skia.Point(0, WIN_Y + 170)],
                                         [argb((0, 0, 0), 0), argb((0, 0, 0), 1)])
    c.drawRect(skia.Rect(0, 0, W, WIN_Y + 170), skia.Paint(Shader=top, BlendMode=skia.BlendMode.kDstIn))
    bot = skia.GradientShader.MakeLinear([skia.Point(0, WIN_Y + WIN_H - 360), skia.Point(0, WIN_Y + WIN_H)],
                                         [argb((0, 0, 0), 1), argb((0, 0, 0), 0)])
    c.drawRect(skia.Rect(0, WIN_Y + WIN_H - 360, W, H), skia.Paint(Shader=bot, BlendMode=skia.BlendMode.kDstIn))
    c.restore()

def draw_ghost(c, img, a=1.0, warm=False):
    """Blurred, darkened full-frame footage behind motion graphics."""
    iw, ih = img.width(), img.height()
    sc = max((W + 80) / iw, (H + 80) / ih); dw, dh = iw * sc, ih * sc
    c.drawImageRect(img, skia.Rect(0, 0, iw, ih), skia.Rect((W - dw) / 2, (H - dh) / 2, (W + dw) / 2, (H + dh) / 2),
                    SAMP, skia.Paint(ColorFilter=GRADES["ghostw" if warm else "ghost"], Alphaf=a))

def light_sweep(c, t, t0, dur=1.1, a=0.16, angle=0.35):
    p = prog(t, t0, t0 + dur)
    if p <= 0 or p >= 1: return
    cx = lerp(-500, W + 500, eio(p)); dx = 260
    sh = skia.GradientShader.MakeLinear([skia.Point(cx - dx, 0), skia.Point(cx + dx, 0)],
                                        [argb((255, 236, 200), 0), argb((255, 236, 200), a), argb((255, 236, 200), 0)])
    c.save(); c.rotate(math.degrees(angle), W / 2, H / 2)
    c.drawRect(skia.Rect(-800, -800, W + 800, H + 800), skia.Paint(Shader=sh, BlendMode=skia.BlendMode.kScreen))
    c.restore()

# ---------------------------------------------------------------- icons
def dumbbell(c, x, y, s, rgb, a, rot=0.0):
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(s, s)
    p = paint(rgb, a)
    c.drawRoundRect(skia.Rect(-20, -2.5, 20, 2.5), 1.5, 1.5, p)
    for sx in (-1, 1):
        c.drawRoundRect(skia.Rect(sx * 13 - 3.5, -12, sx * 13 + 3.5, 12), 2, 2, p)
        c.drawRoundRect(skia.Rect(sx * 19 - 2.5, -8, sx * 19 + 2.5, 8), 1.5, 1.5, p)
    c.restore()

def pin(c, x, y, s, rgb, a):
    path = skia.Path(); path.moveTo(x, y)
    path.cubicTo(x - 9 * s, y - 14 * s, x - 16 * s, y - 20 * s, x - 16 * s, y - 30 * s)
    path.cubicTo(x - 16 * s, y - 40 * s, x - 9 * s, y - 47 * s, x, y - 47 * s)
    path.cubicTo(x + 9 * s, y - 47 * s, x + 16 * s, y - 40 * s, x + 16 * s, y - 30 * s)
    path.cubicTo(x + 16 * s, y - 20 * s, x + 9 * s, y - 14 * s, x, y)
    path.addCircle(x, y - 30 * s, 6 * s, skia.PathDirection.kCCW)
    path.setFillType(skia.PathFillType.kEvenOdd)
    c.drawPath(path, paint(rgb, a))

def card(c, cx, cy, w, h, label, a=1.0, filled=False, idx=None, lsize=54):
    r = skia.Rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    if filled:
        c.drawRoundRect(r, 22, 22, paint(GOLD, a))
    else:
        c.drawRoundRect(r, 22, 22, paint((255, 255, 255), 0.07 * a))
        c.drawRoundRect(r, 22, 22, paint((255, 255, 255), 0.42 * a, Style=skia.Paint.kStroke_Style, StrokeWidth=2))
    f = font("anton", lsize)
    draw_text(c, label, cx, cy + lsize * 0.36, f, INK if filled else WHITE, a, tr=3, align="center")
    if idx:
        draw_text(c, idx, r.left() + 30, cy + 9, font("m", 24), INK if filled else GOLD, a * 0.9)

def arrow(c, x, y0, y1, p, a=1.0):
    if p <= 0: return
    ye = lerp(y0, y1, eo(p))
    st = paint(WHITE, 0.6 * a, Style=skia.Paint.kStroke_Style, StrokeWidth=3, StrokeCap=skia.Paint.kRound_Cap)
    c.drawLine(x, y0, x, ye, st)
    if p > 0.6:
        k = prog(p, 0.6, 1.0); hs = 14 * k
        c.drawLine(x, ye, x - hs, ye - hs, st); c.drawLine(x, ye, x + hs, ye - hs, st)

# ---------------------------------------------------------------- scenes
def chapter(c, t):
    for num, name, t0, t1 in [("PART I", "THE BEGINNING", 9.25, 11.9), ("PART II", "THE STRUGGLE", 19.70, 22.2),
                              ("PART III", "THE TURNING POINT", 29.75, 32.0), ("PART IV", "THE COMEBACK", 39.2, 41.5),
                              ("PART V", "THE LESSON", 47.45, 49.35)]:
        a = win(t, t0, t1, 0.3, 0.35)
        if a <= 0: continue
        c.drawRect(skia.Rect(90, 262, 90 + 46 * eo(prog(t, t0, t0 + 0.5)), 265), paint(GOLD, a))
        kicker(c, num, 90, 308, t, t0 + 0.05, GOLD, a, 28, 8)
        kicker(c, name, 90 + text_w(num, font("b", 28), 8) + 26, 308, t, t0 + 0.15, WHITE, a * 0.85, 28, 8)

def mg_lost(c, t, sh):
    """LOST / EVERYTHING. / TWICE. on black."""
    t_lost, t_ev, t_tw = wt("lost"), wt("everything"), wt("twice")
    dim = lerp(1.0, 0.42, eo(prog(t, t_tw, t_tw + 0.25)))
    push = 1 + 0.035 * prog(t, 6.1, 9.15)
    c.save(); scale_at(c, push, W / 2, 900)
    reveal(c, "LOST", W / 2, 760, font("anton", 230), WHITE, t, t_lost - 0.04, 0.45, dim, tr=4, align="center")
    reveal(c, "EVERYTHING.", W / 2, 950, font("anton", 150), WHITE, t, t_ev - 0.04, 0.5, dim, tr=4, align="center")
    if t >= t_tw - 0.02:
        p = prog(t, t_tw - 0.02, t_tw + 0.16)
        s = lerp(1.35, 1.0, eo(p))
        c.save(); scale_at(c, s, W / 2, 1180)
        draw_text(c, "TWICE.", W / 2, 1265, font("anton", 270), GOLD, clamp(p * 2.2), tr=6, align="center")
        c.restore()
        bar = eo(prog(t, t_tw + 0.15, t_tw + 0.6))
        c.drawRect(skia.Rect(W / 2 - 170 * bar, 1322, W / 2 + 170 * bar, 1327), paint(GOLD, 0.9))
    c.restore()

X = lambda age: 540 + (age - 23) * 560
def mg_timeline(c, t, sh):
    LY = 1010
    if sh["phase"] == "A":
        cam = X(23) + 40 * prog(t, 9.15, 12.95)
        cam = lerp(cam, X(24), eio(prog(t, 12.95, 13.75)))
        endw = lerp(X(23) - 700, X(23), eo(prog(t, 9.15, 9.75)))
        endw = lerp(endw, X(24), eio(prog(t, 12.95, 13.6)))
    else:
        cam = lerp(X(24) + 60, X(26), eio(prog(t, 16.80, 17.55))) + 30 * prog(t, 17.55, 19.55)
        endw = lerp(X(24) + 60, X(26) + 760, eo(prog(t, 16.80, 17.7)))
    ox = W / 2 - cam
    for gx in range(-1200, 4200, 140):                        # parallax grid (depth)
        sx = gx + ox * 0.45
        if -5 < sx < W + 5:
            c.drawLine(sx, 380, sx, 1360, paint((255, 255, 255), 0.04, StrokeWidth=1))
    st = paint(WHITE, 0.55, Style=skia.Paint.kStroke_Style, StrokeWidth=3)
    broke = sh["phase"] == "B" and t >= wt("lost", 18)
    x0 = ox + X(23) - 900
    xb = ox + X(26)
    c.drawLine(x0, LY, min(ox + endw, xb if broke else 1e9), LY, st)
    if broke:                                                    # line after 26 snaps and falls
        tb = t - wt("lost", 18)
        rnd = random.Random(7)
        for i in range(7):
            a0, a1 = xb + i * 110, xb + i * 110 + 96
            if a0 > ox + endw: break
            dly = i * 0.035 + rnd.random() * 0.04; tt = max(0, tb - dly)
            dy = 900 * tt * tt; rot = (rnd.random() - 0.5) * 120 * tt
            c.save(); c.translate((a0 + a1) / 2, LY + dy); c.rotate(rot)
            c.drawLine(-48, 0, 48, 0, paint(WHITE, 0.55 * (1 - prog(tt, 0.15, 0.6)), StrokeWidth=3))
            c.restore()
    cur = 23 if t < 13.0 else (24 if t < 17.2 else 26)
    labels = {23: 9.40, 24: 13.16, 25: None, 26: 16.98}
    for age in (23, 24, 25, 26):
        if endw < X(age) - 2: continue
        nx = ox + X(age)
        if nx < -300 or nx > W + 300: continue
        active = age == cur
        c.drawCircle(nx, LY, 12, paint(INK, 1))
        c.drawCircle(nx, LY, 12, paint(GOLD if active else WHITE, 0.9 if active else 0.45, Style=skia.Paint.kStroke_Style, StrokeWidth=3))
        if active: c.drawCircle(nx, LY, 6, paint(GOLD, 0.95))
        lt = labels[age]
        if lt is not None:
            a = 1.0 if active else 0.22
            reveal(c, str(age), nx, LY - 70, font("anton", 250), WHITE, t, lt - 0.06, 0.5, a, tr=2, align="center")
            if active:
                kicker(c, "AGE", nx, LY - 300, t, lt, GOLD, 0.9, 26, 12, align="center")
        else:
            draw_text(c, "25", nx, LY - 70, font("anton", 120), WHITE, 0.12, align="center")
    # events
    nx = ox + X(23)
    reveal(c, "LEFT CONSULTING", nx, LY + 105, font("b", 40), WHITE, t, wt("consulting") - 0.05, 0.45, 0.95, tr=5, align="center")
    reveal(c, "OPENED FIRST GYM", nx, LY + 170, font("b", 40), GOLD, t, wt("first") - 0.05, 0.45, 1.0, tr=5, align="center")
    nx = ox + X(24)
    grey = eio(prog(t, 16.80, 17.4)) if sh["phase"] == "B" else 0.0
    for i in range(5):
        tp = wt("multiple", 12) + i * 0.085
        p = prog(t, tp, tp + 0.35)
        if p <= 0: continue
        s = eback(p) * 1.0
        col = tuple(int(lerp(a, b, grey)) for a, b in zip(WHITE, GREY))
        pin(c, nx - 200 + i * 100, LY + 160 - 20 * (1 - eo(p)), s, col, clamp(p * 3) * lerp(1, 0.5, grey))
    reveal(c, "5 LOCATIONS BY 24", nx, LY + 250, font("b", 36), WHITE, t, wt("locations") - 0.05, 0.45, lerp(0.9, 0.35, grey), tr=5, align="center")
    nx = ox + X(26)
    if sh["phase"] == "B":
        p = prog(t, 18.30, 18.55)
        if p > 0:
            fl = 1.0 if p >= 1 else (0.3 + 0.7 * (int(p * 8) % 2))      # short flicker-on
            reveal(c, "LOST EVERYTHING", nx, LY + 160, font("anton", 96), WHITE, t, 18.30, 0.35, fl, tr=3, align="center")
    if sh["phase"] == "B":                                       # darkness falls
        d = eio(prog(t, 19.05, 19.55))
        if d > 0: c.drawRect(skia.Rect(0, 0, W, H), paint((0, 0, 0), d * 0.92))

def mg_grid(c, t, sh):
    cols, rows = 7, 7
    cx0, cy0, dx, dy = 540 - 3 * 125, 360, 125, 92
    tl, tsb = wt("launched"), wt("setback")
    rnd = random.Random(3)
    shake = 0
    for r in range(rows):
        for q in range(cols):
            x, y = cx0 + q * dx, cy0 + r * dy
            d = math.hypot(q - 3, r - 3) / 4.3
            ti = tl + 0.05 + d * 0.75 + rnd.random() * 0.1
            p = prog(t, ti, ti + 0.3)
            if p <= 0: continue
            a, s, rot = clamp(p * 3) * 0.9, eback(p) * 1.25, 0.0
            col = WHITE
            if t > tsb - 0.05:
                tf = max(0.0, t - (tsb - 0.05) - rnd.random() * 0.3)
                col = tuple(int(lerp(a_, b_, clamp(tf * 6))) for a_, b_ in zip(WHITE, GREY))
                y += 1400 * tf * tf; rot = (rnd.random() - 0.5) * 300 * tf
                a *= 1 - prog(tf, 0.2, 0.75)
            if a > 0.01: dumbbell(c, x, y, s, col, a, rot)
            else: rnd.random()

def stack(c, t):
    """Struggle staircase: FAILURE. -> REBUILD. -> TRY AGAIN. -> FAILURE AGAIN. (newest big, older shrink up)"""
    lines = [("FAILURE.", wt("but", 19)), ("REBUILD.", wt("drawing")),
             ("TRY AGAIN.", wt("launched")), ("FAILURE AGAIN.", wt("setback"))]
    fade = 1 - prog(t, 26.3, 26.8)
    if t < 19.65 or fade <= 0: return
    for i, (s, ti) in enumerate(lines):
        if t < ti - 0.05: continue
        level = sum(eo(prog(t, tj - 0.07, tj + 0.25)) for _, tj in lines[i + 1:])   # moves out as the next rises in
        if level <= 1:
            size, y, a = lerp(124, 50, level), lerp(1300, 1150, level), lerp(1.0, 0.38, level)
        else:
            size, y, a = 50, 1150 - 58 * (level - 1), 0.38
        f = font("anton", size)
        if level == 0:
            reveal(c, s, 90, y, f, WHITE, t, ti - 0.05, 0.42, a * fade, tr=3, shadow=0.6)
        else:
            draw_text(c, s, 90, y, f, WHITE, a * fade, tr=3 * size / 124)

def mg_diagram(c, t, sh):
    # warm light from above: the "brighter" world
    g = skia.GradientShader.MakeRadial(skia.Point(540, 250), 1100, [argb((242, 193, 78), 0.16), argb((242, 193, 78), 0)])
    c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=g, BlendMode=skia.BlendMode.kScreen))
    lt = prog(t, sh["t0"], sh["t1"])
    surf = sh["_surf"]; cc = surf.getCanvas(); cc.clear(skia.ColorTRANSPARENT)
    # old model (owning gyms) -> struck through, recedes
    to = wt("instead")
    a_old = clamp(prog(t, to, to + 0.3)) * (1 - prog(t, 33.35, 33.75))
    if a_old > 0:
        s = lerp(1, 0.86, eio(prog(t, 33.2, 33.75)))
        cc.save(); scale_at(cc, s, 540, 860)
        kicker(cc, "THE OLD MODEL", 540, 740, t, to, WHITE, 0.6 * a_old, 26, 10, align="center")
        card(cc, 540, 860, 640, 130, "OWNING GYMS", a_old, lsize=60)
        sp = eo(prog(t, wt("gyms", 32) + 0.1, wt("gyms", 32) + 0.45))
        if sp > 0:
            cc.drawLine(540 - 350, 860, 540 - 350 + 700 * sp, 860, paint(GOLD, a_old, StrokeWidth=6, StrokeCap=skia.Paint.kRound_Cap))
        cc.restore()
    nodes = [("GYM OWNERS", wt("owners") - 0.2, 470), ("GYM LAUNCH", 34.95, 715),
             ("LICENSING MODEL", wt("licensing"), 960), ("SCALABLE BUSINESS", wt("licensing") + 0.42, 1205)]
    kicker(cc, "THE NEW MODEL", 540, 350, t, 33.75, GOLD, 0.95, 28, 10, align="center")
    for i, (lab, ti, y) in enumerate(nodes):
        p = prog(t, ti - 0.05, ti + 0.35)
        if p <= 0: continue
        e = eo(p)
        cc.save(); cc.translate(0, 40 * (1 - e)); s = lerp(0.94, 1.0, e); scale_at(cc, s, 540, y)
        card(cc, 540, y, 700, 128, lab, clamp(p * 2), filled=(i == 3), idx=f"0{i + 1}")
        cc.restore()
        if i < 3:
            tn = nodes[i + 1][1]
            arrow(cc, 540, y + 72, y + 172, prog(t, tn - 0.32, tn - 0.02))
    # 2.5D: rotate the diagram plane in perspective
    rx = math.radians(lerp(18, 5, eio(lt))); ry = math.radians(lerp(-7, 5, eio(lt)))
    zoom = lerp(1.07, 1.0, eio(lt)); dist = 2400.0
    pts = []
    for (px, py) in [(0, 0), (W, 0), (W, H), (0, H)]:
        x, y, z = (px - W / 2) * zoom, (py - 800) * zoom, 0.0
        y, z = y * math.cos(rx) - z * math.sin(rx), y * math.sin(rx) + z * math.cos(rx)
        x, z = x * math.cos(ry) + z * math.sin(ry), -x * math.sin(ry) + z * math.cos(ry)
        f = dist / (dist + z)
        pts.append(skia.Point(W / 2 + x * f, 800 + y * f + lerp(60, -10, eio(lt))))
    m = skia.Matrix(); m.setPolyToPoly([skia.Point(0, 0), skia.Point(W, 0), skia.Point(W, H), skia.Point(0, H)], pts)
    c.save(); c.concat(m); c.drawImage(surf.makeImageSnapshot(), 0, 0, SAMP_L); c.restore()

def mg_chart(c, t, sh):
    t0 = sh["t0"]
    x0, x1, yb, yt = 110, 970, 1300, 760
    for i in range(5):
        y = lerp(yb, yt - 40, i / 4)
        c.drawLine(x0, y, x1, y, paint(WHITE, 0.07 if i else 0.25, StrokeWidth=1.5))
    p = eio(prog(t, t0 + 0.1, t0 + 1.9))
    if p > 0:
        N = 120
        xs = np.linspace(0, 1, N)
        ys = xs ** 2.4 * 0.92 + 0.04 * np.sin(xs * 13) * xs + 0.03
        n = max(2, int(N * p))
        path = skia.Path(); area = skia.Path()
        for i in range(n):
            px, py = lerp(x0, x1, xs[i]), lerp(yb, yt, ys[i])
            (path.moveTo if i == 0 else path.lineTo)(px, py)
            (area.moveTo if i == 0 else area.lineTo)(px, py)
        area.lineTo(lerp(x0, x1, xs[n - 1]), yb); area.lineTo(x0, yb); area.close()
        sh_ = skia.GradientShader.MakeLinear([skia.Point(0, yt), skia.Point(0, yb)], [argb(GOLD, 0.32), argb(GOLD, 0)])
        c.drawPath(area, skia.Paint(Shader=sh_, AntiAlias=True))
        c.drawPath(path, paint(GOLD, 1, Style=skia.Paint.kStroke_Style, StrokeWidth=6, StrokeJoin=skia.Paint.kRound_Join, StrokeCap=skia.Paint.kRound_Cap))
        hx, hy = lerp(x0, x1, xs[n - 1]), lerp(yb, yt, ys[n - 1])
        gl = skia.GradientShader.MakeRadial(skia.Point(hx, hy), 60, [argb(GOLD, 0.5), argb(GOLD, 0)])
        c.drawCircle(hx, hy, 60, skia.Paint(Shader=gl))
        c.drawCircle(hx, hy, 10, paint(WHITE, 1))
    reveal(c, "MILLIONS", 90, 500, font("anton", 190), GOLD, t, wt("millions", 39) - 0.05, 0.5, 1.0, tr=4)
    reveal(c, "IN PROFIT.", 90, 640, font("anton", 120), WHITE, t, wt("profit") - 0.05, 0.45, 1.0, tr=4)

def mg_portfolio(c, t, sh):
    t0 = wt("expanded")
    kicker(c, "BUILT BEFORE ACQUISITION.COM", 540, 690, t, t0 - 0.1, GOLD, 0.9, 24, 7, align="center")
    out = eio(prog(t, 44.25, 44.5))
    for i, lab in enumerate(["GYM LAUNCH", "PRESTIGE LABS", "ALAN"]):
        ti = t0 - 0.05 + i * 0.16
        p = prog(t, ti, ti + 0.4)
        if p <= 0: continue
        x = 540 + 700 * (1 - eexp(p)) - 1300 * out
        card(c, x, 830 + i * 165, 640, 124, lab, clamp(p * 2.5), idx=f"0{i + 1}", lsize=56)

def mg_ending(c, t, sh):
    # slow "sunrise": warm light rising from below
    sr = eio(prog(t, 49.4, 57.5))
    if sr > 0:
        g = skia.GradientShader.MakeRadial(skia.Point(540, lerp(2500, 1750, sr)), lerp(900, 1500, sr),
                                           [argb((242, 176, 92), 0.26 * sr), argb((242, 176, 92), 0)])
        c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=g, BlendMode=skia.BlendMode.kScreen))
    A = 1 - prog(t, 51.85, 52.15) * 0.75                     # first block dims when second arrives
    A *= 1 - prog(t, 54.55, 54.85)
    up = eio(prog(t, 51.85, 52.3)) * 140
    c.save(); c.translate(0, -up)
    reveal(c, "LOSING EVERYTHING", W / 2, 760, font("anton", 112), WHITE, t, wt("losing") - 0.05, 0.5, A, tr=3, align="center")
    reveal(c, "DOESN'T MEAN", W / 2, 885, font("anton", 112), WHITE, t, wt("doesn't") - 0.05, 0.5, A, tr=3, align="center")
    reveal(c, "YOU'RE FINISHED.", W / 2, 1010, font("anton", 112), WHITE, t, wt("finished") - 0.12, 0.5, A, tr=3, align="center")
    c.restore()
    B = 1 - prog(t, 54.55, 54.85)
    kicker(c, "SOMETIMES, IT MEANS", W / 2, 1000, t, wt("sometimes"), WHITE, 0.75 * B, 30, 9, align="center")
    reveal(c, "YOU NEED A", W / 2, 1130, font("anton", 112), WHITE, t, wt("need") - 0.08, 0.45, B, tr=3, align="center")
    reveal(c, "BETTER MODEL.", W / 2, 1255, font("anton", 112), GOLD, t, wt("better") - 0.05, 0.45, B, tr=3, align="center")
    # final statement
    tb = wt("build", 54)
    kicker(c, "YOU CAN ALWAYS", W / 2, 870, t, wt("you", 54.5), WHITE, 0.8, 32, 12, align="center")
    if t >= tb - 0.04:
        p = prog(t, tb - 0.04, tb + 0.22)
        s = lerp(1.18, 1.0, eo(p)) * (1 + 0.025 * prog(t, tb + 0.22, 59.0))
        c.save(); scale_at(c, s, W / 2, 1000)
        f = font("anton", 164)
        w1, w2 = text_w("BUILD ", f, 4), text_w("AGAIN.", f, 4)
        x = W / 2 - (w1 + w2) / 2
        draw_text(c, "BUILD ", x, 1062, f, WHITE, clamp(p * 2.5), 4)
        draw_text(c, "AGAIN.", x + w1, 1062, f, GOLD, clamp(p * 2.5), 4)
        c.restore()
        bl = eo(prog(t, tb + 0.3, tb + 0.9))
        c.drawRect(skia.Rect(W / 2 - 60 * bl, 1112, W / 2 + 60 * bl, 1116), paint(GOLD, 0.9))
    kicker(c, "ALEX HORMOZI  ·  THE COMEBACK", W / 2, 1200, t, 57.1, WHITE, 0.55, 24, 8, align="center")

# ---------------------------------------------------------------- the cut
S, G, Q, D = "stage", "qa", "desk", None
SHOTS = [
    dict(t0=0.30, t1=4.00, kind="win", src=S, ss=18.72, speed=0.88, crop=(150, 0, 1060, 1158), grade="hook", zoom=(1.0, 1.08), focus=(0.45, 0.28)),
    dict(t0=4.00, t1=6.10, kind="win", src="desk", ss=76.0, crop=(217, 380, 1006, 1100), grade="bw", zoom=(1.03, 1.13), focus=(0.5, 0.38)),
    dict(t0=6.10, t1=9.15, kind="mg", fn=mg_lost),
    dict(t0=9.15, t1=14.80, kind="mg", fn=mg_timeline, phase="A", ghost=(S, 36.5)),
    dict(t0=14.80, t1=16.80, kind="win", src=G, ss=38.2, crop=(200, 0, 1000, 1092), grade="muted", zoom=(1.0, 1.05), focus=(0.55, 0.3)),
    dict(t0=16.80, t1=19.55, kind="mg", fn=mg_timeline, phase="B", ghost=(S, 58.0)),
    dict(t0=19.55, t1=20.95, kind="win", src=G, ss=46.0, crop=(180, 0, 1050, 1147), grade="struggle", zoom=(1.04, 1.09), focus=(0.5, 0.3)),
    dict(t0=20.95, t1=22.55, kind="win", src=S, ss=26.6, crop=(280, 0, 960, 1048), grade="struggle", zoom=(1.0, 1.06), focus=(0.5, 0.3)),
    dict(t0=22.55, t1=25.85, kind="mg", fn=mg_grid, ghost=(G, 88.0)),
    dict(t0=25.85, t1=29.62, kind="win", src=G, ss=30.3, crop=(120, 0, 1098, 1200), grade="deep", zoom=(1.0, 1.14), focus=(0.42, 0.3)),
    dict(t0=29.62, t1=32.00, kind="win", src=S, ss=47.0, crop=(200, 0, 1060, 1158), grade="bright", zoom=(1.07, 1.0), focus=(0.5, 0.3)),
    dict(t0=32.00, t1=36.75, kind="mg", fn=mg_diagram, ghost=(S, 11.6), warm=True),
    dict(t0=36.75, t1=39.15, kind="win", src=G, ss=74.95, crop=(150, 0, 1060, 1158), grade="bright", zoom=(1.0, 1.06), focus=(0.5, 0.3)),
    dict(t0=39.15, t1=41.60, kind="mg", fn=mg_chart, ghost=(S, 64.0), warm=True),
    dict(t0=41.60, t1=42.25, kind="win", src="desk", ss=78.7, crop=(217, 380, 1006, 1100), grade="brightdk", zoom=(1.05, 1.09), focus=(0.5, 0.38)),
    dict(t0=42.25, t1=42.95, kind="win", src=S, ss=60.0, crop=(250, 0, 1060, 1158), grade="bright", zoom=(1.0, 1.04), focus=(0.5, 0.3)),
    dict(t0=42.95, t1=44.50, kind="mg", fn=mg_portfolio, ghost=(S, 51.6), warm=True),
    dict(t0=44.50, t1=47.40, kind="win", src=S, ss=94.0, crop=(150, 0, 1060, 1158), grade="bright", zoom=(1.0, 1.07), focus=(0.5, 0.3)),
    dict(t0=47.40, t1=49.40, kind="win", src=G, ss=56.0, crop=(180, 0, 1050, 1147), grade="lesson", zoom=(1.03, 1.08), focus=(0.5, 0.3)),
    dict(t0=49.40, t1=60.00, kind="mg", fn=mg_ending),
]
for i, sh in enumerate(SHOTS): sh["id"] = i
IMPACTS = [(0.05, 7), (wt("lost", 18), 5), (wt("twice"), 16), (wt("setback"), 9), (29.62, 6), (45.64, 6), (wt("build", 54), 8)]

def shake(t):
    dx = dy = 0.0
    for te, amp in IMPACTS:
        if te <= t < te + 0.5:
            k = (t - te); e = amp * math.exp(-k / 0.09)
            dx += e * math.sin(k * 90); dy += e * math.cos(k * 77)
    return dx, dy

def overlays(c, t):
    # name super over the opening portrait
    a = win(t, 0.9, 3.85, 0.3, 0.3)
    if a > 0:
        bar = eo(prog(t, 0.9, 1.4))
        c.drawRect(skia.Rect(90, 1105, 90 + 70 * bar, 1110), paint(GOLD, a))
        reveal(c, "ALEX HORMOZI", 90, 1215, font("anton", 96), WHITE, t, 1.0, 0.5, a, tr=3, shadow=0.5)
        kicker(c, "FOUNDER  ·  ACQUISITION.COM", 90, 1268, t, 1.25, WHITE, 0.85 * a, 26, 6)
    stack(c, t)
    # "A DIFFERENT MODEL."
    td = wt("different")
    ex = (29.35, 0.25)
    reveal(c, "A DIFFERENT", 90, 1185, font("anton", 132), WHITE, t, td - 0.05, 0.5, 1, tr=3, shadow=0.5, exit=ex)
    reveal(c, "MODEL.", 90, 1320, font("anton", 132), GOLD, t, wt("model") - 0.05, 0.5, 1, tr=3, shadow=0.5, exit=ex)
    # GYM LAUNCH
    kicker(c, "REINVENTED", 90, 1120, t, wt("reinvented"), GOLD, 0.95, 30, 12, exit=(31.75, 0.25))
    reveal(c, "GYM LAUNCH", 90, 1300, font("anton", 178), WHITE, t, wt("gym", 30) - 0.05, 0.5, 1, tr=4, shadow=0.5, exit=(31.75, 0.25))
    # ACQUISITION.COM
    ta = wt("acquisition")
    reveal(c, "ACQUISITION.COM", 90, 1290, font("anton", 120), WHITE, t, ta - 0.05, 0.5, 1, tr=3, shadow=0.5, exit=(47.1, 0.3))
    ul = eo(prog(t, ta + 0.25, ta + 0.8)) * (1 - prog(t, 47.1, 47.4))
    if ul > 0: c.drawRect(skia.Rect(92, 1318, 92 + 300 * ul, 1323), paint(GOLD, 1))
    chapter(c, t)

def captions(c, t):
    cur = None
    for ph in T["phrases"]:
        if ph["s"] - 0.05 <= t: cur = ph
    ph = cur
    if not ph or not ph["caption"] or t >= ph["show_until"]: return
    a = clamp(prog(t, ph["s"] - 0.05, ph["s"] + 0.12)) * (1 - prog(t, ph["show_until"] - 0.1, ph["show_until"]))
    rise = 12 * (1 - eo(prog(t, ph["s"] - 0.05, ph["s"] + 0.2)))
    f = font("sb", 50); wsp = f.measureText(" ")
    toks = " ".join(w["w"] for w in ph["words"]).replace(" .com", ".com").split(" ")
    emph = set(ph["emph"])
    width = lambda ln: sum(f.measureText(x) for x in ln) + wsp * (len(ln) - 1)
    lines = [toks]
    if width(toks) > 880:                                   # split where the two halves are most even
        k = min(range(1, len(toks)), key=lambda k: abs(width(toks[:k]) - width(toks[k:])))
        lines = [toks[:k], toks[k:]]
    lh = 64
    y0 = CAP_Y + 16 - (len(lines) - 1) * lh / 2 + rise
    for li, ln in enumerate(lines):
        x = W / 2 - width(ln) / 2
        for tok in ln:
            draw_text(c, tok, x, y0 + li * lh, f, GOLD if tok in emph else WHITE, a, shadow=0.85)
            x += f.measureText(tok) + wsp

VIGNETTE = None
def vignette(c, t):
    k = 0.62 if (t < 9.2 or 19.5 < t < 29.6) else 0.48
    g = skia.GradientShader.MakeRadial(skia.Point(W / 2, H * 0.45), H * 0.78,
                                       [argb((0, 0, 0), 0), argb((0, 0, 0), 0), argb((0, 0, 0), k)], [0, 0.45, 1])
    c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=g))

def global_fx(c, t):
    light_sweep(c, t, 0.55, 1.4, 0.13)
    light_sweep(c, t, 29.9, 1.2, 0.14)
    light_sweep(c, t, 45.7, 1.1, 0.12)
    # flash: struggle -> turning point
    fa = clamp(1 - abs(t - 29.64) / 0.07) if t < 29.64 else math.exp(-(t - 29.64) / 0.16)
    if 29.5 < t < 30.6 and fa > 0.005:
        g = skia.GradientShader.MakeRadial(skia.Point(540, 700), 1500, [argb((255, 240, 210), 0.9 * fa), argb((255, 214, 150), 0.25 * fa)])
        c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=g, BlendMode=skia.BlendMode.kScreen))
    # dips: black open, final fade
    d = max(1 - prog(t, 0.22, 0.42), prog(t, 59.0, 60.0))
    if d > 0: c.drawRect(skia.Rect(0, 0, W, H), paint((0, 0, 0), d))

# ---------------------------------------------------------------- frame
INFO = skia.ImageInfo.Make(W, H, skia.ColorType.kRGBA_8888_ColorType, skia.AlphaType.kPremul_AlphaType)
SURF = skia.Surface.MakeRaster(INFO)
rng = np.random.default_rng(11)
GRAIN = []
for _ in range(6):
    g = rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32)
    g = np.repeat(np.repeat(g, 2, 0), 2, 1)                  # slightly coarse film grain
    GRAIN.append(np.clip(g * 1.0, -3, 3))

def render_frame(t, clean=False):
    c = SURF.getCanvas(); c.clear(skia.Color(*INK))
    active = set()
    sdx, sdy = shake(t)
    c.save(); c.translate(sdx, sdy)
    for sh in SHOTS:
        if not (sh["t0"] <= t < sh["t1"]): continue
        if sh["kind"] == "win":
            key = f"s{sh['id']}"; active.add(key)
            img = frame_of(key, sh["src"], sh["ss"], sh["crop"], sh.get("speed", 1.0), t, sh["t0"])
            if img is not None: draw_window(c, img, sh, t)
        else:
            if "ghost" in sh:
                key = f"g{sh['id']}"; active.add(key)
                src, ss = sh["ghost"]
                img = frame_of(key, src, ss, (200, 0, 1040, 1100), 1.0, t, sh["t0"], size=(40, 42))
                if img is not None: draw_ghost(c, img, 1.0, sh.get("warm", False))
            if sh["fn"] is mg_diagram and "_surf" not in sh:
                sh["_surf"] = skia.Surface.MakeRaster(INFO)
            sh["fn"](c, t, sh)
    overlays(c, t)
    c.restore()
    vignette(c, t)
    if not clean: captions(c, t)
    global_fx(c, t)
    close_unused(active)
    a = SURF.toarray()[..., :3]
    gs = 7.0 if 19.5 < t < 29.6 else 5.0
    g = GRAIN[int(t * FPS) % len(GRAIN)]
    out = np.clip(a.astype(np.float32) + g[..., None] * gs, 0, 255).astype(np.uint8)
    return out

# ---------------------------------------------------------------- main
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills"); ap.add_argument("--chunk"); ap.add_argument("--clean", action="store_true")
    ap.add_argument("--out", default=f"{ROOT}/build")
    A = ap.parse_args()
    os.makedirs(A.out, exist_ok=True)
    if A.stills:
        from PIL import Image
        ts = [float(x) for x in A.stills.split(",")]
        ims = []
        for t in ts:
            ims.append(Image.fromarray(render_frame(t, A.clean)).resize((360, 640), Image.LANCZOS))
            for r in list(_readers): _readers[r].close(); del _readers[r]
        cols = min(6, len(ims)); rows = (len(ims) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * 360, rows * 668), (40, 40, 40))
        from PIL import ImageDraw
        d = ImageDraw.Draw(sheet)
        for i, (t, im) in enumerate(zip(ts, ims)):
            x, y = (i % cols) * 360, (i // cols) * 668
            sheet.paste(im, (x, y + 28)); d.text((x + 6, y + 6), f"{t:.2f}s", fill=(255, 220, 0))
        name = f"{ROOT}/review/stills_{ts[0]:.1f}-{ts[-1]:.1f}.jpg"
        sheet.save(name, quality=88); print(name)
        sys.exit()
    i, n = map(int, A.chunk.split("/"))
    f0, f1 = NF * i // n, NF * (i + 1) // n
    tag = "clean" if A.clean else "final"
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "11",
                            "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                            f"{A.out}/{tag}_{i:02d}.mp4"], stdin=subprocess.PIPE)
    for fi in range(f0, f1):
        enc.stdin.write(render_frame(fi / FPS, A.clean).tobytes())
        if (fi - f0) % 60 == 0: print(f"chunk {i}: frame {fi}/{f1}", flush=True)
    enc.stdin.close(); enc.wait()
    for r in list(_readers): _readers[r].close()
    print(f"chunk {i} done")
