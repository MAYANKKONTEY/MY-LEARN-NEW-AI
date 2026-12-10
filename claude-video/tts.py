#!/usr/bin/env python3
"""Narration with the free Piper 'Ryan' voice, one WAV per sentence, plus timings."""
import json, os, re, subprocess, wave, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PIPER = sys.argv[1]
MODEL = sys.argv[2]
OUT = os.path.join(HERE, "tts")
SR = 22050
SCENES = [
 ("hook", "I asked Claude to turn my Minecraft world into an entire city. A skyscraper over 150 blocks tall. Parks, roads, cars, a stadium. And on the hill behind it, giant white letters: CLAUDE CODE. Hollywood style. It didn't just give me ideas. It wrote the code, started real Minecraft servers to test it, and handed me one file. One command, and the whole city builds itself. So today: what can Claude actually do? Let's go!"),
 ("build", "Number one: it builds real things. This is Claude Code. You describe what you want in plain English, and it plans the work, writes the code, runs it, and fixes its own mistakes. For my city, it generated over 6,000 Minecraft commands, tested them on three different game versions, and checked 120 random blocks to make sure each one landed in the right place. All 120 did."),
 ("write", "Number two: it writes. Emails, essays, captions, cover letters, and YouTube scripts. In fact, the script you're hearing right now? Claude wrote it. Give it your notes, and it can match your style, or make it shorter, funnier, or simpler."),
 ("make", "Number three: it makes things you can see and click. Ask for a study planner, a quiz, a dashboard, or a tiny game, and Claude builds a working web page you can open and share with a link. It even made a 3D preview of my city before I opened Minecraft."),
 ("files", "Number four: it reads what you give it. Drop in a long PDF, a spreadsheet, or a screenshot, and just ask. Summarize this chapter. Find the bug in my code. What does this chart actually say?"),
 ("research", "Number five: it researches. Claude can search the web, read the pages, and show you where each fact came from. When it needed the exact data pack rules for the newest Minecraft version, it looked them up on the Minecraft Wiki instead of guessing."),
 ("apps", "Number six: it works with your apps. Connect Gmail, Google Calendar, Drive, Notion, or Slack, and Claude can find that one email, plan your week, or draft a reply. And you stay in control of what it's allowed to do."),
 ("tools", "Number seven: it can direct other AI tools. This voice? It's AI. Claude wrote the words and ran a free, open-source voice model to turn them into speech. Then it put this whole video together: the animations, the captions, and the music."),
 ("outro", "Now, Claude isn't magic. It can make mistakes, so double-check anything important, just like you would with a smart friend. But if you can explain what you want, Claude can help you build it. So, what should I ask Claude to build next? Tell me in the comments, and subscribe so you don't miss it!"),
]
SPOKEN = [("CLAUDE CODE", "Claude Code"), ("3D", "3 D"), ("PDF", "P.D.F."), ("open-source", "open source")]


def sentences(text):
    parts = re.split(r"(?<=[.?!])\s+", text.strip())
    return [p for p in parts if p]


def chunks(sentence, max_words=7):
    words = sentence.split()
    if len(words) <= max_words:
        return [sentence]
    n = -(-len(words) // max_words)
    size = -(-len(words) // n)
    return [" ".join(words[i:i + size]) for i in range(0, len(words), size)]


def synth(text, path, scale):
    for a, b in SPOKEN:
        text = text.replace(a, b)
    subprocess.run([PIPER, "-m", MODEL, "-f", path, "--length-scale", str(scale)],
                   input=text.encode(), check=True, capture_output=True)
    with wave.open(path) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)


def trim(a, thr=250):
    idx = np.nonzero(np.abs(a) > thr)[0]
    if not len(idx):
        return a
    s = max(0, idx[0] - int(0.02 * SR))
    e = min(len(a), idx[-1] + int(0.06 * SR))
    return a[s:e]


os.makedirs(OUT, exist_ok=True)
timing = []
for sid, text in SCENES:
    pieces, caps, t = [], [], 0.35
    lead = np.zeros(int(0.35 * SR), dtype=np.int16)
    pieces.append(lead)
    for k, s in enumerate(sentences(text)):
        a = trim(synth(s, os.path.join(OUT, "tmp.wav"), 1.0))
        dur = len(a) / SR
        cs = chunks(s)
        total = sum(len(c) for c in cs)
        ct = t
        for c in cs:
            cd = dur * len(c) / total
            caps.append({"start": round(ct, 3), "end": round(ct + cd, 3), "text": c})
            ct += cd
        pieces.append(a)
        gap = 0.32 if s.endswith((".", "!", "?")) else 0.2
        pieces.append(np.zeros(int(gap * SR), dtype=np.int16))
        t += dur + gap
    pieces.append(np.zeros(int(0.45 * SR), dtype=np.int16))
    audio = np.concatenate(pieces)
    path = os.path.join(OUT, sid + ".wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(audio.tobytes())
    timing.append({"id": sid, "text": text, "duration": round(len(audio) / SR, 3), "captions": caps})
    print(sid, round(len(audio) / SR, 2))
os.remove(os.path.join(OUT, "tmp.wav"))
json.dump(timing, open(os.path.join(HERE, "timing.json"), "w"), indent=1)
print("total", round(sum(s["duration"] for s in timing), 1))
