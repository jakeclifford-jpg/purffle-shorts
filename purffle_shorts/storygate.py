"""Story gate: find, fact-check and score true-story pitches before any credits are spent on them.

Four passes, each with its own job, so one optimistic model can't wave its own idea through:

  1. Scout        (LLM)  pitches absurd true stories, each with a hook, an arc, a twist, key claims and a
                         14-18 shot beat list of simple single-subject drawings.
  2. Research     (code) pulls the source text for every pitch (Wikipedia, plus any extra URLs it gave).
  3. Fact-checker (LLM)  checks every claim against that text only: supported, unsupported or contradicted.
  4. Critic       (LLM)  a ruthless Shorts editor scores the pitch on a fixed rubric (STORY_RUBRIC).

Then plain code applies the hard rules (GATE_RULES) and the pass mark, so the verdict is repeatable:

    purffle-shorts stories --count 8 --report stories.md --queue

Passing stories go into the idea queue (with their checked facts) only when --queue is given.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass, field
from urllib.parse import quote

from .utils import http

log = logging.getLogger("purffle")

NICHE = "absurd, funny, true history stories"
PASS_MARK = 75          # weighted critic score out of 100
BEATS_MIN, BEATS_MAX = 14, 18
SOURCE_CHARS = 12000    # how much source text the fact-checker sees per pitch
CHECK_TEMPERATURE = 0.2

# name: (weight, what the critic is told). Weights add up to 1.
STORY_RUBRIC = {
    "hook": (0.25, "Would the first line (max 9 words, a flat contradiction like 'Australia declared war on a "
                   "bird. And lost.') stop a thumb mid-scroll? Questions and 'Did you know' score low."),
    "twist": (0.20, "Does it end on a real punchline or reversal that lands in one line, not a summary, a moral "
                    "or 'and that's why...'?"),
    "visuals": (0.20, "Can every beat be drawn as ONE simple subject doing ONE small thing (a face, an animal, an "
                      "object), max 2 characters, no crowds, maps, charts, text or abstract ideas? 14-18 distinct "
                      "shots with no padding."),
    "arc": (0.15, "Is there a clear someone vs something, with escalation (try, fail, try bigger, fail worse) "
                  "rather than one event that just happens?"),
    "absurdity": (0.15, "Does a normal viewer say 'wait, that really happened?' Funny-strange beats "
                        "merely unusual."),
    "tone": (0.05, "Is it comedic and light? Mass death, cruelty, or a tragedy as the main event scores 0-3."),
}

GATE_RULES = [
    "Fact-check: no claim may be contradicted by the sources; the hook and twist claims must be supported.",
    "Fact-check: sourcing score at least 6/10, and the main source page must exist.",
    f"Visuals: at least {BEATS_MIN} beats and a visuals score of at least 6/10.",
    "Tone: rejected if the critic marks the story as a tragedy at heart.",
    "Floor: rejected if any rubric score is 3 or below.",
    f"Pass mark: weighted score of at least {PASS_MARK}/100.",
]

# Calibration anchors Jake gave us: what "good" and "dull" mean on this channel.
ANCHORS = """Calibration from the channel owner:
- GOOD (hook 9, twist 8, arc 9, absurdity 9): The Great Emu War, 1932. "Australia declared war on a bird. And
  lost." Soldiers with machine guns vs emus, each attempt fails harder, ends with the army going home.
