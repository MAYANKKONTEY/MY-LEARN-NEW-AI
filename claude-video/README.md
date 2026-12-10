# What Can Claude Actually Do? (YouTube video)

A 2:52 YouTube video (1080p, 30 fps) about seven things Claude can do. It uses the [Claude Code City](../claude-code-city) Minecraft build as real demo footage. The script, animations, captions, thumbnail and music were all made with Claude, and the voice is a free, open-source AI voice (Piper "Ryan").

## Files

| File | What it is |
|---|---|
| `What-Can-Claude-Actually-Do.mp4` | The finished video |
| `What-Can-Claude-Actually-Do.en.srt` / `.vtt` | Closed captions (upload the `.srt` in YouTube Studio → Subtitles) |
| `thumbnail.png` | 1280×720 thumbnail |
| `script.md` | Script, title options, description and chapters |

## How it was made

1. **`tts.py`**: narration with the Piper voice, one clip per sentence, plus caption timings (`timing.json`)
2. **`build_timeline.py`**: lays the scenes end to end and writes `stage/timeline.js`
3. **`mesh.py`**: turns the Minecraft city into one optimized 3D mesh (`stage/mesh.js`)
4. **`stage/index.html`**: every scene as animated HTML + three.js, drawn frame by frame
5. **`render.js`**: renders the frames with Playwright (Chromium)
6. **`audio_mix.py`**: original synthesized music, sound effects, ducking under the voice
7. **ffmpeg**: frames + audio into the MP4

```bash
pip install piper-tts numpy scipy
python3 ../claude-code-city/generate.py
python3 tts.py "$(which piper)" path/to/en_US-ryan-high.onnx
python3 build_timeline.py
python3 mesh.py
node render.js frames 0 5167
python3 audio_mix.py
ffmpeg -framerate 30 -i frames/%05d.jpg -i mix.wav -c:v libx264 -crf 19 -pix_fmt yuv420p -c:a aac -b:a 192k -af loudnorm=I=-14:TP=-1.5 What-Can-Claude-Actually-Do.mp4
```

The Piper voice model is at [rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices) (`en/en_US/ryan/high`).

## Chapters

```
0:00 I asked Claude to build a Minecraft city
0:30 1. It builds real things
0:55 2. It writes
1:11 3. It makes things you can click
1:27 4. It reads your files
1:41 5. It researches
1:57 6. It works with your apps
2:12 7. It directs other AI tools
2:29 Is Claude perfect?
```
