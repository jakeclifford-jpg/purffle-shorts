# TASTE.md: visual rules for every Short (v3)

> **For Claude Code:** these rules are the standard for this repo. Apply them by updating the image prompt
> builder, the negative prompt, the image-to-video motion prompts, the caption renderer and the edit timing.
> When a rule conflicts with existing code, the rule wins. After changing anything, render one test Short and
> check it against the QA checklist at the bottom before calling the job done.
>
> **v2 (2026-12-10):** rebuilt from Jake's three blueprint Shorts (grizzly / maggots, yacht dad, gold digger).
> The target is 80–90% as good as those. v1 asked for flat, still, plain-background frames, and that came out flat.
> The blueprint is a fully animated, cinematic 2D series look, so where v1 and v2 disagree, v2 wins.
> Measured from the files: 80–119 s long, 24 fps, 95–100% of frames change (nothing is ever a still), and
> shots average about 3 s.
>
> **v3 (2026-12-10): APPROVED.** Jake signed off on ep03 "Dad at the payphone" as good enough to post: "AI without
> being too AI, soft without being too soft... almost tasteful, the level of cartoon. Even the hooks were better."
> Section 11 is the exact recipe that made it. Change it only on purpose, one variable at a time.

## 1. The look in one line
A modern hand-drawn 2D animated series: caricatured cel-shaded characters with confident ink lines,
set in painted, lit worlds (light shafts, haze, soft background blur), shot like a film.
It should feel like a studio animated it, never like a slideshow of AI pictures.

## 2. Image prompt (the first frame of every clip)

### Fixed style block (start of EVERY image prompt)
```
a frame from a modern hand-drawn 2D animated series: caricatured cel-shaded characters, confident black ink
outlines, fine ink line texture in hair, beards, fur and fabric, flat colour with one hard shadow tone,
coral-pink skin, set in a softly painted background with real lighting (light shafts, haze, rim light,
gentle depth blur), vertical 9:16
```

### Scene block (changes per shot)
Name the **shot type** first, then one subject, one action and the light. Use 15–30 words.
Good: `low angle, a furious emu charging straight at the camera through tall wheat, dust flying at the lens, dusk light shafts`
Bad: `an emu in a field`

### Avoid (always on)
```
3D, CGI, glossy plastic, photorealistic, realistic skin, anime, manga, chibi, smooth airbrushed gradients,
text, watermark, extra fingers
```
Lighting, rim light, depth of field and golden hour are **allowed**, because the blueprint uses all of them.

### Model settings
- Make a character sheet for every recurring character first, and pass it on every shot they appear in.
- **Style refs leak their content.** Jake's `/style-refs/` screenshots put their bear and bald biker into any shot
  without a named character. Use them only for the character sheets and the first batch. After that, use an
  **empty-scene frame from the same episode** (a room, a street, no people) as the style reference.
- Never use a character close-up as a style reference, because that face then appears in every shot.
- Name every person in the scene block. An empty scene says "nobody in the room, no people, no animals".
- Give flashback or later-life shots their own era ("present day, he is in his fifties, no cap") so the episode's
  setting line doesn't override them.

## 3. Colour and light
- Light each scene like a film: dusk pinks and oranges, night blues with warm practical lights, sunlit
  interiors with window shafts. Each scene keeps its own light, and the whole Short doesn't need one palette.
- Skin is always coral/salmon pink to sunburnt red. Dark clothing and hair make big black shapes for contrast.
- Saturated but not neon. Big value contrast (dark masses against lit backgrounds) is what reads as premium.

## 4. Shot design
- Use cinematic angles and vary them every shot: extreme close-up of eyes or mouth, high overhead,
  low hero angle, over the shoulder, POV (something pointed at the camera), wide establishing shot with a tiny
  figure, and foreground framing through bars, nets, door frames or wheat.
- One clear subject per shot, at most 3 characters. Faces are big and readable on a phone.
- Keep the bottom 25% fairly calm for captions.
- Never reuse a shot.

## 5. Motion (every shot is a video clip)
- **Every shot moves.** No stills, Ken Burns or slideshow. Image-to-video on every shot, kept at 24 fps.
- Every clip has character action **and** camera motion: a push-in, pull-out, crane up or down, pan, or
  something rushing at the lens.
- Motion prompt template:
```
2D hand-drawn animation, keep the exact art style and colours: [character action],
[camera move], [secondary motion: dust, hair, cloth, light flicker], no morphing, no new characters
```
- If a clip warps a face, changes the style or goes 3D, regenerate it.

## 6. Hook and pacing
- **Second 0 is mid-action.** The first shot is the most exciting moment of the story: action toward camera
  (a jump, a charge, a punch, an attack) or a big camera move (crane or pan) on a striking image. Never a
  calm establishing shot or a portrait standing still.