- DULL (hook 4, twist 2, arc 3, tone 2): The Boston Molasses Flood, 1919. Strange, but it is one event that just
  happens, 21 people died, there is no one trying and failing, and no punchline ending."""

PITCH_SCHEMA = {
    "type": "object",
    "properties": {"pitches": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "hook": {"type": "string"},
            "summary": {"type": "string"},
            "twist": {"type": "string"},
            "wikipedia_title": {"type": "string"},
            "extra_sources": {"type": "array", "items": {"type": "string"}},
            "claims": {"type": "array", "items": {"type": "string"}},
            "beats": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["title", "hook", "summary", "twist", "wikipedia_title", "extra_sources", "claims", "beats"],
        "additionalProperties": False,
    }}},
    "required": ["pitches"],
    "additionalProperties": False,
}

FACT_SCHEMA = {
    "type": "object",
    "properties": {
        "claims": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "claim": {"type": "string"},
                "status": {"type": "string", "enum": ["supported", "unsupported", "contradicted"]},
                "note": {"type": "string"},
            },
            "required": ["claim", "status", "note"],
            "additionalProperties": False,
        }},
        "hook_supported": {"type": "boolean"},
        "twist_supported": {"type": "boolean"},
        "sourcing": {"type": "integer"},
        "corrections": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["claims", "hook_supported", "twist_supported", "sourcing", "corrections"],
    "additionalProperties": False,
}

CRITIC_SCHEMA = {
    "type": "object",
    "properties": {
        "rubric": {"type": "object", "properties": {k: {"type": "integer"} for k in STORY_RUBRIC},
                   "required": list(STORY_RUBRIC), "additionalProperties": False},
        "tragic": {"type": "boolean"},
        "weak_beats": {"type": "array", "items": {"type": "integer"}},
        "better_hook": {"type": "string"},
        "verdict": {"type": "string"},
    },
    "required": ["rubric", "tragic", "weak_beats", "better_hook", "verdict"],
    "additionalProperties": False,
}


@dataclass
class Candidate:
    title: str
    hook: str
    summary: str
    twist: str
    wikipedia_title: str = ""
    extra_sources: list[str] = field(default_factory=list)
    claims: list[str] = field(default_factory=list)
    beats: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)       # URLs actually read
    fact_check: dict = field(default_factory=dict)
    critic: dict = field(default_factory=dict)
    score: int | None = None
    passed: bool = False
    reasons: list[str] = field(default_factory=list)       # why it failed, or what to watch if it passed

    def to_dict(self) -> dict:
        return asdict(self)


# --- 1. Scout -------------------------------------------------------------------------------------------

def scout_prompt(count: int, avoid: list[str], niche: str = NICHE) -> tuple[str, str]:
    system = ("You are a story scout for a YouTube Shorts channel of absurd true history told in 50 seconds. "
              "You only pitch stories that really happened and are documented on Wikipedia. You reply with a "
              "single JSON object and nothing else.")
    avoid_txt = "\n".join(f"- {a}" for a in avoid[:80]) or "- (nothing yet)"
    user = f"""Pitch {count} different stories for the niche: {niche}.

What wins on this channel: a flat, unbelievable first line; someone trying to solve a problem and failing in
escalating ways; a one-line punchline ending; and a story that can be told in simple cartoon drawings.
{ANCHORS}

For each pitch give:
- title: the YouTube title, max 60 characters
- hook: the first spoken line, max 9 words, a surprising statement (never a question, never "Did you know")
- summary: the story in 5-8 short sentences, with real names, places, years and numbers
- twist: the final spoken line, the punchline
- wikipedia_title: the exact English Wikipedia article title that documents it
- extra_sources: other URLs you are confident exist (may be empty)
- claims: the 3-6 factual claims the video depends on, hook and twist first, each checkable
- beats: {BEATS_MIN}-{BEATS_MAX} shot descriptions in story order, each ONE subject doing ONE small thing in a
  plain setting (e.g. "a moustached army major glaring at an emu"), max 2 characters, no crowds, maps or text

Do not pitch any of these (already made or already pitched):
{avoid_txt}"""
    return system, user


def scout(llm, count: int, avoid: list[str], niche: str = NICHE) -> list[Candidate]:
    system, user = scout_prompt(count, avoid, niche)
    data = llm.complete_json(system, user, PITCH_SCHEMA, max_tokens=12000)
    seen = {a.strip().lower() for a in avoid}
    out = []
    for p in data.get("pitches") or []:
        if not isinstance(p, dict) or not str(p.get("title") or "").strip():
            continue
        key = str(p.get("wikipedia_title") or p["title"]).strip().lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(Candidate(
            title=str(p["title"]).strip(), hook=str(p.get("hook") or "").strip(),
            summary=str(p.get("summary") or "").strip(), twist=str(p.get("twist") or "").strip(),
            wikipedia_title=str(p.get("wikipedia_title") or "").strip(),
            extra_sources=[str(u) for u in p.get("extra_sources") or [] if str(u).startswith("http")][:3],
            claims=[str(c).strip() for c in p.get("claims") or [] if str(c).strip()][:8],
            beats=[str(b).strip() for b in p.get("beats") or [] if str(b).strip()][:24]))
    return out[:count]


# --- 2. Research ----------------------------------------------------------------------------------------

def wikipedia_text(title: str, lang: str = "en") -> tuple[str, str]:
    """(plain text, canonical URL) of a Wikipedia article, following redirects; ("", "") if it doesn't exist."""
    if not title:
        return "", ""
    r = http().get(f"https://{lang}.wikipedia.org/w/api.php", timeout=20, params={
        "action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1, "titles": title,
        "format": "json", "formatversion": 2})
    if r.status_code != 200:
        return "", ""
    pages = (r.json().get("query") or {}).get("pages") or []
    page = pages[0] if pages else {}
    if page.get("missing") or not page.get("extract"):
        return "", ""
    name = page.get("title", title)
    return page["extract"], f"https://{lang}.wikipedia.org/wiki/{quote(name.replace(' ', '_'))}"


