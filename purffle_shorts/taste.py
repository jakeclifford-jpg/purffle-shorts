"""House style from TASTE.md: one place for the prompt blocks, palettes, motion template and pacing limits.

Everything visual reads from here when ``TASTE=true`` (the default): the AI image prompt builder, the
image-to-video motion prompts, the caption look, shot timing and the finishing pass. TASTE.md is the source of
truth; when it changes, change the constants below to match.
"""
from __future__ import annotations

import re
import zlib
from dataclasses import dataclass

# §2 Fixed style block: the start of EVERY image prompt, word for word.
STYLE_BLOCK = ("flat 2D hand-drawn editorial illustration, flat colour fills, bold black ink outlines, "
               "simple fine-line hatching for shadows only, coral-pink skin, limited muted palette of 4-6 colours, "
               "simple shapes, minimal detail, plain or softly blurred background, subtle risograph paper grain, "
               "vertical 9:16 composition")

# §2 Negative prompt, always on.
NEGATIVE = ("3D, render, glossy, shiny, specular highlights, rim light, dramatic lighting, golden hour glow, "
            "lens flare, soft gradients, airbrushed, smooth shading, painterly, digital painting, anime, manga, "
            "comic book cover, hyperdetailed, highly detailed, intricate, realistic textures, photorealistic, "
            "depth of field bokeh, cinematic, epic, busy background, crowd, text, watermark")

# §2 Banned words: stripped from every scene block. Longest first so phrases go before their parts.
BANNED = sorted(["masterpiece", "detailed", "ultra", "4K", "8K", "cinematic", "epic", "dramatic lighting",
                 "sunset", "golden hour", "vibrant", "stunning", "trending", "comic book style", "anime style"],
                key=len, reverse=True)
_BANNED_RE = re.compile(r"\b(?:" + "|".join(re.escape(w) for w in BANNED) + r")\b", re.IGNORECASE)

# §3 Starter palettes. Each Short picks ONE and every shot uses it.
PALETTES: dict[str, dict[str, str]] = {
    "sea": {"navy": "#22305A", "cream": "#EDE4D3", "black": "#151515", "coral": "#F08A7A", "muted teal": "#4E7C7A"},
    "court": {"dusty blue": "#8FA6C8", "butter yellow": "#F2D04B", "white": "#F4F1EA", "coral": "#F4A08F",
              "black": "#151515"},
    "field": {"pale ochre": "#D9C08A", "sage": "#8FA58A", "off-white": "#EFE9DC", "coral": "#F08A7A",
              "black": "#151515"},
}
SKIN = "coral/salmon pink skin (#F08A7A to #F4A08F)"

# §5 Motion template: one small action, static camera or a very slow push-in.
MOTION_TEMPLATE = ("subtle movement only: {action}, static camera or very slow push-in, keep the flat 2D style, "
                   "no morphing, no new objects, no camera shake")
DEFAULT_ACTION = "blinks slowly"
FOOTAGE_FPS = 12          # §5 animate on twos; captions stay at the output frame rate

# §6 Pacing
SHOT_MIN, SHOT_TARGET, SHOT_MAX = 2.5, 3.5, 4.0
SHOTS_MIN, SHOTS_MAX = 14, 18
HARD_LIMIT = 4.5          # never hold one image longer than this

# §7 Captions
CAPTION_FILL = "#F5C518"
CAPTION_STROKE = "#151515"
CAPTION_STROKE_RATIO = 0.09   # outline ≈ 8-10% of font height
CAPTION_SIZE = 0.064          # ≈ 6-7% of video height
CAPTION_Y = 0.65              # centre of the caption line, 62-68% down
EMPHASIS_POP = (1.05, 1.10, 1.05)   # 100 → 110 → 100% over ~0.15 s
TITLE_SECONDS = 2.0
TITLE_SIZE = 0.045            # of the short side: a small top-left title

