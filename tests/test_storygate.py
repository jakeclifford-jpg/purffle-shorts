import json

from purffle_shorts import storygate as sg


def _pitch(title="The Great Emu War", beats=16):
    return {"title": title, "hook": "Australia declared war on a bird. And lost.",
            "summary": "In 1932 soldiers fought emus.", "twist": "The army went home. The emus kept the wheat.",
            "wikipedia_title": "Emu War", "extra_sources": [], "claims": ["Two Lewis guns were used."],
            "beats": [f"beat {i}" for i in range(beats)]}


GOOD_FACTS = {"claims": [{"claim": "Two Lewis guns were used.", "status": "supported", "note": "ok"}],
              "hook_supported": True, "twist_supported": True, "sourcing": 9, "corrections": []}
GOOD_CRITIC = {"rubric": {"hook": 9, "stakes": 8, "ending": 8, "arc": 9, "visuals": 9, "surprise": 8},
               "no_agency": False, "family_friendly": True, "family_note": "", "weak_beats": [], "better_hook": "", "verdict": "Great."}


class FakeLLM:
    def __init__(self, pitches, facts=GOOD_FACTS, critic=GOOD_CRITIC):
        self.pitches, self.facts, self.critic, self.calls = pitches, facts, critic, []

    def complete_json(self, system, user, schema=None, max_tokens=0, temperature=None):
        self.calls.append(schema)
        if schema is sg.PITCH_SCHEMA:
            return {"pitches": self.pitches}
        return self.facts if schema is sg.FACT_SCHEMA else self.critic


def wiki(title, lang):
    return ("The Emu War was a wildlife management operation in 1932...", "https://en.wikipedia.org/wiki/Emu_War")


def test_good_story_passes_and_scores():
    out = sg.run_gate(FakeLLM([_pitch()]), 1, [], fetch_wiki=wiki)
    assert out[0].passed and out[0].score == 86
    assert out[0].sources == ["https://en.wikipedia.org/wiki/Emu_War"]


def test_contradicted_claim_rejects():
    facts = dict(GOOD_FACTS, claims=[{"claim": "Two Lewis guns were used.", "status": "contradicted",
                                      "note": "source says three"}])
    c = sg.run_gate(FakeLLM([_pitch()], facts=facts), 1, [], fetch_wiki=wiki)[0]
    assert not c.passed and any("Contradicted" in r for r in c.reasons)


def test_no_agency_and_dull_rejected():
    critic = {"rubric": {"hook": 4, "stakes": 3, "ending": 2, "arc": 3, "visuals": 7, "surprise": 6},
              "no_agency": True, "weak_beats": [], "better_hook": "", "verdict": "Dull."}
    c = sg.run_gate(FakeLLM([_pitch("Molasses")], critic=critic), 1, [], fetch_wiki=wiki)[0]
    assert not c.passed
    text = " ".join(c.reasons)
    assert "Nobody acts" in text and "ending 2/10" in text and "pass mark" in text


def test_missing_source_and_few_beats_rejected():
    llm = FakeLLM([_pitch(beats=9)])
    c = sg.run_gate(llm, 1, [], fetch_wiki=lambda title, lang: ("", ""))[0]
    assert not c.passed
    assert any("No source" in r for r in c.reasons) and any("9 drawable beats" in r for r in c.reasons)
    assert sg.FACT_SCHEMA not in llm.calls   # never asks the model to check facts with no source


def test_scout_skips_already_made():
    llm = FakeLLM([_pitch(), _pitch("Cat Bell")])
    llm.pitches[1]["wikipedia_title"] = "Cat bell"
    cands = sg.scout(llm, 5, ["emu war"])
    assert [c.title for c in cands] == ["Cat Bell"]


def test_report_and_notes_and_load(tmp_path):
    c = sg.run_gate(FakeLLM([_pitch()]), 1, [], fetch_wiki=wiki)[0]
    assert "PASS 86/100" in sg.report([c])
    assert "checked facts: Two Lewis guns were used." in sg.idea_notes(c)
    p = tmp_path / "p.json"
    p.write_text(json.dumps({"pitches": [_pitch()]}))
    assert sg.load_pitches(str(p))[0].wikipedia_title == "Emu War"


def test_family_keyword_filter_skips_llm():
    p = _pitch("The Dad at the Payphone")
    p["summary"] = "His karate teacher had been abusing him; the dad shot him at the airport."
    llm = FakeLLM([p])
    c = sg.run_gate(llm, 1, [], fetch_wiki=wiki)[0]
    assert not c.passed and "family-friendly" in c.reasons[0] and "abusing" in c.reasons[0]
    assert sg.FACT_SCHEMA not in llm.calls and sg.CRITIC_SCHEMA not in llm.calls


def test_critic_can_reject_as_not_family_friendly():
    critic = dict(GOOD_CRITIC, family_friendly=False, family_note="The story turns on an execution.")
    c = sg.run_gate(FakeLLM([_pitch()], critic=critic), 1, [], fetch_wiki=wiki)[0]
    assert not c.passed and any("execution" in r for r in c.reasons)