def research(cand: Candidate, lang: str = "en", fetch_wiki=wikipedia_text, fetch_url=None) -> str:
    """Collect the source text the fact-checker may use. Records which URLs were really read."""
    parts = []
    try:
        text, url = fetch_wiki(cand.wikipedia_title, lang)
    except Exception as e:
        log.warning("Wikipedia fetch failed for %s: %s", cand.wikipedia_title, e)
        text, url = "", ""
    if text:
        parts.append(f"[Wikipedia: {cand.wikipedia_title}]\n{text}")
        cand.sources.append(url)
    if fetch_url is None:
        from .topics import extract_article

        def fetch_url(u):
            r = http().get(u, timeout=20)
            return extract_article(r.text)[1] if r.status_code == 200 else ""
    for u in cand.extra_sources:
        try:
            body = fetch_url(u)
        except Exception:
            body = ""
        if body and len(body) > 300:
            parts.append(f"[{u}]\n{body}")
            cand.sources.append(u)
    return "\n\n".join(parts)[:SOURCE_CHARS]


# --- 3. Fact-checker ------------------------------------------------------------------------------------

def fact_prompt(cand: Candidate, source: str) -> tuple[str, str]:
    system = ("You are a strict fact-checker. You judge claims ONLY against the source text given, never from "
              "memory. If the source doesn't say it, it is unsupported. You reply with one JSON object only.")
    claims = "\n".join(f"- {c}" for c in [f"HOOK: {cand.hook}", f"TWIST: {cand.twist}", *cand.claims])
    user = f"""Check every claim this Short makes against the sources.

Claims:
{claims}

For each claim: status supported / unsupported / contradicted, and a short note quoting or pointing to the
source. A playful exaggeration is fine only if the underlying fact is supported (e.g. "lost a war" is fine
when the source says the cull failed and the army withdrew). Set hook_supported and twist_supported.
sourcing: 0-10 for how well the whole story is documented. corrections: exact fixes for any wrong number,
name or date.

Sources:
{source}"""
    return system, user


def fact_check(llm, cand: Candidate, source: str) -> dict:
    if not source.strip():
        return {"claims": [], "hook_supported": False, "twist_supported": False, "sourcing": 0,
                "corrections": [], "error": "no source text found"}
    system, user = fact_prompt(cand, source)
    return llm.complete_json(system, user, FACT_SCHEMA, max_tokens=4000, temperature=CHECK_TEMPERATURE)


# --- 4. Critic ------------------------------------------------------------------------------------------

def critic_prompt(cand: Candidate) -> tuple[str, str]:
    system = ("You are a ruthless YouTube Shorts editor for a cartoon history channel. Most pitches are dull and "
              "you say so. You reply with one JSON object only.")
    rubric = "\n".join(f"- {k}: {why}" for k, (_, why) in STORY_RUBRIC.items())
    beats = "\n".join(f"{i}. {b}" for i, b in enumerate(cand.beats, 1))
    user = f"""Score this pitch. Each rubric item is a whole number 0-10. 5 is an average Short, 8 beats most
viral Shorts, 10 is nearly impossible.
{rubric}

{ANCHORS}

Also give: tragic (true if death or cruelty is the heart of the story), weak_beats (numbers of beats that
can't be drawn as one simple subject, or are padding), better_hook (a stronger first line, max 9 words, or ""
if the hook is already great), verdict (one plain sentence a busy channel owner can read).

Title: {cand.title}
Hook: {cand.hook}
Story: {cand.summary}
Twist: {cand.twist}
Beats:
{beats}"""
    return system, user


def critique(llm, cand: Candidate) -> dict:
    system, user = critic_prompt(cand)
    return llm.complete_json(system, user, CRITIC_SCHEMA, max_tokens=3000, temperature=CHECK_TEMPERATURE)


# --- Gate -----------------------------------------------------------------------------------------------

def weighted_score(rubric: dict) -> int:
    total = 0.0
    for k, (w, _) in STORY_RUBRIC.items():
        try:
            v = max(0.0, min(10.0, float(rubric.get(k, 0))))
        except (TypeError, ValueError):
            v = 0.0
        total += w * v
    return round(total * 10)