# §8 Finishing pass
GRAIN = 7                 # ffmpeg noise strength ≈ 6-10% opacity grain
POSTERIZE_LEVELS = 14     # 12-16 levels per channel
SOFTEN_SIGMA = 0.6        # very slight softening, never sharpen

# §9 Script
WORDS_MIN, WORDS_MAX = 110, 140
SCENE_WORDS_MAX = 20


def clean_scene(text: str, max_words: int = SCENE_WORDS_MAX) -> str:
    """The per-shot scene block: banned words removed, one short clause, at most ``max_words`` words."""
    t = _BANNED_RE.sub("", text or "")
    t = re.sub(r"\s+([,.;:])", r"\1", re.sub(r"\s{2,}", " ", t)).strip(" ,.;:")
    words = t.split()
    return " ".join(words[:max_words]).rstrip(",;:")


def pick_palette(topic: str, choice: str = "auto") -> str:
    """The Short's one palette: an explicit name, or a stable pick from the topic (same topic, same palette)."""
    choice = (choice or "auto").strip().lower()
    if choice in PALETTES:
        return choice
    low = (topic or "").lower()
    if any(w in low for w in ("sea", "ocean", "ship", "boat", "harbour", "harbor", "island", "flood", "river")):
        return "sea"
    if any(w in low for w in ("court", "trial", "law", "judge", "king", "queen", "palace", "parliament")):
        return "court"
    if any(w in low for w in ("farm", "field", "war", "desert", "outback", "village", "wheat")):
        return "field"
    names = sorted(PALETTES)
    return names[zlib.crc32(low.encode()) % len(names)]


def palette_text(name: str) -> str:
    cols = PALETTES[name]
    return ("palette only: " + ", ".join(f"{k} {v}" for k, v in cols.items())
            + f", {SKIN}, cool muted background so the coral skin pops")


def image_prompt(scene: str, palette: str) -> str:
    """Full prompt for one shot: fixed style block, palette, scene block, then the always-on avoid list."""
    return f"{STYLE_BLOCK}. {palette_text(palette)}. Scene: {clean_scene(scene)}. Avoid: {NEGATIVE}."


def motion_prompt(action: str = "") -> str:
    act = clean_scene(action or DEFAULT_ACTION, 10) or DEFAULT_ACTION
    return MOTION_TEMPLATE.format(action=act)


@dataclass
class Check:
    ok: bool
    problems: list[str]


def check_script(narrations: list[str]) -> Check:
    """§9 rules the code can check: word count, hook length, banned openers, no call to subscribe."""
    probs = []
    words = sum(len(n.split()) for n in narrations)
    if not WORDS_MIN <= words <= WORDS_MAX:
        probs.append(f"{words} words (want {WORDS_MIN}-{WORDS_MAX})")
    first = narrations[0] if narrations else ""
    first_line = re.split(r"(?<=[.!?…])\s", first.strip())[0] if first else ""
    if len(first_line.split()) > 9:   # ≈ 2 s at narration pace
        probs.append("hook line is longer than about 2 seconds")
    if first.lower().startswith("did you know"):
        probs.append('hook starts with "Did you know"')
    if any(re.search(r"\b(like and subscribe|subscribe)\b", n, re.I) for n in narrations):
        probs.append("script asks viewers to subscribe")
    return Check(not probs, probs)


SCRIPT_RULES = f"""House style (TASTE.md):
- The first line is the hook: a surprising fact or question, under 2 seconds (at most 9 words). Never "Did you know".
- {WORDS_MIN}-{WORDS_MAX} words in total. Short sentences, one idea per sentence.
- End on a punchline or twist, not a summary. No "like and subscribe".
- image_prompt: ONE subject, ONE small action, ONE simple setting, 12-20 words, at most 2 characters, framed
  mid-shot or close-up with the face big. Vary framing scene to scene (close-up, mid, wide). No crowds, no
  lighting or quality words (never: {", ".join(BANNED)}).
- emphasis: exactly one key word from the scene's narration."""
