"""A held note split in two by the note model is written once (Cycle 75)."""

from __future__ import annotations

import json

from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node


def test_scores_with_notes_from_v23_are_flagged_and_the_page_says_why() -> None:
    record = {"score_version": "score-pipeline-v23", "score_note_count": 12}
    assert score_outdated_reason(record) == "joined-notes"
    assert score_outdated_reason({**record, "score_note_count": 0}) is None
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v51"}) is None
    # An older reason that also applies is reported first.
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v22"}) == "key-signature-notes"
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"joined-notes"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "held note heard as two pieces was written as one note" in result["stale"]