def judge(cand: Candidate) -> Candidate:
    """Apply GATE_RULES to a candidate that has been fact-checked and critiqued."""
    fc, cr = cand.fact_check or {}, cand.critic or {}
    rubric = cr.get("rubric") or {}
    cand.score = weighted_score(rubric) if rubric else 0
    why = []
    if fc.get("error") or not cand.sources:
        why.append("No source page found, so nothing could be checked.")
    bad = [c for c in fc.get("claims") or [] if c.get("status") == "contradicted"]
    for c in bad:
        why.append(f"Contradicted by sources: {c.get('claim')} ({c.get('note')})")
    if not fc.get("hook_supported", False) and not fc.get("error"):
        why.append("The hook isn't backed by the sources.")
    if not fc.get("twist_supported", False) and not fc.get("error"):
        why.append("The twist isn't backed by the sources.")
    if int(fc.get("sourcing") or 0) < 6 and not fc.get("error"):
        why.append(f"Thin sourcing ({fc.get('sourcing', 0)}/10).")
    if len(cand.beats) < BEATS_MIN:
        why.append(f"Only {len(cand.beats)} drawable beats (need {BEATS_MIN}).")
    if int(rubric.get("visuals", 0)) < 6:
        why.append(f"Won't translate to simple drawings (visuals {rubric.get('visuals', 0)}/10).")
    if cr.get("tragic"):
        why.append("A tragedy at heart, which doesn't fit the comedic tone.")
    low = [k for k in STORY_RUBRIC if int(rubric.get(k, 0)) <= 3]
    if low:
        why.append("Too weak on: " + ", ".join(f"{k} {rubric.get(k, 0)}/10" for k in low) + ".")
    if cand.score < PASS_MARK:
        why.append(f"Score {cand.score}/100 is under the pass mark of {PASS_MARK}.")
    cand.passed = not why
    if cand.passed:
        notes = [f"Fix before scripting: {c}" for c in fc.get("corrections") or []]
        unsup = [c.get("claim") for c in fc.get("claims") or [] if c.get("status") == "unsupported"]
        notes += [f"Drop or soften (unsupported): {c}" for c in unsup]
        if cr.get("weak_beats"):
            notes.append("Redraw beats " + ", ".join(str(b) for b in cr["weak_beats"]) + ".")
        why = notes
    cand.reasons = why
    return cand


def run_gate(llm, count: int, avoid: list[str], lang: str = "en", niche: str = NICHE,
             fetch_wiki=wikipedia_text, fetch_url=None, pitches: list[Candidate] | None = None) -> list[Candidate]:
    """Scout (unless pitches are given), research, fact-check, critique and judge. Best first."""
    cands = pitches if pitches is not None else scout(llm, count, avoid, niche)
    for c in cands:
        source = research(c, lang, fetch_wiki, fetch_url)
        try:
            c.fact_check = fact_check(llm, c, source)
        except Exception as e:
            c.fact_check = {"error": f"fact-check failed: {e}"}
        try:
            c.critic = critique(llm, c)
        except Exception as e:
            c.critic = {"verdict": f"critic failed: {e}"}
        judge(c)
        log.info("Story gate: %s %s/100 %s", "PASS" if c.passed else "FAIL", c.score, c.title)
    return sorted(cands, key=lambda c: (c.passed, c.score or 0), reverse=True)


def idea_notes(c: Candidate) -> str:
    """Compact, checked brief stored with a queued idea so the script writer keeps to the facts."""
    facts = [x.get("claim") for x in c.fact_check.get("claims") or [] if x.get("status") == "supported"]
    hook = c.critic.get("better_hook") or c.hook
    parts = [f"hook: {hook}", f"twist: {c.twist}", "checked facts: " + "; ".join(facts)]
    parts += c.reasons
    if c.sources:
        parts.append("sources: " + " ".join(c.sources))
    return " | ".join(p for p in parts if p)


def report(cands: list[Candidate]) -> str:
    """Markdown summary a person can skim: verdict, score, sub-scores and reasons per story."""
    lines = [f"# Story gate: {sum(c.passed for c in cands)} of {len(cands)} passed", ""]
    for c in cands:
        r = c.critic.get("rubric") or {}
        subs = ", ".join(f"{k} {r.get(k, '?')}" for k in STORY_RUBRIC)
        lines += [f"## {'PASS' if c.passed else 'REJECT'} {c.score}/100: {c.title}",
                  f"Hook: \"{c.hook}\"  ", f"Twist: \"{c.twist}\"  ", f"Scores: {subs}  "]
        if c.critic.get("verdict"):
            lines.append(f"Critic: {c.critic['verdict']}  ")
        if c.critic.get("better_hook"):
            lines.append(f"Better hook: \"{c.critic['better_hook']}\"  ")
        lines.append(f"Sources: {' '.join(c.sources) or 'none found'}")
        lines += [f"- {w}" for w in c.reasons] + [""]
    return "\n".join(lines)


def strip_json_fence(text: str) -> str:
    return re.sub(r"^```(?:json)?|```$", "", text.strip()).strip()


def load_pitches(path: str) -> list[Candidate]:
    """Pitches written by hand (or by another tool), in the scout's JSON shape, to run through the gate."""
    with open(path, encoding="utf-8") as f:
        data = json.loads(strip_json_fence(f.read()))
    items = data.get("pitches", data) if isinstance(data, dict) else data
    keys = {"title", "hook", "summary", "twist", "wikipedia_title", "extra_sources", "claims", "beats"}
    return [Candidate(**{k: v for k, v in p.items() if k in keys}) for p in items]
