#!/usr/bin/env python3
"""Lay scenes end to end, convert caption times to absolute, export timeline.js."""
import json, os, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30
timing = json.load(open(os.path.join(HERE, "timing.json")))
TITLES = {
    "build": ("01", "It builds real things"), "write": ("02", "It writes"),
    "make": ("03", "It makes things you can click"), "files": ("04", "It reads your files"),
    "research": ("05", "It researches"), "apps": ("06", "It works with your apps"),
    "tools": ("07", "It directs other AI tools"),
}
scenes, captions = [], []
t = 0.0
for s in timing:
    off = 2.2 if s["id"] == "hook" else 0.7
    start = t
    narr = start + off
    end = narr + s["duration"] + (5.5 if s["id"] == "outro" else 0.0)
    sents, cur = [], None
    for c in s["captions"]:
        a, b = narr + c["start"], narr + c["end"]
        captions.append({"start": round(a, 3), "end": round(b, 3), "text": c["text"]})
        if cur and a <= cur["end"] + 0.05:
            cur["end"] = round(b, 3); cur["text"] += " " + c["text"]
        else:
            cur = {"start": round(a, 3), "end": round(b, 3), "text": c["text"]}
            sents.append(cur)
    scenes.append({"id": s["id"], "start": round(start, 3), "narr": round(narr, 3),
                   "end": round(end, 3), "title": TITLES.get(s["id"]), "sentences": sents})
    t = end
# voice envelope for the waveform scene
with wave.open(os.path.join(HERE, "tts", "tools.wav")) as w:
    a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    sr = w.getframerate()
hop = sr // FPS
env = [round(float(np.sqrt(np.mean(a[i:i + hop] ** 2))), 4) for i in range(0, len(a), hop)]
tl = {"fps": FPS, "duration": round(t, 3), "scenes": scenes, "captions": captions, "toolsEnv": env}
open(os.path.join(HERE, "stage", "timeline.js"), "w").write("window.TL=" + json.dumps(tl) + ";\n")
json.dump(tl, open(os.path.join(HERE, "timeline.json"), "w"), indent=1)
for s in scenes:
    print("%-9s %6.2f -> %6.2f (narr %6.2f)" % (s["id"], s["start"], s["end"], s["narr"]))
print("total %.2f s = %d frames" % (t, round(t * FPS)))
