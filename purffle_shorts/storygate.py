"""Story gate: find, fact-check and score true-story pitches before any credits are spent on them.

Four passes, each with its own job, so one optimistic model can't wave its own idea through:

  1. Scout        (LLM)  pitches dramatic true stories, each with a cold-open hook, a mid-story reveal, an
                         ending line, key claims and a list of drawable story beats.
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

from .taste import unsafe_hits
from .utils import http

log = logging.getLogger("purffle")

NICHE = "dramatic, very human, family-friendly true stories from history and real life"

FAMILY_RULE = ("Family-friendly only, so every video can be monetised: no sexual abuse, no murder or killing as "
               "the core event, no suicide, torture, gore, genocide, drugs, or weapons aimed at people. Danger, "
               "rescues, survival, cons, heists, hoaxes, rivalries, feuds, animals, inventions and absurd true "
               "events are all fine. If the story only works because of a death or a crime against a child, "
               "it is out.")
PASS_MARK = 75          # weighted critic score out of 100
BEATS_MIN, BEATS_MAX = 14, 30
SOURCE_CHARS = 12000    # how much source text the fact-checker sees per pitch
CHECK_TEMPERATURE = 0.2

# name: (weight, what the critic is told). Weights add up to 1.
STORY_RUBRIC = {
    "hook": (0.25, "Do the first 3 seconds drop us into the most dramatic physical moment of the story, in present "
                   "tense, mid-action ('He jumps onto a stranger's yacht and smashes his shoulder into the door.'), "
                   "or state a jaw-dropping contradiction ('She turned down princes and kings, then proposed to a "
                   "penniless manipulator.')? Context first, dates first, questions or 'Did you know' score 0-3."),
    "stakes": (0.20, "Is there a person we feel for, with something huge to win or lose (a daughter, a life, a "
                     "fortune, revenge), pitted against OTHER PEOPLE: a villain, a betrayer, a mark, a rival? "
                     "Emotion beats trivia: fear, fury, love, betrayal, mercy. Person-vs-nature survival with no "
                     "human conflict scores 6 at most."),
    "ending": (0.20, "Does the last line land like a punch: a callback that reframes the hook or the title ('The "
                     "most dangerous man on that dock was a dad.'), a payoff that reaches into today ('...won "
                     "Leonardo DiCaprio his first Oscar.'), or a mirrored line ('He walked away with a castle. She "
                     "walked away from him.')? A summary or a moral scores 0-3."),
    "arc": (0.15, "Does it escalate, and is there at least one mid-story reveal that flips what we thought ('But how "
                  "did the woman on the phone know? She was one of them.')? One event that just happens scores 0-3."),
    "visuals": (0.15, "Is it full of dramatic, drawable moments (a leap, a chase, a door kicked open, a door "
                      "that never opens) with a small recurring cast who each have a distinct look? Abstract "
                      "ideas, maps, documents and crowds with no faces score low."),
    "surprise": (0.05, "Would a normal viewer say 'that really happened?'"),
}

GATE_RULES = [
    "Family-friendly: rejected if the keyword filter (taste.unsafe_hits) flags the pitch, or the critic judges it "
    "unsafe for monetisation.",
    "Fact-check: no claim may be contradicted by the sources; the hook and ending claims must be supported.",
    "Fact-check: sourcing score at least 6/10, and at least one source page must be found and read.",
    f"Visuals: at least {BEATS_MIN} beats and a visuals score of at least 6/10.",
    "Agency: rejected if nobody in the story acts (a disaster that just happens to people, with no one to root for).",
    "Floor: rejected if any rubric score is 3 or below.",
    f"Pass mark: weighted score of at least {PASS_MARK}/100.",
]

# Calibration anchors: the owner's blueprint Shorts (studied from their stills and captions) and his verdicts.
ANCHORS = """Calibration from the channel owner (his blueprint Shorts; aim for 80-90% as good as these).
The first two are anchors for STRUCTURE only: their topics (a kidnapping, a mauling) would now fail the
family-friendly rule, and so did the owner's approved ep03 (a father shooting his son's abuser) and ep04 (Auschwitz).
- GOOD (hook 10, stakes 10, ending 10, arc 9): "The most dangerous man is a dad". Opens mid-action: "He jumps
  onto a stranger's yacht and smashes his shoulder into the door. Over and over." Then the stakes ("...he's not
  walking off this boat alive"), then "26 days earlier," a 14-year-old girl gets into a stranger's car. Her dad
  hunts for her, a mid-story reveal (the woman claiming the reward was one of the kidnappers), arrests, and a
  callback ending: "The most dangerous man on that dock was a dad."
