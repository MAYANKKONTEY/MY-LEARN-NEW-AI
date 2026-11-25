"""Word timing + caption phrases for the edit.

Input : assets/vo/VO_edited_tightened.wav + vo_edit_words.json (faster-whisper word timestamps)
Output: project/timing.json (word + phrase times on the OUTPUT timeline) and exports/captions.srt
Whisper word starts can land early inside a pause, so each start is snapped to the end of
the silence it falls in.
"""
import json, re, subprocess, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VO_OFFSET = 0.5          # VO starts 0.5 s into the video (black open + impact first)

words = json.load(open(f"{ROOT}/assets/vo/vo_edit_words.json"))
log = subprocess.run(["ffmpeg", "-i", f"{ROOT}/assets/vo/VO_edited_tightened.wav", "-af",
                      "silencedetect=noise=-38dB:d=0.12", "-f", "null", "-"],
                     capture_output=True, text=True).stderr
starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", log)]
ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", log)]
sil = list(zip(starts, ends))
for w in words:
    for a, b in sil:
        inside = a - 0.02 <= w["s"] < b
        leading = w["s"] <= a < w["s"] + 0.3 and b < w["e"]   # whisper start before the pause
        if inside or leading:
            w["s"] = round(b, 3)
            w["e"] = max(w["e"], w["s"] + 0.08)
    w["s"] += VO_OFFSET; w["e"] += VO_OFFSET

# Caption phrases (None = shown as headline typography instead of a caption)
PHRASES = [
    ("Alex Hormozi built", []), ("multiple businesses worth millions,", ["millions,"]),
    ("but here's what", []), ("most people don't know...", []),
    (None, "He lost everything. Twice."),
    ("At 23,", ["23,"]), ("he left his consulting career", ["consulting"]),
    ("to build his first gym.", ["first", "gym."]),
    ("He opened multiple locations,", ["locations,"]), ("but things didn't go as planned.", []),
    ("By 26,", ["26,"]), ("he had lost everything.", ["lost", "everything."]),
    ("But he didn't quit.", ["quit."]), ("He went back to the drawing board,", ["drawing", "board,"]),
    ("launched more gyms,", []), ("and faced another major setback.", ["setback."]),
    ("This time, he needed", []), ("a completely different business model.", ["different"]),
    ("That's when he reinvented", ["reinvented"]), ("Gym Launch.", ["Gym", "Launch."]),
    ("Instead of just owning gyms,", []), ("he helped other gym owners", ["owners"]),
    ("grow theirs", []), ("through a licensing model.", ["licensing"]),
    ("And suddenly,", []), ("everything changed.", ["changed."]),
    ("The business generated", []), ("millions in profit.", ["millions", "profit."]),
    ("He built more companies,", []), ("expanded his portfolio,", ["portfolio,"]),
    ("and eventually created", []), ("Acquisition.com.", ["Acquisition.com."]),
    ("His story proves one thing.", ["one", "thing."]),
    (None, "Losing everything doesn't mean you're finished."),
    (None, "Sometimes, it means you need a better model."),
    (None, "You can always build again."),
]
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
phrases, i = [], 0
for text, emph in PHRASES:
    target = norm(text if text else emph)
    acc, toks = "", []
    while norm(acc) != target:
        if i >= len(words) or len(norm(acc)) > len(target):
            raise SystemExit(f"alignment failed at: {text or emph} (have '{acc}')")
        toks.append(words[i]); acc += words[i]["w"]; i += 1
    phrases.append({"text": text, "spoken": text or emph, "caption": text is not None,
                    "emph": emph if text else [], "s": toks[0]["s"], "e": toks[-1]["e"],
                    "words": toks})
for k, p in enumerate(phrases):         # hold until next phrase if the gap is short
    nxt = phrases[k + 1]["s"] if k + 1 < len(phrases) else p["e"] + 0.6
    p["show_until"] = nxt if nxt - p["e"] < 0.6 else p["e"] + 0.35

json.dump({"vo_offset": VO_OFFSET, "words": words, "phrases": phrases},
          open(f"{ROOT}/project/timing.json", "w"), indent=1)

def ts(t):
    h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s % 1) * 1000)):03d}"
with open(f"{ROOT}/exports/captions.srt", "w") as f:   # full transcript incl. headline lines
    for k, p in enumerate(phrases, 1):
        f.write(f"{k}\n{ts(p['s'])} --> {ts(p['show_until'])}\n{p['spoken']}\n\n")
for p in phrases:
    print(f"{p['s']:6.2f}-{p['show_until']:6.2f} {'CAP' if p['caption'] else 'HDL'}  {p['spoken']}")
