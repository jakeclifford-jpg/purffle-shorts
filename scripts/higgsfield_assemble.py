#!/usr/bin/env python3
"""Assemble a Tiny Histories Short the way ep03 (approved 2026-12-10) was made. See TASTE.md section 11.

Run in the Higgsfield sandbox, inside an episode folder that holds:
  m.json        render manifest (scenes[].narration)
  timing.json   {"durs": [...]} seconds per scene, from the voice's word timestamps
  voice.mp3     the narration, and v.wav (16 kHz mono) for faster-whisper
  media/sNNx.mp4  one Grok clip per scene

Writes caps.ass, cut/NN.mp4 and out.mp4 (1080x1920, 24 fps, about 5 Mb/s).
Usage: python higgsfield_assemble.py EPISODE_DIR [--fix "Doucette=Doucet" ...] [--out ep.mp4]
"""
import argparse
import json
import os
import re
import subprocess

FONT_DIR = "/usr/share/fonts/truetype/higgsfield"
STYLE = ("Style: C,Montserrat ExtraBold,78,&H0044B8F1,&H0044B8F1,&H00000000,&H90000000,"
         "0,0,0,0,100,100,0,0,1,5,3,5,60,60,0,1")
HDR = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{STYLE}
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
NO_BREAK = {"Why,", "why,", "says,"}  # short vocatives / speech tags stay with what follows


def words(wav: str) -> list[dict]:
    if os.path.exists("words.json"):
        return json.load(open("words.json"))
    import wave
    import numpy as np
    from faster_whisper import WhisperModel
    w = wave.open(wav)
    a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    if w.getnchannels() == 2:
        a = a.reshape(-1, 2).mean(1)
    segs, _ = WhisperModel("base.en", compute_type="int8").transcribe(a, word_timestamps=True, language="en")
    ws = [{"w": x.word.strip(), "s": x.start, "e": x.end} for s in segs for x in s.words]
    json.dump(ws, open("words.json", "w"))
    return ws


def chunks(ws: list[dict]) -> list[list[dict]]:
    out, cur = [], []
    for x in ws:
        cur.append(x)
        w = x["w"]
        if (len(cur) >= 4 or re.search(r'[.!?:;"]$', w)
                or (w.endswith(",") and len(cur) >= 2 and w not in NO_BREAK)):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def ts(v: float) -> str:
    return f"{int(v // 3600)}:{int(v % 3600 // 60):02d}:{v % 60:05.2f}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("ep")
    ap.add_argument("--fix", action="append", default=[], help="whisper spelling fix, e.g. Doucette=Doucet")
    ap.add_argument("--out", default="out.mp4")
    a = ap.parse_args()
    os.chdir(a.ep)
    durs = json.load(open("timing.json"))["durs"]
    ws = words("v.wav")
    for f in a.fix:
        bad, good = f.split("=", 1)
        for x in ws:
            x["w"] = x["w"].replace(bad, good)
    caps = chunks(ws)
    ev = []
    for i, c in enumerate(caps):
        s = c[0]["s"]
        e = min(caps[i + 1][0]["s"] if i + 1 < len(caps) else c[-1]["e"] + 0.4, c[-1]["e"] + 0.6)
        ev.append(f"Dialogue: 0,{ts(s)},{ts(e)},C,,0,0,0,,{{\\pos(540,1517)}}" + " ".join(x["w"] for x in c))
    open("caps.ass", "w").write(HDR + "\n".join(ev) + "\n")

    os.makedirs("cut", exist_ok=True)
    lst = []
    for i, d in enumerate(durs):
        o = f"cut/{i:02d}.mp4"
        if i == len(durs) - 1:
            d += 0.8  # let the last shot breathe past the final word
        if not os.path.exists(o):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"media/s{i:02d}x.mp4", "-t", f"{d:.3f}", "-an",
                            "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=24,setsar=1",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", o], check=True)
        lst.append(f"file '{o}'")
    open("list.txt", "w").write("\n".join(lst) + "\n")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "list.txt", "-i", "voice.mp3",
                    "-filter_complex",
                    f"[0:v]noise=alls=3:allf=t,ass=caps.ass:fontsdir={FONT_DIR}[v];"
                    "[1:a]apad=pad_dur=0.8,loudnorm=I=-14:TP=-1.5[a]",
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium",
                    "-b:v", "5M", "-maxrate", "7M", "-bufsize", "10M", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", a.out], check=True)


if __name__ == "__main__":
    main()
