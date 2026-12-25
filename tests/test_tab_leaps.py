"""The fretting hand gets where the tablature sends it (Cycle 201)."""

from __future__ import annotations

import json

from app.score_pipeline import SCORE_PIPELINE_VERSION, score_outdated_reason
from app.tablature import assign_tablature
from test_frontend_score import SUMMARY, _run_node

G_MINOR, HIGH_A = (43, 55, 58, 62), 81  # the chord sits at frets 3 to 5, the A at fret 17


def notes(step: float, stray: tuple[int, ...] = (HIGH_A,)) -> list[dict]:
    """G minor chords every ``step`` beats, with ``stray`` in the place of the fourth."""
    chords = [G_MINOR, G_MINOR, G_MINOR, stray, G_MINOR, G_MINOR, G_MINOR]
    return [
        {"id": f"{index}-{midi}", "midiNote": midi, "quantizedBeat": index * step, "confidence": 0.8}
        for index, chord in enumerate(chords) for midi in chord
    ]


def test_a_stray_high_note_in_a_hurry_has_no_fret() -> None:
    result = assign_tablature(notes(0.5), "guitar", seconds_per_beat=0.5)
    assert result[f"3-{HIGH_A}"] == {"status": "unplayable", "string": None, "fret": None}
    others = [place for note, place in result.items() if note != f"3-{HIGH_A}"]
    assert all(place["status"] == "assigned" and place["fret"] <= 6 for place in others)


def test_with_time_to_move_it_has_one() -> None:
    result = assign_tablature(notes(4.0), "guitar", seconds_per_beat=0.5)
    assert result[f"3-{HIGH_A}"] == {"status": "assigned", "string": 1, "fret": 17}


def test_the_rest_of_the_chord_stays_under_the_hand() -> None:
    result = assign_tablature(notes(0.5, (*G_MINOR, HIGH_A)), "guitar", seconds_per_beat=0.5)
    assert result[f"3-{HIGH_A}"]["status"] == "unplayable"
    assert [result[f"3-{midi}"]["fret"] for midi in G_MINOR] == [result[f"2-{midi}"]["fret"] for midi in G_MINOR]


def test_a_run_up_the_neck_keeps_every_note() -> None:
    run = [
        {"id": str(midi), "midiNote": midi, "quantizedBeat": index * 0.25, "confidence": 0.8}
        for index, midi in enumerate(range(55, 82, 2))
    ]
    result = assign_tablature(run, "guitar", seconds_per_beat=0.5)
    assert all(place["status"] == "assigned" for place in result.values())


def test_a_bass_line_with_octaves_keeps_every_note() -> None:
    line = [
        {"id": str(index), "midiNote": midi, "quantizedBeat": index * 0.5, "confidence": 0.8}
        for index, midi in enumerate([33, 45, 33, 45, 29, 41, 31, 43] * 2)
    ]
    result = assign_tablature(line, "bass", seconds_per_beat=0.5)
    assert all(place["status"] == "assigned" for place in result.values())


def test_older_scores_with_a_guitar_line_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-" + "v54", "score_note_count": 40, "percussion_event_count": 0,
        "score_tablature_request": json.dumps({"bass": "mix_bass", "guitar": "mix_chords"}),
    }
    assert score_outdated_reason(record) == "guitar-reach"
    assert score_outdated_reason({**record, "score_version": SCORE_PIPELINE_VERSION}) is None
    assert score_outdated_reason({**record, "score_tablature_request": None}) == "doubtful-notes"
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"guitar-reach"}}}})}}));
""")["html"]
    assert "frets the hand can reach in time" in page
