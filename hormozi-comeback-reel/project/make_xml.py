#!/usr/bin/env python3
"""Write a Premiere Pro / Final Cut 7 XML (xmeml v4) of the edit for hand-off.

Tracks:  V1 footage cuts (source in/out from render.py SHOTS)   V2 clean master render (reference, picture-locked)
         A1 voiceover stem   A2 music stem   A3 SFX stem
Crops, grades, motion graphics and type are baked into the clean master on V2; V1 gives an editor
the real source in/outs to re-crop or re-grade in Premiere. Relink media on import (paths point at this folder).
"""
import os, sys, html
sys.argv = [sys.argv[0]]
from render import SHOTS, ROOT, FPS
from xml.sax.saxutils import escape

FOOT = {"stage": ("Hormozi_StageTalk_PurpleSet.mp4", 24, 102.1), "qa": ("Hormozi_QandA_NavySet.mp4", 24, 117.9),
        "desk": ("Hormozi_Desk_WhiteStudio.mp4", 30, 80.6)}
def url(rel): return "file://localhost" + escape(os.path.join(ROOT, rel).replace(" ", "%20"))
def rate(tb=FPS): return f"<rate><timebase>{tb}</timebase><ntsc>FALSE</ntsc></rate>"
def f(t): return int(round(t * FPS))

files_done = set()
def file_el(fid, name, path, dur_s, video=True, w=1440, h=2560):
    if fid in files_done: return f'<file id="{fid}"/>'
    files_done.add(fid)
    media = (f"<video><samplecharacteristics><width>{w}</width><height>{h}</height></samplecharacteristics></video>" if video else "")
    media += "<audio><samplecharacteristics><depth>24</depth><samplerate>48000</samplerate></samplecharacteristics><channelcount>2</channelcount></audio>"
    return (f'<file id="{fid}"><name>{escape(name)}</name><pathurl>{url(path)}</pathurl>{rate()}'
            f"<duration>{f(dur_s)}</duration><media>{media}</media></file>")

v1 = []
for i, sh in enumerate(SHOTS):
    if sh["kind"] != "win": continue
    name, _, dur = FOOT[sh["src"]]
    n_in = f(sh["ss"]); n_out = n_in + f(sh["t1"]) - f(sh["t0"])
    note = f' (speed {sh["speed"]}x in final)' if sh.get("speed", 1) != 1 else ""
    v1.append(f'<clipitem id="v1-{i}"><name>{escape(name)} — shot {i}{note}</name><enabled>TRUE</enabled>'
              f'<duration>{f(dur)}</duration>{rate()}<start>{f(sh["t0"])}</start><end>{f(sh["t1"])}</end>'
              f'<in>{n_in}</in><out>{n_out}</out>{file_el("file-" + sh["src"], name, "assets/footage/" + name, dur)}</clipitem>')
v2 = [f'<clipitem id="v2-master"><name>CLEAN MASTER (graphics + grade baked)</name><enabled>TRUE</enabled><duration>1800</duration>{rate()}'
      f'<start>0</start><end>1800</end><in>0</in><out>1800</out>'
      f'{file_el("file-master", "Hormozi_Comeback_60s_CLEAN_MASTER.mp4", "exports/Hormozi_Comeback_60s_CLEAN_MASTER.mp4", 60, True, 1080, 1920)}</clipitem>']
audio = []
for k, (stem, label) in enumerate([("vo", "VO"), ("music", "MUSIC"), ("sfx", "SFX")]):
    audio.append(f'<track><clipitem id="a-{stem}"><name>{label} stem</name><enabled>TRUE</enabled><duration>1800</duration>{rate()}'
                 f'<start>0</start><end>1800</end><in>0</in><out>1800</out>'
                 f'{file_el("file-" + stem, stem + ".wav", "exports/stems/" + stem + ".wav", 60, False)}'
                 f'<sourcetrack><mediatype>audio</mediatype><trackindex>1</trackindex></sourcetrack></clipitem></track>')
xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE xmeml>
<xmeml version="4">
<sequence id="seq-hormozi"><name>Hormozi — The Comeback (60s, 9x16)</name><duration>1800</duration>{rate()}
<media>
<video><format><samplecharacteristics>{rate()}<width>1080</width><height>1920</height><pixelaspectratio>square</pixelaspectratio><fielddominance>none</fielddominance></samplecharacteristics></format>
<track>{"".join(v1)}</track>
<track>{"".join(v2)}</track>
</video>
<audio>{"".join(audio)}</audio>
</media>
</sequence>
</xmeml>
'''
open(f"{ROOT}/project/Hormozi_Comeback_Premiere.xml", "w").write(xml)
print("wrote project/Hormozi_Comeback_Premiere.xml with", len(v1), "footage cuts")
