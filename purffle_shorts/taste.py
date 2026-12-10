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
STYLE_BLOCK = ("a frame from a modern hand-drawn 2D animated series: caricatured cel-shaded characters, confident "
               "black ink outlines, fine ink line texture in hair, beards, fur and fabric, flat colour with one hard "
               "shadow tone, coral-pink skin, set in a softly painted background with real lighting (light shafts, "
               "haze, rim light, gentle depth blur), vertical 9:16")

# §2 Avoid list, always on. Lighting, rim light and depth of field are allowed in v2.
NEGATIVE = ("3D, CGI, glossy plastic, photorealistic, realistic skin, anime, manga, chibi, smooth airbrushed "
            "gradients, text, watermark, extra fingers")

# §2 Banned words: stripped from every scene block. Longest first so phrases go before their parts.
BANNED = sorted(["masterpiece", "ultra", "4K", "8K", "trending", "stunning", "hyperdetailed",
                 "anime style"],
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
MOTION_TEMPLATE = ("2D hand-drawn animation, keep the exact art style and colours: {action}, the camera keeps "
                   "moving (push-in, crane or pan), dust, hair and cloth move naturally, no morphing, no new characters")
DEFAULT_ACTION = "the character reacts and looks around"
FOOTAGE_FPS = 24          # §5 every shot is a smooth video clip; no frame-rate drop

# §6 Pacing
SHOT_MIN, SHOT_TARGET, SHOT_MAX = 1.0, 3.0, 4.0
HOOK_SHOT_MAX = 2.0       # cut every 1-2 s in the first 5 s
SHOTS_MIN, SHOTS_MAX = 30, 40
HARD_LIMIT = 4.5          # never hold one image longer than this

# §7 Captions (measured from the blueprint Shorts)
CAPTION_FILL = "#F1B844"
CAPTION_STROKE = "#151515"
CAPTION_STROKE_RATIO = 0.07
CAPTION_SIZE = 0.04           # ≈ 4% of video height
CAPTION_Y = 0.79              # centre of the caption line, ~79% down
EMPHASIS_POP: tuple[float, ...] = ()   # v2: no word pop
TITLE_SECONDS = 0.0           # v2: no title card
TITLE_SIZE = 0.045

# §8 Finishing pass: light grain only
GRAIN = 3                 # v3: ep03 (approved) used noise=alls=3
POSTERIZE_LEVELS = 0      # 0 = off
SOFTEN_SIGMA = 0.0        # 0 = off

# §9 Script
WORDS_MIN, WORDS_MAX = 200, 280
SCENE_WORDS_MAX = 30

# §9 Family-friendly rule (monetisation). Words that flag a story or script for a human look.
UNSAFE_TOPICS = (
    "abuse", "abused", "abusing", "molest", "rape", "murder", "murdered", "killing", "killed",
    "execution", "executed", "suicide", "torture", "genocide", "massacre", "auschwitz", "gas chamber",
    "shot him", "shoots him", "gun to", "stabbed", "behead", "corpse", "gore", "overdose", "cocaine", "heroin",
)


def unsafe_hits(text: str) -> list[str]:
    """Return the family-friendly red flags found in text (story pitch or script)."""
    low = text.lower()
    return [w for w in UNSAFE_TOPICS if re.search(r"\b" + re.escape(w) + r"\b", low)]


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
    if choice in ("auto", "none", ""):
        return ""                # v2: each scene keeps its own light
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
    colours = f" {palette_text(palette)}." if palette in PALETTES else ""
    return f"{STYLE_BLOCK}.{colours} Scene: {clean_scene(scene)}. Avoid: {NEGATIVE}."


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
    if len(first_line.split()) > 16:  # the hook line must land in about 5 s
        probs.append("hook line is longer than about 5 seconds")
    if first.lower().startswith("did you know"):
        probs.append('hook starts with "Did you know"')
    if any(re.search(r"\b(like and subscribe|subscribe)\b", n, re.I) for n in narrations):
        probs.append("script asks viewers to subscribe")
    hits = unsafe_hits(" ".join(narrations))
    if hits:
        probs.append("not family-friendly: " + ", ".join(hits))
    return Check(not probs, probs)


SCRIPT_RULES = f"""House style (TASTE.md v3):
- Family-friendly only: no abuse, killing, suicide, torture, gore, genocide or drugs. Danger, rescues, survival,
  cons, rivalries, animals, inventions and absurd true events are fine.
- Open mid-action: the first line states the most exciting moment as it happens, in present tense
  (e.g. "He jumps onto a stranger's yacht and smashes his shoulder into the door."). Never "Did you know".
- {WORDS_MIN}-{WORDS_MAX} words in total. Short punchy sentences, one beat per sentence.
- End on a twist or payoff line, not a summary. No "like and subscribe".
- image_prompt: start with the shot type (extreme close-up, low angle, high overhead, over the shoulder, POV,
  wide establishing, framed through bars or a doorway), then one subject, one action and the light. 15-30 words,
  at most 3 characters. Never use the same shot type twice in a row. The first 3 scenes are 1-2 s action beats:
  split the opening line across 2-3 shots.
- motion: the character's action plus a camera move (push-in, pull-back, crane, pan, rush at the lens).
- emphasis: exactly one key word from the scene's narration."""
