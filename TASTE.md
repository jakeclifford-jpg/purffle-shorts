# TASTE.md: visual rules for every Short

> **For Claude Code:** these rules are the standard for this repo. Apply them by updating the image prompt
> builder, the negative prompt, the image-to-video motion prompts, the caption renderer and the edit timing.
> When a rule conflicts with existing code, the rule wins. After changing anything, render one test Short and
> check it against the QA checklist at the bottom before calling the job done.

## 1. The look in one line
Flat, hand-drawn editorial cartoon. Simple shapes, flat colour, black ink lines, a little print grain.
It should look like one illustrator drew it by hand, never like polished AI art.

## 2. Image prompt

### Fixed style block (paste at the start of EVERY image prompt, word for word)
```
flat 2D hand-drawn editorial illustration, flat colour fills, bold black ink outlines,
simple fine-line hatching for shadows only, coral-pink skin, limited muted palette of 4-6 colours,
simple shapes, minimal detail, plain or softly blurred background, subtle risograph paper grain,
vertical 9:16 composition
```

### Scene block (the only part that changes per shot)
One subject, one action, one simple setting. Max 12–20 words.
Good: `a 1930s Australian army major with a thick moustache, glaring, arms crossed, plain wheat field behind him`
Bad: `a group of soldiers with machine guns in a dramatic sunset with hundreds of emus, tents and a windmill`

### Negative prompt / "avoid" (always on)
```
3D, render, glossy, shiny, specular highlights, rim light, dramatic lighting, golden hour glow, lens flare,
soft gradients, airbrushed, smooth shading, painterly, digital painting, anime, manga, comic book cover,
hyperdetailed, highly detailed, intricate, realistic textures, photorealistic, depth of field bokeh,
cinematic, epic, busy background, crowd, text, watermark
```

### Banned words, never put these in a prompt
`masterpiece`, `detailed`, `ultra`, `4K`, `8K`, `cinematic`, `epic`, `dramatic lighting`, `sunset`, `golden hour`,
`vibrant`, `stunning`, `trending`, `comic book style`, `anime style`.

### Model settings
- Always pass the style reference images (`/style-refs/`) at high strength. The reference does the styling, not the prompt.
- Use the lowest "stylize/aesthetic/quality boost" setting the model allows. Turn off any "enhance prompt" or "magic prompt" option.
- Use the saved character reference for any recurring character so the face stays the same.

## 3. Colour
- Each Short picks ONE palette at the start and every shot uses it. 4–6 colours max.
- Skin is always coral/salmon pink (#F08A7A to #F4A08F range), never realistic or orange-tan.
- Backgrounds are cool or muted (dusty navy, slate blue, sage, off-white, pale ochre) so the coral skin pops.
- **No sunsets, no orange-red skies, no glowing suns** unless the script literally needs one, and then once at most.
- Starter palettes (pick one per Short):
  - **Sea:** navy #22305A, cream #EDE4D3, black #151515, coral #F08A7A, muted teal #4E7C7A
  - **Court:** dusty blue #8FA6C8, butter yellow #F2D04B, white #F4F1EA, coral #F4A08F, black #151515
  - **Field:** pale ochre #D9C08A, sage #8FA58A, off-white #EFE9DC, coral #F08A7A, black #151515

## 4. Composition
- One clear subject per shot, framed mid-shot or close-up. Faces big and readable on a phone.
- Max 2 characters in frame. Crowds are suggested with simple shapes or silhouettes, never drawn in detail.
- Leave empty space in the lower-middle third for captions; no faces or key action there.
- Vary framing every shot: close-up → mid → wide → close-up. Never two identical framings in a row.
- Never reuse the same image twice in one Short.

## 5. Motion (image-to-video)
### Motion prompt template
```
subtle movement only: [ONE small action, e.g. "slowly raises fist" / "eyes glance left" / "blinks"],
static camera or very slow push-in, keep the flat 2D style, no morphing, no new objects, no camera shake
```
- One small action per clip. No running, no fighting, no big camera moves; that's where the style breaks.
- **Drop the final edit to 12fps (animating on twos)** so it feels hand-drawn, not AI-smooth. Captions stay at 30fps.
- If a clip warps faces or adds detail/shading, regenerate it or fall back to a slow push-in on the still.

## 6. Pacing
- New shot every **2.5–4 seconds**. Never hold one image longer than 4.5 seconds.
- A 50-second Short needs about **14–18 different shots**.
- First shot must be on screen within 0.3s and be the strongest image in the video.
- Hard cuts by default. At most one simple transition (quick fade or paper-texture wipe) per Short.

## 7. Captions
- 1–3 words at a time, synced to the voice using word timestamps.
- Font: a heavy rounded sans (Montserrat ExtraBold / Black or similar). Sentence case, not all caps.
- Fill: warm yellow #F5C518. Outline: black, about 8–10% of font height. Soft drop shadow, no glow.
- Size: about **6–7% of video height** (smaller than now). Keep it to one line where possible, two lines max.
- Position: centre, **around 62–68% down the frame**, below faces.
- Optional emphasis: one key word per sentence can pop with a quick scale of 100→110→100% over 0.15s. Nothing else animates.
- Title card (if used): small, top-left, same font, white with black outline, on screen for 2 seconds max.

## 8. Finishing pass (apply to every frame of the final edit)
- Light paper/risograph grain overlay, about 6–10% opacity.
- Slight colour reduction (posterize to around 12–16 levels per channel) to kill any smooth AI gradients.
- Very slight softening (no sharpening). Never boost saturation or contrast.

## 9. Story & script
- Hook in the first line (under 2 seconds), stated as a surprising fact or question. No "Did you know".
- 110–140 words for a ~50s Short. Short sentences. One idea per sentence.
- End on a punchline or twist, not a summary. No "like and subscribe" in the script.
- Every story must pass the story gate first (`purffle-shorts stories`, rules in `purffle_shorts/storygate.py`):
  sourced and fact-checked, a cold open on the most dramatic moment, someone to root for, a reveal and a
  punch of an ending line, and 75/100 or more from the critic.

## 10. QA checklist: reject and regenerate if ANY is true
- [ ] Any shot looks glossy, 3D, painterly, anime or "AI-polished"
- [ ] Visible soft gradients, rim light, lens flare or glowing sun
- [ ] Skin isn't coral pink, or palette changes between shots
- [ ] More than 2 detailed characters in a shot, or a busy background
- [ ] Any shot held longer than 4.5s, or fewer than 12 shots in a 50s Short
- [ ] Captions cover a face, sit above the middle, or run to 3 lines
- [ ] Faces change between shots for the same character
- [ ] Motion warps faces, adds detail, or looks smooth/floaty instead of 12fps

Only post a Short that passes every line.