- GOOD (hook 10, stakes 10, ending 9, arc 10): Hugh Glass. Opens on the attack: "A mother grizzly tore him
  apart." Left for dead by men paid to stay with him, he crawls back for revenge, finds the boy, points the rifle
  at his face, hears "I needed the money for my little sister" and lets him go. Ends: the story became the film
  that won Leonardo DiCaprio his first Oscar.
- GOOD (hook 9, stakes 8, ending 10, arc 9): La Grande Mademoiselle. "She turned down princes and kings, then
  handed a scrap of paper to a penniless manipulator, asking him to marry her." Love, prison, betrayal; ends on a
  mirrored line: "He walked away with a castle. She walked away from him."
- GOOD (hook 9, stakes 5, ending 8, arc 8): The Great Emu War. "Australia declared war on a bird. And lost."
  A lighter story can pass, but low stakes cost points.
- MEH (owner called it "a bad story"; hook 9, stakes 6, ending 6, arc 5): Juliane Koepcke, sole survivor of a 1971
  plane break-up, walks out of the jungle. Great opening image, but it is one girl against nature: no villain, no
  betrayal, no choice between people, no dialogue, and the ending is a fact, not a punch.
- DULL (hook 4, stakes 3, ending 2, arc 3): The Boston Molasses Flood, 1919. A strange disaster that just
  happens to people: nobody to root for, nobody acts, no reveal, no ending line.
How these Shorts tell it: present tense; short, hard sentences; the protagonist is "he" or "she" until a late
name reveal; 1-2 lines of real dialogue; a time jump back ("26 days earlier,") after the cold open; 80-120
seconds."""

PITCH_SCHEMA = {
    "type": "object",
    "properties": {"pitches": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "hook": {"type": "string"},
            "summary": {"type": "string"},
            "reveal": {"type": "string"},
            "twist": {"type": "string"},
            "wikipedia_title": {"type": "string"},
            "extra_sources": {"type": "array", "items": {"type": "string"}},
            "claims": {"type": "array", "items": {"type": "string"}},
            "beats": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["title", "hook", "summary", "reveal", "twist", "wikipedia_title", "extra_sources", "claims",
                     "beats"],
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
        "no_agency": {"type": "boolean"},
        "family_friendly": {"type": "boolean"},
        "family_note": {"type": "string"},
        "weak_beats": {"type": "array", "items": {"type": "integer"}},
        "better_hook": {"type": "string"},
        "verdict": {"type": "string"},
    },
    "required": ["rubric", "no_agency", "family_friendly", "family_note", "weak_beats", "better_hook", "verdict"],
    "additionalProperties": False,
}


@dataclass
class Candidate:
    title: str
    hook: str
    summary: str
    twist: str                                             # the ending line
    reveal: str = ""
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
    system = ("You are a story scout for a YouTube Shorts channel of true stories told as 80-120 second cartoons. "
              "You only pitch stories that really happened and are documented by sources you could name. You "
              "reply with a single JSON object and nothing else.")
    avoid_txt = "\n".join(f"- {a}" for a in avoid[:80]) or "- (nothing yet)"
    user = f"""Pitch {count} different stories for the niche: {niche}.

What wins on this channel: a story about a person we feel for, with life-or-death, love or money stakes; a
cold open on its most dramatic physical moment; escalation with at least one reveal that flips the story; and
an ending line that hits like a punch. Any era is fine, including recent news stories, as long as it is
documented. A disaster with nobody acting is not a story.
{FAMILY_RULE}
Great family-friendly shapes: a con artist and his mark, an impossible escape or rescue, a feud between rivals,
a hoax that fooled a nation, an underdog who beats the experts, a heist with no one hurt.
{ANCHORS}

For each pitch give:
- title: the YouTube title, max 60 characters, built like "The most dangerous man is a dad"
- hook: the first spoken line(s), max 20 words, present tense, mid-action at the story's most dramatic moment
  (or a jaw-dropping contradiction). Never a question, a date or "Did you know"
