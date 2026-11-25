# Algorithms & parameters

Everything below is implemented in `project/` and `tools/`. All times are seconds on the 60 s output timeline
unless marked *src* (source-file time) or *vo* (voiceover-file time).

---
## 1. Voiceover

### 1.1 Generation
- ElevenLabs `eleven_v4`, library voice **Atlas – Deep, Gravelly Narrator** (deep, mature, neutral American).
  This is not a clone or imitation of a real person.
- Delivery direction uses inline v4 audio tags that hold until the next tag:
  `[serious]` hook → `[dramatically]` "He lost everything" → `[calmly]` beginning → `[softly]` "By 26…" →
  `[slowly]` "This time…" → `[confidently]` turning point → `[softly]` lesson, plus `[pause]` beats.
- 2 takes (≈1,008 credits each). Both transcribed word-perfect. **Take A** won on whisper mean
  segment log-probability (−0.168 vs −0.171) and fewer low-confidence words.
- One script fix after fact-checking: "created Gym Launch" became **"reinvented Gym Launch"** (Gym Launch existed before the licensing pivot).

### 1.2 Pause tightening (`vo_edit.py`)
Raw take: 60.03 s, too long for a 60 s reel with a black open and a held ending.
1. `silencedetect=noise=-40dB:d=0.35` → 19 inter-phrase gaps.
2. Each gap gets a **target length** by dramatic weight: 0.28–0.32 s for commas, 0.45–0.62 s before "Twice."
   and at section breaks.
3. Cut the file into speech chunks keeping a 50 ms margin inside each silence, with 8 ms fades at the chunk edges.
4. Time-stretch every chunk before *vo* 50.4 s with `atempo=1.05` (pitch preserved). The final lesson stays at 1.0×
   so it lands slower.
5. Re-assemble with the target gaps; trim trailing silence to 0.4 s after the last sample above −45 dBFS.

Result: **56.12 s**, placed at 0.5 s (after the black open and first impact).

### 1.3 Word timing (`transcribe.py`, `timing.py`)
- faster-whisper `small.en` (int8, beam 5, proper-noun prompt "Alex Hormozi, Gym Launch, Acquisition.com"),
  word timestamps.
- Whisper word starts often land inside the preceding pause. **Snap rule** against `silencedetect=-38dB:d=0.12`:
  - *inside*: the start falls within a silence → move it to the silence end;
  - *leading*: a silence begins within 0.3 s after the start and ends before the word ends → move the start to the
    silence end. This fixed "That's" (whisper 29.22 → real 29.68).
- **Caption phrases** are hand-written (2–5 words, broken at punctuation, emphasis words listed). They are aligned
  to whisper tokens by concatenating normalised text (`[^a-z0-9]` stripped) until it equals the phrase.
- A phrase holds until the next one starts if the gap is < 0.6 s; otherwise it ends 0.35 s after its last word.
- Headline-only lines ("He lost everything. Twice.", the ending) are excluded from on-screen captions because the
  big type already says them. They stay in `captions.srt`.

---
## 2. Footage handling

### 2.1 Survey (`tools/footage_survey.py`)
- Contact sheets every 2 s. Continuous spans come from scene cuts (`select='gt(scene,0.25)'`). A shot must sit
  inside one span, e.g. stage [18.71–22.00] arms crossed, [24.88–31.92] flip chart.
- The sources (1440×2560) carry **burned-in captions**: ≈44–52 % of frame height on the stage/Q&A clips,
  ≈61–66 % on the desk clip. Every crop is placed **above** that band (`shots_preview.py` draws them for checking).

### 2.2 The editorial window (`render.py: draw_window`)
Clean crops are ≈1060×1158 (aspect 0.915), so footage lives in a soft-edged window `y = 150…1420` (1080×1270)
instead of full-bleed:
```
s  = max(W/cw, WIN_H/ch) · z(t)                 z: linear push-in, e.g. 1.00 → 1.08 over the shot
tx = W/2 − fx·cw·s + drift·p                    (fx, fy) = focal point in crop-normalised coords
ty = WIN_Y + WIN_H·fy − fy·ch·s
tx ∈ [W − cw·s, 0],  ty ∈ [WIN_Y + WIN_H − ch·s, WIN_Y]     (never reveal an edge)
```
- Drawn into a `saveLayer`; two linear gradients with `BlendMode.kDstIn` feather the top 170 px and bottom
  360 px into black. Text sits on the feathered area.
- **Ambient backdrop**: the frame downscaled to 24×26 and stretched over the whole canvas with Mitchell cubic
  sampling. This is a nearly free large blur, graded −2.4 EV, so the window never floats on flat black.
