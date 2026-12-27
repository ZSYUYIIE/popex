"""Guitar tablature leaves a note its string while it sounds (Cycle 302)."""

from __future__ import annotations

import json

from app.score_pipeline import SCORE_PIPELINE_VERSION, score_outdated_reason
from app.tablature import TAB_INSTRUMENTS, assign_tablature
from test_frontend_score import SUMMARY, _run_node


def played(pitches: list[int], lasts: float | None, *, step: float = 0.5) -> list[tuple[int, int]]:
    """An arpeggio, an eighth after the other; every note lasts to beat ``lasts``, or its own eighth."""
    line = [
        {"id": str(index), "midiNote": midi, "quantizedBeat": index * step, "confidence": 0.8,
         "quantizedDurationBeats": step if lasts is None else lasts - index * step}
        for index, midi in enumerate(pitches)
    ]
    places = assign_tablature(line, "guitar", seconds_per_beat=0.5)
    assert all(place["status"] == "assigned" for place in places.values())
    result = [(places[str(index)]["string"], places[str(index)]["fret"]) for index in range(len(pitches))]
    assert all(TAB_INSTRUMENTS["guitar"].strings[string - 1] + fret == midi for (string, fret), midi in zip(result, pitches))
    return result


def test_a_broken_chord_can_ring() -> None:
    e_flat = [51, 55, 58, 63, 67]
    short, ringing = played(e_flat, None), played(e_flat, 4.0)
    assert len({string for string, _ in short}) < 5  # one string twice is fine when no note has to last
    assert len({string for string, _ in ringing}) == 5
    fretted = [fret for _, fret in ringing if fret]
    assert max(fretted) - min(fretted) <= 4  # and one hand holds them all


def test_a_shape_that_rang_before_stays_as_it_was() -> None:
    assert played([48, 52, 55, 60, 64], 4.0) == [(5, 3), (4, 2), (3, 0), (2, 1), (1, 0)]


def test_the_same_note_again_and_a_little_overlap_cost_nothing() -> None:
    again = [48, 52, 48, 52, 48, 52]
    assert len(set(played(again, 4.0))) == 2
    line = [60, 62, 64, 65, 67, 69, 71, 72]
    overlapping = [
        {"id": str(index), "midiNote": midi, "quantizedBeat": index * 0.5, "confidence": 0.8, "quantizedDurationBeats": 0.65}
        for index, midi in enumerate(line)
    ]
    places = assign_tablature(overlapping, "guitar", seconds_per_beat=0.5)
    assert [(places[str(index)]["string"], places[str(index)]["fret"]) for index in range(8)] == played(line, None)


def test_older_scores_with_a_guitar_line_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-" + "v69", "score_note_count": 40, "percussion_event_count": 0,
        "score_tablature_request": json.dumps({"bass": "mix_bass", "guitar": "mix_chords"}),
    }
    assert score_outdated_reason(record) == "ringing-notes"
    assert score_outdated_reason({**record, "score_version": SCORE_PIPELINE_VERSION}) is None
    assert score_outdated_reason({**record, "score_tablature_request": None}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"ringing-notes"}}}})}}));
""")["html"]
    assert "chords that can ring" in page
