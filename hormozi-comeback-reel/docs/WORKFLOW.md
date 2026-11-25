# Workflow: from brief to delivery

The brief was an SOP for a 60 s "Metro Media House"-style premium business documentary about Alex Hormozi's
comeback, plus 5 source clips and 5 stills. This is the order the work was actually done in, including
every review round and what it changed.

## 1. Read the brief, resolve contradictions (before any editing)
The brief said "100 % faceless" but also asked for a "portrait reveal" and "Alex looking confident", and every
supplied clip was Hormozi on camera with captions burned in. Three questions went to the client:
| Question | Decision |
|---|---|
| Faceless vs the uploaded clips | **Use the uploaded clips** as the main picture |
| Where B-roll comes from (no Premiere/AE, no stock licence, ElevenLabs free tier) | **Motion-graphics documentary** built in code |
| Voiceover | **ElevenLabs**, noting the free plan is non-commercial |

## 2. Fact-check the script
Web research against Hormozi's own published timeline and Acquisition.com's pages:
left consulting at 23 → 5 gym locations by 24 → closed the 6th and lost everything at 26 → relaunched (≈32–33 gym
launches) and lost everything again → licensing as a last resort → ≈$3M profit in 6 months → 2021 sale of
Gym Launch + Prestige Labs at a $46.2M valuation → Acquisition.com. Outcome:
- One line changed ("created" → **"reinvented** Gym Launch").
- On-screen numbers limited to what is verified (ages, "5 locations", company names). Profit is shown as
  "millions", the launch count is not shown, and the early losses are noted as self-reported.

## 3. Voiceover
Generate 2 takes (ElevenLabs v4, "Atlas") → transcribe both → pick take A (§1.1 in ALGORITHMS) →
`vo_edit.py` tightens pauses 60.03 → 56.12 s → re-transcribe → `timing.py` snaps word starts and builds caption phrases.

## 4. Footage survey & crops
- `footage_survey.py` contact sheets showed: stage talk (purple set, flip chart, podium), Q&A (navy set, split
  screens with an audience member), desk (white studio, graphic insets). The other two desk clips carried full-frame graphic overlays (a level selector, a script panel) and were not used.
- A first contact sheet mislabelled times (frame index × 2 bug in the drawtext label) and was caught when
  extracted frames didn't match. It was re-run with correct timestamps.
- Scene-cut spans + caption-band measurements → crop windows → `shots_preview.py` check. The desk clip's
  captions sit lower (61–66 %), so it moved from full-bleed into the window style as well.

## 5. Design system & first render
Window layout (1080×1270 soft-edged footage, text on the feathered area), Anton + Inter, one gold accent, chapter
tags, grain/vignette, editorial grades. A Skia API smoke test came first (`scale()` has no pivot argument, so a
`scale_at` helper was added; `TableColorFilter.MakeARGB` instead of `ColorFilters.TableARGB`).

## 6. Review rounds (stills → fixes)
| Round | Found | Fix |
|---|---|---|
| 1 | Words occurring twice ("gym", "build", "millions") triggered graphics at the wrong moment | `wt(word, after=t)` lookup instead of first-occurrence dict |
| 1 | Ghost backgrounds too sharp; showed an audience member | Hormozi-only spans, 45×80 decode, darker grade |
| 2 | Ghosts showed smears of the source captions | Decode only the clean top region, cover-fit |
| 2 | Two captions visible for 2 frames at 29.6 s; long caption wrapped badly | Show only the latest phrase; balanced 2-line wrap |
| 2 | "BUILD AGAIN." touched the frame edges | 200 → 164 px, inside the 90–990 px safe zone |
| 2 | Portfolio cards top-heavy | Moved down 140–160 px |
| 3 (full render) | "TRY AGAIN." rose into the slot while "REBUILD." was still there | Shrink starts 70 ms before the next line rises (push transition); re-rendered that chunk only |
| 3 | Cut-boundary frames | All cuts on the intended frame; A/V in sync |

## 7. Audio (v1: original synthesised score)
SFX + score synthesised in NumPy, VO chain, ducking, master. QC found:
- master at −12.9 LUFS / 0.0 dBTP → gain-to-target + 4×-oversampled limiter loop → −14.0 / −1.4;
- comeback music only ~6 dB under the voice → deeper ducking and lower drums;
- a "constant 1.2 kHz tone" in the spectrogram → a log-scale display artifact (Welch PSD + linear view), so no change.

## 8. Delivery v1
Parallel render (captioned + clean), 2-pass x264 20 Mbps final, CRF 12 clean master, stems, SRT, Premiere XML,
README, CREDITS.

## 9. Music swap: "A Good Man with a Broken Heart"
1. `analyze_music.py` → 92.01 BPM, bar 2.6084 s, first downbeat 10.48 s, E minor, sections, outro chord 113.24 s.
2. Arrangement designed on the bar grid around story beats: drop on "TWICE.", tape-stop on "lost everything",
   low-passed piano for the struggle, second drop on the flash, brighter layer on "MILLIONS", outro chord on
   "BUILD AGAIN." (table in ALGORITHMS §6.2).
3. Sound design retuned: shimmer moved into E minor, heartbeat locked to the track's half-bar, a stop-hit at 47.4 s,
   the TWICE boom lowered (the real drop now carries it).
4. Ducking upgraded to 3 bands (mids −10 dB, lows/highs −5 dB).
5. QC: no clicks at joins (the flagged jumps are the intended drop transients); the first drop was contiguous
   with the intro, so a 4 ms fade-in that made a tiny notch was removed; the outro decayed too early, so a
   3.6 s hall tail was added to the last chord.
6. Audio re-muxed into both videos with `-c:v copy`; 0-sample A/V offset confirmed.

## Tools I'd reach for again
`render.py --stills` for fast design iteration · `qc_frames.py` on cut boundaries · speech-gated
balance in `qc_audio.py` · bar-grid editing for any licensed track.