- **Ghost backgrounds** behind motion graphics: the clean top region (200,0,1040,1100) decoded at 40×42 and
  cover-fitted. A full-frame ghost showed smears of the source captions, so only the clean region is used.

### 2.3 Decoding
`Reader` = one ffmpeg process per shot: `-ss <in> … crop=…,setpts=(PTS-STARTPTS)/speed,fps=30` → raw RGBA pipe →
`skia.Image.fromarray`. Decoders open lazily at the correct offset, so each of the 4 parallel render chunks can
start mid-shot. The opening shot runs at 0.88× to stretch a 3.3 s span over 3.7 s.

---
## 3. Colour grading
Each grade is a Skia colour filter = **3×3 matrix** (saturation + channel gains) composed with a **256-entry
per-channel LUT**:
```
saturation:  M = s·I + (1−s)·[lr lg lb] per row, Rec.709 luma (0.2126, 0.7152, 0.0722); rows × gains (r, g, b)
LUT:         y = x·2^ev
             y = y / (1 + 0.25·max(0, y − 0.8))        soft highlight roll-off
             y = lift + (1 − lift)·clip(y)
             y = y^(1/γ)
             y = y + c·(y²(3 − 2y) − y)                S-curve that keeps shadow detail
```
| Grade | sat | gains (r,g,b) | ev | contrast | used for |
|---|---|---|---|---|---|
| hook | .42 | 1.03 .99 .93 | −.30 | .45 | opening portrait (tames the purple stage) |
| bw | 0 | – | −.75 | .55 | B&W close-up |
| muted | .45 | 1.0 .99 .97 | −.35 | .35 | "didn't go as planned" |
| struggle / deep | .30 / .25 | .96 .99 1.04 (cool) | −.50 / −.62 | .40 / .45 | Part II |
| bright | .72 | 1.05 1.0 .91 (warm) | −.02 | .30 | turning point, comeback |
| lesson | .28 | 1.03 1.0 .95 | −.45 | .35 | Part V |

Global finishing: a radial vignette (0 inside 45 % radius, up to 0.62 opacity in hook/struggle, 0.48 elsewhere)
and **film grain**. Grain = 6 precomputed half-resolution Gaussian fields, upscaled 2× (coarser, filmic), clipped
at ±3σ, cycled per frame, added to RGB at strength 5 (7 in the struggle).

---
## 4. Typography
- Two families: **Anton** (display) and **Inter** (captions and kickers). One accent colour: gold `#F2C14E` on
  warm white `#F4F1EA` over ink `#0A0A0B`.
- Tracking is applied per glyph advance (`measureText(ch) + tracking`).
- **Masked rise reveal**: a clip rect spans the line's ascent×1.08 to descent×1.25. The text slides up from
  below by `(1 − easeOutExpo(p))·slotHeight` over ≈0.45 s, alpha `min(1, 3p)`.
- **Kickers** type on: `chars = round(len · easeOutCubic(p))` over 0.6 s.
- **Captions**: Inter SemiBold 50 px at y≈1500 (inside the Reels safe area), soft blurred shadow
  (σ = 0.12·size), emphasis words in gold. Only the latest phrase is shown, which removed a 2-frame overlap at
  29.6 s. Lines wider than 880 px wrap into two at the split that minimises the width difference.
- Safe zones: key text within x 90–990 and y 250–1520.

