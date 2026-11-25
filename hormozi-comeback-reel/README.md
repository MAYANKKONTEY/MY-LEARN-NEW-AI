# AI Documentary Reel Pipeline: "Alex Hormozi: The Comeback"

A 60-second vertical (9:16) business-documentary reel, edited **entirely in code**. There is no Premiere or
After Effects. Python renders every frame (Skia), synthesises the sound design, re-cuts a music track on its
own beat grid, mixes against an AI voiceover, and masters for Instagram Reels / YouTube Shorts.

![storyboard](docs/img/storyboard.jpg)

| | |
|---|---|
| **Output** | 1080×1920, 30 fps, H.264 20 Mbps, AAC 48 kHz, −14 LUFS / −1.4 dBTP, 60.0 s ([`media/`](media/)) |
| **Picture** | Client footage re-framed above its burned-in captions, plus motion graphics: age timeline, 2.5D business-model diagram, profit curve, kinetic type, captions |
| **Voice** | ElevenLabs `eleven_v4`, library voice "Atlas – Deep, Gravelly Narrator", pauses tightened, word-aligned with faster-whisper |
| **Music** | "A Good Man with a Broken Heart", re-arranged on its 92 BPM bar grid so the drops land on story beats |
| **Sound design** | Impacts, whooshes, risers, heartbeat, tape-stop, all synthesised in NumPy |

## How it works
```
 script ─▶ fact-check ─▶ ElevenLabs VO (2 takes) ─▶ whisper pick ─▶ vo_edit.py (tighten pauses)
                                                                         │
 footage ─▶ footage_survey.py (spans, caption bands) ─▶ crops            ▼
                                   │                    transcribe.py ─▶ timing.py (word snap, caption phrases)
                                   ▼                                     │
            render.py  ◀───────────┴─────────────────────────────────────┤   (Skia, 4 parallel chunks)
              │                                                           │
 music ─▶ analyze_music.py ─▶ music_track.py ─▶ audio.py (SFX, VO chain, 3-band ducking, master)
              │                                         │
              └──────────────▶ export.sh ◀──────────────┘ ─▶ qc_frames.py / qc_audio.py
```
- **[docs/ALGORITHMS.md](docs/ALGORITHMS.md)**: every algorithm, formula and parameter (grading LUT, window
  compositing, 2.5D projection, caption snapping, bar-grid music edit, tape-stop, multiband ducking, mastering loop).
- **[docs/WORKFLOW.md](docs/WORKFLOW.md)**: the step-by-step process from brief to delivery, including each
  review round and the fix it produced.
- **[docs/CREDITS.md](docs/CREDITS.md)**: sources, licences and rights status.

![music edit](docs/img/music_edit.png)

## Repo map
| Path | What |
|---|---|
| `project/render.py` | The edit. `SHOTS` = cut list (source, in-point, crop, grade, push-in). Scene functions = motion graphics. Captions, grain, vignette, camera shake |
| `project/audio.py` | SFX synthesis, VO chain, 3-band ducking, level staging, true-peak-safe master (`--music synth` = original synthesised score) |
| `project/music_track.py` | Bar-grid re-arrangement of the music track (drops, tape-stop, low-pass sweep, outro alignment) |
| `project/vo_edit.py` | Pause tightening + section tempo for the voiceover |
| `project/transcribe.py` | faster-whisper word timestamps (and take selection) |
| `project/timing.py` | Word-start snapping + caption phrases → `timing.json`, `exports/captions.srt` |
| `project/make_xml.py` | Premiere/FCP7 XML hand-off (footage cuts + stems + clean master) |
| `project/render_all.sh`, `export.sh` | Parallel render; final encodes |
| `project/shots_preview.py` | Draw candidate crops on source frames |
| `tools/analyze_music.py` | Tempo, beat grid, downbeat phase, key, sections, onsets |
| `tools/footage_survey.py` | Timestamped contact sheets + continuous-shot spans |
| `tools/qc_frames.py`, `tools/qc_audio.py` | Visual and audio QC (cut frames, loudness balance, click check, A/V sync) |
| `assets/vo/vo_edit_words.json`, `project/timing.json`, `exports/captions.srt` | Timing data |
| `media/Hormozi_Comeback_60s_FINAL_1080x1920.mp4` | Final reel (Git LFS) |

## Run it
```bash
# system: ffmpeg, libegl1 (for skia-python), Inter font (fonts-inter)
pip install -r requirements.txt
./tools/get_fonts.sh                       # Anton -> assets/fonts/
# put media in place (not in the repo, see assets/README.md): footage, VO take, music track
cd project
python3 vo_edit.py takeA.wav ../assets/vo/VO_edited_tightened.wav
python3 transcribe.py ../assets/vo/VO_edited_tightened.wav && mv ../assets/vo/VO_edited_tightened_words.json ../assets/vo/vo_edit_words.json
python3 timing.py                          # -> timing.json, exports/captions.srt
python3 render.py --stills 1.6,8.5,31.4    # quick look -> review/
./render_all.sh && ./render_all.sh --clean # ~4 min on 4 cores
python3 audio.py                           # -> exports/stems/ (music, sfx, vo, mix)
./export.sh                                # -> exports/*.mp4
```

## Rights
The **footage** belongs to Acquisition.com. The **music track** was supplied without licence information.
The **voice** came from an ElevenLabs free plan (non-commercial, attribution required). The final video
is included here for reference and portfolio use; clear all three before any commercial use. All code,
motion graphics and synthesised sound in this folder are original. See [docs/CREDITS.md](docs/CREDITS.md).
