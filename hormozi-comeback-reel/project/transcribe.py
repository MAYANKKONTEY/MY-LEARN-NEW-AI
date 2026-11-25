#!/usr/bin/env python3
"""Word-level transcription with faster-whisper, used to (1) pick the better VO take and (2) time captions.

  python3 transcribe.py take.wav [more.wav ...]   -> writes <file>_words.json next to each input

Prints the transcript, the mean segment log-probability (higher = cleaner, more confident read) and
any low-confidence words, which is how take A was chosen over take B.
Audio is decoded with ffmpeg and passed as a NumPy array (avoids PyAV version mismatches).
"""
import sys, json, subprocess
import numpy as np
from faster_whisper import WhisperModel

model = WhisperModel("small.en", device="cpu", compute_type="int8")
for path in sys.argv[1:]:
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ar", "16000", "-ac", "1", "-f", "f32le", "-"],
                         capture_output=True).stdout
    audio = np.frombuffer(pcm, dtype=np.float32)
    segs, _ = model.transcribe(audio, word_timestamps=True, beam_size=5,
                               initial_prompt="Alex Hormozi, Gym Launch, Acquisition.com")   # proper-noun hints
    words, text, lp = [], [], []
    for s in segs:
        text.append(s.text); lp.append(s.avg_logprob)
        for w in s.words:
            words.append({"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3), "p": round(w.probability, 3)})
    json.dump(words, open(path.rsplit(".", 1)[0] + "_words.json", "w"), indent=0)
    print("==", path, "avg_logprob", round(sum(lp) / len(lp), 3))
    print("".join(text))
    print("low-confidence words:", [(w["w"], w["s"], w["p"]) for w in words if w["p"] < 0.6])
