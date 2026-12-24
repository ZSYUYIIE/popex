"""The short gap a player leaves before the next note is not a rest (Cycle 165)."""

from __future__ import annotations

import json

import pytest

from app.score_construction import build_score_document
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node

BEAT = 0.6


def written(*notes: tuple[float, float], line: str = "other", midi: int = 60) -> list[tuple[float, float]]:
    """Start and end, in beats of bar 1, of notes given in beats, below a line of steady sixteenths."""
    # Six more bars with sixteenths, so the line is written on sixteenths at all.
    later = [(16 + step / 4, 16 + step / 4 + 0.22) for step in range(96)]
    events = [
        {"id": f"n{index:04d}", "sourceKind": line, "startSeconds": start * BEAT, "endSeconds": end * BEAT,
         "midiNote": midi, "confidence": 0.9}
        for index, (start, end) in enumerate([*notes, *later])
    ]
    document = build_score_document(events, tempo_bpm=60 / BEAT, beats_per_measure=4)
    assert document["rhythmGrids"][0]["unit"] == "sixteenth"
    return [(note["quantizedBeat"], note["quantizedEndBeat"]) for note in document["measures"][0]["notes"]]


@pytest.mark.parametrize("line", ["other", "vocals"])
def test_a_note_lasts_until_the_next_where_a_sixteenth_lies_between(line: str) -> None:
    # Played for half their length: an eighth, two sixteenths apart by one, a dotted eighth.
    assert written((0.0, 0.25), (0.5, 0.75), (1.25, 1.5), (1.75, 2.0), line=line)[:3] == [(0.0, 0.5), (0.5, 1.0), (1.25, 1.75)]


def test_longer_rests_and_gaps_on_a_beat_stay() -> None:
    notes = written((0.0, 0.5), (1.0, 2.0), (2.25, 2.5), (3.0, 3.5))
    assert notes == [(0.0, 0.5), (1.0, 2.0), (2.25, 2.5), (3.0, 3.5)]


def test_a_note_let_go_a_little_after_the_beat_ends_on_it() -> None:
    assert written((0.75, 1.25), (1.75, 3.25)) == [(0.75, 1.0), (1.75, 3.0)]
    # Only a sixteenth from the next note, it reaches for that one instead.
    assert written((0.75, 1.25), (1.5, 2.0))[0] == (0.75, 1.5)
    # And one that starts on the beat keeps its length.
    assert written((1.0, 1.25), (1.25, 1.5), (3.0, 3.5))[0] == (1.0, 1.25)


def test_the_last_note_has_nothing_to_reach_for() -> None:
    assert written((0.25, 0.5)) == [(0.25, 0.5)]


def test_the_shift_is_measured_from_the_new_end() -> None:
    events = [
        {"id": f"n{index:04d}", "sourceKind": "other", "startSeconds": start * BEAT, "endSeconds": (start + 0.25) * BEAT,
         "midiNote": 60, "confidence": 0.9}
        for index, start in enumerate([0.25, 0.75, *(4 + step / 4 for step in range(64))])
    ]
    first = build_score_document(events, tempo_bpm=60 / BEAT, beats_per_measure=4)["measures"][0]["notes"][0]
    assert first["quantizedEndBeat"] == 0.75 and first["endSeconds"] == pytest.approx(0.5 * BEAT)
    assert first["quantizationShiftSeconds"] == pytest.approx(0.25 * BEAT, abs=1e-3)


def test_older_scores_are_flagged() -> None:
    record = {"score_version": "score-pipeline-" + "v47", "score_note_count": 40, "percussion_event_count": 0}
    assert score_outdated_reason(record) == "short-rests"
    assert score_outdated_reason({**record, "score_note_count": 0}) is None
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v50"}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"short-rests"}}}})}}));
""")["html"]
    assert "written as a sixteenth rest" in page
