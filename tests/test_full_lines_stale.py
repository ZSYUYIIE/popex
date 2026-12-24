"""Scores from before their lines were heard better say so (Cycles 189 and 198)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.score_pipeline import PRE_FULL_LINE_TRANSCRIPTION_VERSIONS, SCORE_PIPELINE_VERSION, score_outdated_reason
from app.transcription_pipeline import TRANSCRIPTION_VERSION
from test_frontend_score import SUMMARY, _run_node

RECORD = {
    "score_version": SCORE_PIPELINE_VERSION, "score_note_count": 40, "percussion_event_count": 0,
    "transcription_version": "stem-notes-onset-" + "v23", "separation_status": "not_started",
}


@pytest.mark.parametrize("number", [17, 21, 25, 28, 30])
@pytest.mark.parametrize("stems", ["not_started", "completed"])
def test_older_scores_are_flagged(number: int, stems: str) -> None:
    record = {**RECORD, "transcription_version": f"stem-notes-onset-v{number}", "separation_status": stems}
    assert score_outdated_reason(record) == "full-lines"


def test_other_scores_are_not() -> None:
    assert TRANSCRIPTION_VERSION not in PRE_FULL_LINE_TRANSCRIPTION_VERSIONS
    assert score_outdated_reason({**RECORD, "transcription_version": TRANSCRIPTION_VERSION}) is None
    assert score_outdated_reason({**RECORD, "score_note_count": 0}) is None
    # An older reason that says more about the score comes first.
    assert score_outdated_reason({**RECORD, "transcription_version": "stem-notes-onset-" + "v15"}) == "bass-strikes"


def test_the_page_and_the_warning_say_what_a_new_draft_brings() -> None:
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"full-lines"}}}})}}));
""")["html"]
    assert "heard less of what is sung and played" in page and "Corrections carry over" in page
    source = Path("app/main.py").read_text(encoding="utf-8")
    assert 'outdated == "full-lines"' in source