- The first line says the event as it happens, in present tense ("He jumps onto a stranger's yacht and smashes his
  shoulder into the door. Over and over."). Then reveal why.
- In the hook, cut every **1–2 s** (3–4 shots in the first 5 s). After that, shots run about **2.5–4 s**.
- Length is **80–120 s**, about 30–40 shots (Jake approved longer Shorts as long as quality holds).
- Hard cuts only.

## 7. Captions
- 1–3 words at a time, one line, synced to word timestamps.
- Font: heavy geometric sans (Poppins / Montserrat ExtraBold). **Sentence case, mostly lowercase.**
- Fill: warm golden yellow **#F1B844**. Thin dark outline plus a soft drop shadow, no glow, no box.
- Size: about **4% of video height** (x-height around 55 px at 1080×1920).
- Position: centred, **about 79% down the frame**.
- No title card and no word pop.

## 8. Finishing pass
- Light film grain only. No posterizing, no frame-rate drop, no softening.
- Never boost saturation. Keep the original 24 fps animation.

## 9. Story and script
- **Family-friendly only (monetisation rule, 2026-12-10).** No sexual abuse, murder or killing on screen, suicide,
  torture, gore, genocide, drugs, or weapons aimed at people. Danger, rescues, survival, cons, rivalries,
  animals, inventions and absurd true events are all fine. If the story only works because of a death or a crime
  against a child, reject it.
- True stories with a person in danger, a scandal or a reversal. Present tense, short punchy sentences.
- Hook in the first line, mid-action. No "Did you know".
- About **200–280 words** for an 80–120 s Short.
- End on a twist or a payoff line, not a summary. No "like and subscribe".
- Every story must pass the story gate first (`purffle-shorts stories`, rules in `purffle_shorts/storygate.py`):
  family-friendly, sourced and fact-checked, a cold open on the most dramatic moment, someone to root for, a
  reveal and a punch of an ending line, and 75/100 or more from the critic.

## 10. QA checklist: reject and regenerate if ANY is true
- [ ] Any shot is a still, or a clip barely moves
- [ ] The first 2 seconds aren't action or a big camera move
- [ ] Any shot looks 3D, glossy, photoreal or anime
- [ ] Skin isn't coral or sunburnt, or a character's face changes between shots
- [ ] Two shots in a row use the same angle
- [ ] Captions aren't yellow sentence case near 79% down, or run to 2 lines
- [ ] Clips warp faces or add new characters

- [ ] The story breaks the family-friendly rule in section 9

Only post a Short that passes every line.

## 11. The approved recipe (ep03, 2026-12-10)
Reproduce this exactly. Files: `episodes/ep03-dad-at-the-payphone*.json`, `scripts/higgsfield_assemble.py`.

| Step | Setting |
|---|---|
| Script | 252 words, 33 scenes, one sentence or less per scene. First line is the most loaded image, in present tense. |
| Voice | ElevenLabs v4 "Callum" (preset voice `858499d9-fef5-40e1-bc29-b4dc661dc283`), one take for the whole script. |
| Timing | faster-whisper word timestamps on the voice. Each scene lasts from its first word to the next scene's first word. |
| Character sheets | One per recurring character, gpt_image_2_6, with the style refs. |
| First frames | `gpt_image_2_6`, quality medium, 2k, 9:16. Prompt = style block + "Scene: [shot type], [subject + action], [light]" + era line + "Characters match the character sheets: ..." + avoid list. Refs: character sheets for who's in the shot, plus one empty-scene episode frame as the style ref. About 1.75 credits each. |
| Frame QA | Contact sheet of every frame. Redo any with leaked characters, the wrong face or the wrong era. Expect 10–15 redos the first time. |
| Clips | `grok_video_v15_lite`, 720p, 9:16, duration = ceil(scene length), start_image = the frame. Prompt = the section 5 template with one concrete action and one camera move. 1 credit per second. |
| Edit | Trim each clip to its scene length, scale and crop to 1080×1920, 24 fps, hard cuts, drop the clips' own audio. |
| Captions | ASS burn-in: Montserrat ExtraBold 78 px, #F1B844, 5 px black outline, 3 px shadow, centred at y = 1517 (79%). Up to 4 words, break at sentence ends and at commas after 2+ words. Spell names and numbers from the script ("Doucet", "eleven-year-old", "Nine thirty"). |
| Finish | Film grain `noise=alls=3:allf=t`, loudnorm −14 LUFS, H.264 5 Mb/s (max 7), AAC 192k. About 65 MB for 100 s. |
| Cost | About 205 credits for 100 s (33 frames + 13 redos, 116 s of clips, voice, 3 sheets). |
| Limits | 8 image jobs and 6 video jobs at once. |

What we know is weak and should improve next: the first shot held for 4.8 s, but the hook should cut every 1–2 s,
so split the opening line across 2–3 shots.
