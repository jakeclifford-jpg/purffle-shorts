#!/usr/bin/env python3
"""Build the Higgsfield request files for one episode (TASTE.md section 11).

Input: a render manifest (episodes/epNN-*.render.json) with characters{}, short{}, scenes[] each holding
image_prompt, motion, chars[], era. Writes req.json (voice + character sheets) and, once sheets.json
({"name": job_id}) exists, img_req.json (first frames, batches of 8, plus "all").
Usage: python higgsfield_prep.py m.json [--sheets sheets.json]
"""
import argparse
import json

STYLE = ("a frame from a modern hand-drawn 2D animated series: caricatured cel-shaded characters, confident black "
         "ink outlines, fine ink line texture in hair, beards, fur and fabric, flat colour with one hard shadow tone, "
         "coral-pink skin, set in a softly painted background with real lighting (light shafts, haze, rim light, "
         "gentle depth blur), vertical 9:16")
AVOID = ("Avoid: 3D, CGI, glossy plastic, photorealistic, realistic skin, anime, manga, chibi, smooth airbrushed "
         "gradients, text, watermark, extra fingers.")
# Empty-scene frames from the approved ep03 render: the style reference without leaking any character.
STYLE_REFS = ["c2d69af4-3dfd-4486-8dc4-bae66818003b", "4e91e313-c083-4038-b38c-57122498c9c8"]
CALLUM = "858499d9-fef5-40e1-bc29-b4dc661dc283"
IMG = {"model": "gpt_image_2_6", "quality": "medium", "resolution": "2k", "aspect_ratio": "9:16"}


def refs(ids):
    return [{"role": "image_references", "value": v} for v in ids]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--sheets")
    a = ap.parse_args()
    d = json.load(open(a.manifest))
    if not a.sheets:
        text = " ".join(s["narration"] for s in d["scenes"])
        req = {"voice": [{"index": 0, "params": {
            "model": "elevenlabs_v4",
            "prompt": "Warm, gripping male storyteller narrating a true story, measured pace, dramatic pauses, "
                      "a hint of wry amusement",
            "dialogue": [{"voice_id": CALLUM, "voice_type": "preset", "text": text}]}}], "chars": []}
        for i, (k, desc) in enumerate(d["characters"].items()):
            req["chars"].append({"index": i, "params": {**IMG, "medias": refs(STYLE_REFS), "prompt": (
                f"{STYLE}. Character sheet of one person: {desc}. Full body front view and a large head-and-shoulders "
                "close-up side by side, neutral pose, plain warm grey background. Only this one person, no animals, "
                f"no other people. {AVOID}")}})
        req["names"] = list(d["characters"])
        json.dump(req, open("req.json", "w"))
        return
    sheets = json.load(open(a.sheets))
    reqs = []
    for i, s in enumerate(d["scenes"]):
        ch = s.get("chars", [])
        p = f"{STYLE}. Scene: {s['image_prompt']}."
        if ch:
            p += (" Characters match the character sheets: " + "; ".join(d["short"][c] for c in ch)
                  + ". Only these named characters plus anonymous extras the scene describes.")
        else:
            p += " No main characters; only what the scene describes."
        p += f" {s.get('era', '')} No animals. {AVOID}"
        reqs.append({"index": i, "params": {**IMG, "prompt": p,
                                            "medias": refs(STYLE_REFS + [sheets[c] for c in ch])}})
    out = {f"b{k}": reqs[k * 8:(k + 1) * 8] for k in range((len(reqs) + 7) // 8)}
    out["all"] = reqs
    json.dump(out, open("img_req.json", "w"))


if __name__ == "__main__":
    main()
