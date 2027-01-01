"""An opened recording leads with the review; how the draft was made follows, closed (Cycle 102)."""

from __future__ import annotations

import json
import re

from app.review_notes import to_act_on
from test_frontend_score import DETAIL, SUMMARY, _run_node

CHOICES = {
    "tempoChoice": {"tempo": None, "settingsUrl": "/api/jobs/s/score/tempo"},
    "meterChoice": {"meter": "auto", "settingsUrl": "/api/jobs/s/score/meter"},
    "barLineChoice": {"set": False, "moves": [1, 2, 3], "settingsUrl": "/api/jobs/s/score/bar-lines"},
}
DRAFT = {"startUrl": "/api/jobs/s/draft", "canStart": True, "running": False}


def render(score: dict, *, draft: dict | None = None, detail: dict | None = None) -> str:
    job = {"id": "s", "status": "completed", "analysis": {"status": "completed"}, "score": {**SUMMARY, **CHOICES, **score}, "draft": draft}
    return _run_node(
        f"""
t.setDetail("s",{json.dumps(detail or DETAIL)});
console.log(JSON.stringify({{html:t.renderJob({json.dumps(job)})}}));
"""
    )["html"]


def test_listening_and_the_roll_come_first_and_the_steps_last() -> None:
    html = render({}, draft=DRAFT, detail={**DETAIL, "warnings": ["Check the chords."]})
    places = [
        html.index(text)
        for text in ("Correct the score", "review-controls", "Bar by bar", "Check by ear", "How the song is counted", "tempo-choice",
                     "meter-choice", "bar-line-choice", "Recording and steps", "Audio analysis")
    ]
    assert places == sorted(places)
    assert not re.search(r'<details class="how-made"[^>]* open', html)


def test_an_out_of_date_score_can_be_drafted_again_beside_its_settings() -> None:
    group = lambda html: html[html.index('class="count-choices"') : html.index('class="draft-again"') if 'class="draft-again"' in html else html.index("Recording and steps")]  # noqa: E731
    stale = group(render({"stale": True}, draft=DRAFT))
    assert 'data-action="draft" data-job-id="s" data-start-url="/api/jobs/s/draft">Draft again</button>' in stale
    assert "out of date" in stale
    assert 'data-action="draft"' not in group(render({}, draft=DRAFT))
    assert 'data-action="draft"' not in group(render({"stale": True}, draft={**DRAFT, "running": True}))
    unsafe = {**DRAFT, "startUrl": "https://evil.example/draft"}
    assert 'data-action="draft"' not in group(render({"stale": True}, draft=unsafe))


def test_notes_the_musician_can_act_on_come_first() -> None:
    notes = [f"Fact {number}." for number in range(6)] + ["Choose 2/4 under Time signature.", "Move the bar lines <now>."]
    html = render({}, detail={**DETAIL, "warnings": notes, "notesToActOn": to_act_on(notes)})
    panel = html[html.index("Check by ear") : html.index("How the song is counted")]
    shown, more = panel.split("<details", 1)
    assert re.findall(r"<li>(.*?)</li>", shown) == ["Choose 2/4 under Time signature.", "Move the bar lines &lt;now&gt;.", "Fact 0."]
    assert "Show 5 more" in more and len(re.findall("<li>", more)) == 5
    few = render({}, detail={**DETAIL, "warnings": notes[:4]})
    assert "Show" not in few[few.index("Check by ear") : few.index("How the song is counted")] and all(note in few for note in notes[:4])


def test_warnings_name_lines_plainly_and_are_not_repeated() -> None:
    warnings = ["mix_melody: The highest note leads.", "full_mix: No drums.", "other_word: stays.", "Plain."]
    result = _run_node(
        f"""
const heard=transcriptionWarnings({{warnings:{json.dumps(warnings)}}});
console.log(JSON.stringify({{heard,parts:interpretationWarnings({{warnings:{json.dumps(warnings + ["New."])}}},heard)}}));
"""
    )
    assert result["heard"] == ["Melody: The highest note leads.", "Full mix: No drums.", "other_word: stays.", "Plain."]
    assert result["parts"] == ["New."]