---
## 5. Motion graphics (scene functions in `render.py`)
| Scene | Method |
|---|---|
| **Age timeline** (Part I) | World coordinates `X(age) = 540 + 560·(age − 23)`. Camera pans with smoothstep between ages. The line draws progressively. A parallax grid (140 px, factor 0.45) adds depth. Node labels use masked reveals. Five pins pop with easeOutBack (85 ms stagger) and grey out once things "didn't go as planned". At "lost everything" the line beyond 26 **snaps** into seven 96 px segments: `y = 900·t²` and rotation `±60°·t`, starts staggered 35 ms per segment plus up to 40 ms random, fading out over 0.6 s. |
| **Gym grid** (Part II) | 7×7 dumbbell icons appear by radial distance (`delay = 0.75·d/4.3 + U(0, 0.1)`, easeOutBack scale). On "setback" each icon greys out and falls: `y += 1400·t²`, `rot = U(−150°, 150°)·t`, with random 0–0.3 s starts. |
| **Struggle staircase** | FAILURE → REBUILD → TRY AGAIN → FAILURE AGAIN. Each line's `level = Σ easeOutCubic(progress of every later line)`. `level ≤ 1` interpolates size 124 → 50 px, y 1300 → 1150, alpha 1 → .38; older lines stack upward 58 px apart. The shrink starts 70 ms before the next line rises, so they push rather than overlap. |
| **2.5D model diagram** (Part III) | Cards (glass fill 7 %, 42 % stroke, final card solid gold) and drawn arrows are rendered to an offscreen surface. The plane is rotated `rx: 18° → 5°`, `ry: −7° → 5°`, zoom 1.07 → 1.0, perspective distance 2400 px. Its 4 corners are projected and the surface is drawn through `Matrix.setPolyToPoly(corners → projected)`. The old model ("OWNING GYMS") is struck through and recedes first. |
| **Profit curve** (Part IV) | `y(x) = 0.92·x^2.4 + 0.04·x·sin(13x) + 0.03`, 120 points revealed with smoothstep over 1.8 s, gold stroke 6 px, gradient area fill (32 % → 0), radial glow on the moving head. No axis numbers: only verified claims appear on screen. |
| **Portfolio cards** | Gym Launch, Prestige Labs, ALAN (as listed by Acquisition.com) slide in with easeOutExpo (160 ms stagger) and leave on an ease-in-out. |
| **Hook type** | "LOST" / "EVERYTHING." reveal on their words. "TWICE." slams in (scale 1.35 → 1.0 in 0.18 s) while earlier lines dim to 42 %, then a gold rule draws in. |
| **Ending** | A warm radial "sunrise" rises from below over 8 s (Screen blend). Text blocks reveal on their words, then dim and lift for the next block. "BUILD AGAIN." scales 1.18 → 1.0 and keeps a 2.5 % slow push. |
| **Light sweep** | A ±260 px linear gradient band rotated ≈20°, Screen blend, 12–14 % peak, moving across in 1.1–1.4 s. |
| **Flash** | Radial warm-white Screen layer: 70 ms rise to 29.64 s, `exp(−t/0.16)` decay. Covers the struggle → turning-point cut. |
| **Camera shake** | For each impact: `dx = A·e^(−t/0.09)·sin(90t)`, `dy = A·e^(−t/0.09)·cos(77t)` for 0.5 s (A = 5–16 px), applied to base + overlays but not to captions. |
| **Chapter tags** | "PART I · THE BEGINNING" … gold bar + type-on kicker, ≈2.5 s each. |

### Rendering
- Per frame: clear → shake transform → base (window footage or ghost + motion graphics) → overlays → vignette →
  captions → global FX (sweeps, flash, fades) → `toarray()` → grain → x264 pipe.
- **4 parallel chunks** of 450 frames, `libx264 -crf 11`, joined with the concat demuxer (≈4 min on 4 cores).
- `--stills t1,t2,…` renders a labelled contact sheet for review; `--clean` omits captions (clean master).

---
## 6. Music edit (`music_track.py`, `tools/analyze_music.py`)

### 6.1 Analysis
- `librosa.beat.beat_track` (start 92 BPM, tightness 200). A least-squares line through the beat times of the
  beat section gives **period 0.65211 s = 92.01 BPM** (residual σ 18 ms). Bar = 2.6084 s.
- **Downbeat phase**: search offsets ±0.30 s (10 ms steps) around the intro chord spacing. Maximise mean
  low-band (<120 Hz, kick) + 0.5×full-band onset strength sampled on the bar grid → first downbeat **10.48 s**
  (kick on 1 and 3, snare on 2 and 4).
- Key: Krumhansl–Schmuckler correlation of mean CQT chroma → **E minor** (r = 0.79).
- Sections: agglomerative clustering of MFCCs → 0 | 10.5 | 41.4 | 62.1 | 84.0 | 104.4 | 113.8. Outro chord onsets
  107.03, 109.64, **113.24**.

### 6.2 Arrangement (every join on a downbeat, transient pre-roll 40 ms)
| Output | Source | Processing |
|---|---|---|
| 0 – 8.21 | 2.23 – 10.44 (piano intro) | equal-power fade-in 0.35 s, +6.5 dB, linear dip to −7 dB from 7.80 s (pre-drop "suck") |
| **8.21** – 18.34 | 10.44 – 20.57 (real drop) | contiguous with the intro, so no fade at the join |
| 18.34 – 18.89 | 20.57 → | **tape-stop** + 1.6 s hall tail on its last 250 ms |
| 19.14 – 29.58 | 0 – 10.44 (intro again) | time-varying LPF 650 Hz, opening to 5.2 kHz over 27.55–29.55 s; +32 % hall; +7.5 dB |
| **29.58** – 40.01 | bar 4 → bar 8 (20.87 – 31.31) | second drop on the flash |
| 40.01 – 47.40 | bar 12 → (41.74 – 49.13) | brighter layer on "MILLIONS"; 50 ms fade + 2.0 s hall tail at the stop |
| 47.40 – 60 | 105.04 → (outro) | `offset = 55.60 − 113.24`, so the last chord lands on "BUILD AGAIN."; +7 dB; a 3.6 s hall tail on that chord rings out to the end; fade 59.2–60 |