- summary: the story in 8-14 short sentences (the finished script runs 200-280 words), with real names, places, years and numbers
- reveal: the mid-story turn that flips what we thought
- twist: the final spoken line: a callback to the hook or title, a payoff reaching into today, or a mirrored line
- wikipedia_title: the exact English Wikipedia article title, or "" if there is none
- extra_sources: other URLs you are confident exist (news reports, museum or government pages)
- claims: the 3-6 factual claims the video depends on, hook and ending first, each checkable
- beats: {BEATS_MIN}-{BEATS_MAX} drawable story moments in order, starting with the cold-open action shot. Each
  is one clear moment with at most 2 characters in focus (e.g. "the bearded dad slams his shoulder into a
  yacht's cabin door"). No maps, documents, charts or faceless crowds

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
            reveal=str(p.get("reveal") or "").strip(),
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
    claims = "\n".join(f"- {c}" for c in [f"HOOK: {cand.hook}", f"ENDING: {cand.twist}", *cand.claims])
    user = f"""Check every claim this Short makes against the sources.

Claims:
{claims}

For each claim: status supported / unsupported / contradicted, and a short note quoting or pointing to the
source. Dramatic wording is fine only if the underlying fact is supported (e.g. "tore him apart" is fine when
the source describes a severe mauling). Invented dialogue is fine only if it is marked as a paraphrase and the
source supports its meaning. Popular versions of famous stories are often wrong: check numbers especially.
Set hook_supported and twist_supported (twist = the ending line).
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
    system = ("You are a ruthless YouTube Shorts editor for a cartoon true-story channel. Most pitches are dull "
              "and you say so. You reply with one JSON object only.")
    rubric = "\n".join(f"- {k}: {why}" for k, (_, why) in STORY_RUBRIC.items())
    beats = "\n".join(f"{i}. {b}" for i, b in enumerate(cand.beats, 1))
    user = f"""Score this pitch. Each rubric item is a whole number 0-10. 5 is an average Short, 8 beats most
viral Shorts, 10 is nearly impossible.
{rubric}

{ANCHORS}

Also give: family_friendly (false if it breaks this rule: {FAMILY_RULE}) and family_note (one short reason, or
""), no_agency (true if nobody in the story acts or chooses; things just happen to people), weak_beats (numbers of beats that
can't be drawn as one simple subject, or are padding), better_hook (a stronger cold open, max 20 words, present tense,
mid-action, or "" if the hook is already great), verdict (one plain sentence a busy channel owner can read).

Title: {cand.title}
Hook: {cand.hook}
Story: {cand.summary}
Reveal: {cand.reveal}
Ending: {cand.twist}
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
    hits = family_hits(cand)
    if hits:
        cand.passed, cand.reasons = False, ["Not family-friendly (flagged words: " + ", ".join(hits) + ")."]
        return cand
    if cr.get("family_friendly") is False:
        why.append("Not family-friendly: " + (cr.get("family_note") or "the critic judged it unsafe for monetisation."))
    if fc.get("error") or not cand.sources:
        why.append("No source page found, so nothing could be checked.")
    bad = [c for c in fc.get("claims") or [] if c.get("status") == "contradicted"]
    for c in bad:
        why.append(f"Contradicted by sources: {c.get('claim')} ({c.get('note')})")
    if not fc.get("hook_supported", False) and not fc.get("error"):
        why.append("The hook isn't backed by the sources.")
    if not fc.get("twist_supported", False) and not fc.get("error"):
        why.append("The ending isn't backed by the sources.")
    if int(fc.get("sourcing") or 0) < 6 and not fc.get("error"):
        why.append(f"Thin sourcing ({fc.get('sourcing', 0)}/10).")
    if len(cand.beats) < BEATS_MIN:
        why.append(f"Only {len(cand.beats)} drawable beats (need {BEATS_MIN}).")
    if int(rubric.get("visuals", 0)) < 6:
        why.append(f"Won't translate to simple drawings (visuals {rubric.get('visuals', 0)}/10).")
    if cr.get("no_agency"):
        why.append("Nobody acts: it's something that happens to people, with no one to root for.")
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


def family_hits(cand: Candidate) -> list[str]:
    """Keyword pre-filter on what the video would say (title, hook, story, reveal, ending)."""
    return unsafe_hits(" ".join([cand.title, cand.hook, cand.summary, cand.reveal, cand.twist]))


def run_gate(llm, count: int, avoid: list[str], lang: str = "en", niche: str = NICHE,
             fetch_wiki=wikipedia_text, fetch_url=None, pitches: list[Candidate] | None = None) -> list[Candidate]:
    """Scout (unless pitches are given), research, fact-check, critique and judge. Best first."""
    cands = pitches if pitches is not None else scout(llm, count, avoid, niche)
    for c in cands:
        if family_hits(c):  # don't spend research or LLM calls on a pitch that can't be posted
            c.critic = {"verdict": "Skipped: fails the family-friendly rule."}
            judge(c)
            log.info("Story gate: FAIL (not family-friendly) %s", c.title)
            continue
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
    parts = [f"hook: {hook}", f"reveal: {c.reveal}", f"ending: {c.twist}", "checked facts: " + "; ".join(facts)]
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
                  f"Hook: \"{c.hook}\"  ", f"Reveal: {c.reveal or '-'}  ", f"Ending: \"{c.twist}\"  ", f"Scores: {subs}  "]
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
    keys = {"title", "hook", "summary", "reveal", "twist", "wikipedia_title", "extra_sources", "claims", "beats"}
    return [Candidate(**{k: v for k, v in p.items() if k in keys}) for p in items]