- **Tape-stop**: `rate(t) = (1 − t/T)^1.6`, `pos = Σ rate`, linear-interpolated read, gain `(1 − t/T)^0.7`, T = 0.55 s.
- **Time-varying low-pass**: 2nd-order Butterworth recomputed every 512 samples with the filter state (`zi`)
  carried across blocks, so the sweep has no clicks.
- **Hall tail**: stereo noise × `exp(−6.9·t/RT60)`, low-passed at 4.5 kHz, FFT-convolved.
- **Fades**: equal-power (sin²/cos²).

---
## 7. Sound design (synthesised, `audio.py`)
| Sound | Recipe |
|---|---|
| Boom / impact | sine with pitch glide `34 + 66·e^(−t/(0.10+0.06s))` Hz, decay `0.45+0.9s` s; band-noise transient sweeping 1.5 kHz → 120 Hz; for big hits, inharmonic partials 196/311/467/743/1187 Hz (1.1 s decay); `tanh(1.5x)` saturation; hall reverb |
| Whoosh | white noise through a band-pass whose centre glides f0 → f1 (first 55 %) → f2, envelope `sin(πp)^2.2`, panned |
| Riser | high-passed noise (300 Hz → 9 kHz exponential) + two exponential sine glides (f and 1.5f), envelope `p^2.2` |
| Reverse swell | boom → 80 % wet hall → reversed → normalised; leads into a cut |
| Heartbeat | "lub-dub": 52 Hz then 46 Hz thumps 170 ms apart, 130 ms decay. Locked to the track grid: every half-bar (1.304 s) from 19.22 s, then every beat (0.652 s) from 27.05 s as the riser builds |
| Tick / pop / crack / debris | 2.4 kHz sine with 7 ms decay + noise click; pitch-dropping sine (1200 → 600 Hz); high-passed noise burst + small boom; randomised ticks |
| Shimmer | tremolo sine cluster retuned to the track key (E5 B5 E6 G6) on the flash |

Placement follows the picture (impacts on LOST / TWICE / setback / flash / GYM LAUNCH / MILLIONS /
ACQUISITION.COM / BUILD AGAIN; whooshes on pans and fast cuts). **Not every cut gets a sound.**

---
## 8. Mix & master
- **VO chain** (ffmpeg): HPF 75 Hz → −2 dB @ 220 Hz → +2.5 dB @ 3.2 kHz → +1.5 dB high shelf @ 9 kHz →
  de-esser → compressor (−22 dB, 3:1, 8/140 ms, +4 dB) → loudnorm −16 LUFS.
- **3-band ducking**:
  1. Envelope at 1 kHz frame rate = block max of |VO|, normalised by its 90th percentile.
  2. Map to a 0..1 target: `clip((20·log10(x) + 30)/18, 0, 1)`.
  3. Asymmetric one-pole: attack 40 ms, release 320 ms.
  4. Split the music with zero-phase 4th-order Butterworth filters (`sosfiltfilt`): low < 250 Hz,
     high > 4.5 kHz, mid = residual (so the bands sum back exactly).
  5. Gains `1 − depth·d` with depths low 0.45, **mid 0.68 (≈ −10 dB)**, high 0.50. The voice's band clears while the
     beat keeps its weight and air.
- **Level staging** (integrated, EBU R128): music = VO − 12 LU (post-duck), SFX = VO − 11 LU.
  Measured while speaking: VO −16.0 dB vs music −27.9 dB (**12 dB gap**).
- **Master**: gain to −14 LUFS, then `aresample=192000 → alimiter → aresample=48000` (4× oversampled, so
  inter-sample peaks are caught). The ceiling is iterated until the measured true peak is ≤ −1 dBTP.
  Result: **−14.0 LUFS, −1.4 dBTP**.

---
## 9. QC
- **Frames**: sample both sides of every cut (`qc_frames.py`) for caption overlaps, late shots, lingering overlays
  and transition collisions.
- **Audio** (`qc_audio.py`): per-stem loudness, 2 s VO/music/SFX table, speech-gated gap, click ratio at each
  music edit, linear spectrograms, A/V cross-correlation (0 samples).
- **Lesson learned**: a log-frequency spectrogram showed a "constant 1.2 kHz tone". A Welch PSD and a linear
  spectrogram proved it was a display artifact. Check in linear frequency before "fixing" a tone.

## 10. Delivery
- Final: x264 High@4.2, 2-pass 20 Mbps (max 25), yuv420p BT.709, GOP 60, AAC 320 kbps 48 kHz, `+faststart`.
- Clean master (no captions): CRF 12. Audio-only revisions are re-muxed with `-c:v copy` (no picture re-encode).
