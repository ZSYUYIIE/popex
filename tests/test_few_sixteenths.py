"""A line with only a few sixteenths still shows them (Cycle 98)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from app.score_artifacts import ScoreArtifactValidationError, validate_score_artifact
from app.score_construction import build_score_document, choose_drum_grid, choose_rhythm_grids, sixteenths_supported
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node
from test_rhythm_grids import SPB, _saved_document


def tune(bars: int = 16, *, dotted_every: int = 4) -> list[dict]:
    """Eighths, with a dotted eighth and a sixteenth on beat 2 of every fourth bar."""
    notes = []
    for bar in range(bars):
        starts = [step / 2 for step in range(8)]
        if bar % dotted_every == 0:
            starts[3] = 1.75
        for index, start in enumerate(starts):
            end = starts[index + 1] if index < 7 else 4.0
            notes.append((bar * 4 + start, bar * 4 + end))
    return [
        {"id": f"n{index}", "sourceKind": "vocals", "startSeconds": start * SPB, "endSeconds": end * SPB - 0.01,
         "midiNote": 60 + index % 5, "confidence": 0.9}
        for index, (start, end) in enumerate(notes)
    ]


def placed(document) -> list[dict]:
    return [note for measure in document["measures"] for note in measure["notes"]]


def test_four_sixteenths_in_sixteen_bars_are_written() -> None:
    notes = tune()
    (grid,) = choose_rhythm_grids(notes, seconds_per_beat=SPB)
    assert (grid["unit"], grid["offEighthOnsets"], grid["confidentOnsets"], grid["strayOnsets"]) == ("sixteenth", 4, 128, 0)
    written = placed(build_score_document(notes, tempo_bpm=100.0))
    late = [note for note in written if note["quantizedBeat"] % 0.5]
    assert [note["quantizedBeat"] for note in late] == [1.75, 17.75, 33.75, 49.75]
    before = [note for note in written if note["quantizedBeat"] in (1.0, 17.0)]
    assert [note["quantizedDurationBeats"] for note in before] == [0.75, 0.75]  # dotted eighths


@pytest.mark.parametrize(
    ("confident", "supporting", "stray", "expected"),
    [
        (20, 3, None, True),  # a clear share needs no more
        (100, 4, None, False),
        (100, 4, 0, True),
        (100, 3, 0, False),  # too few to be sure
        (300, 5, 0, False),  # hardly any of the line
        (100, 4, 50, False),  # stray notes explain them
        (100, 5, 50, True),
    ],
)
def test_a_few_must_stand_out_from_the_strays(confident, supporting, stray, expected) -> None:
    assert sixteenths_supported(confident, supporting, stray) is expected


def test_loosely_timed_notes_do_not_earn_sixteenths() -> None:
    notes = tune()
    for index, note in enumerate(notes):
        if index % 8 in (1, 5, 6):  # 60 ms late, between an eighth and a sixteenth
            note["startSeconds"] += 0.06
    (grid,) = choose_rhythm_grids(notes, seconds_per_beat=SPB)
    assert grid["strayOnsets"] == 48 and grid["unit"] == "eighth"


def test_ends_fall_on_eighths_unless_a_note_starts_there() -> None:
    notes = tune()
    for note in notes[8:16]:
        note["endSeconds"] -= 0.3 * SPB  # played short: a quarter of a beat early, heard on a sixteenth
    written = placed(build_score_document(notes, tempo_bpm=100.0))
    assert [note["quantizedDurationBeats"] for note in written[8:16]] == [0.5] * 8
    assert {note["quantizedDurationBeats"] for note in written} == {0.25, 0.5, 0.75}


def test_the_drum_part_keeps_its_own_rule() -> None:
    hits = [{"timeSeconds": note["startSeconds"], "resolved": True} for note in tune()]
    assert choose_drum_grid(hits, seconds_per_beat=SPB) == "eighth"


def test_saved_grids_record_the_strays_from_schema_22(tmp_path: Path) -> None:
    _settings, _job_id, document = _saved_document(tmp_path)
    assert all(grid["strayOnsets"] >= 0 for grid in document["rhythmGrids"])
    few = copy.deepcopy(document)
    few["rhythmGrids"][0].update(
        unit="sixteenth", unitBeats=0.25, reason="off-eighth-onsets", confidentOnsets=100, offEighthOnsets=5, strayOnsets=10
    )
    validate_score_artifact(few)
    older = copy.deepcopy(few)
    older["schemaVersion"] = 21
    del older["tonality"]["keyChanges"], older["timing"]["slowerTempoBpm"]
    for grid in older["rhythmGrids"]:
        del grid["strayOnsets"]
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(older)  # a few were not enough then
    older["rhythmGrids"][0]["offEighthOnsets"] = 20
    validate_score_artifact(older)
    broken = copy.deepcopy(few)
    broken["rhythmGrids"][0]["strayOnsets"] = 96
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(broken)


def test_older_scores_with_notes_are_flagged() -> None:
    record = {"score_version": "score-pipeline-v32", "score_note_count": 40}
    assert score_outdated_reason(record) == "few-sixteenths"
    assert score_outdated_reason({**record, "score_note_count": 0}) is None
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v66"}) is None
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"few-sixteenths"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "only a few sixteenths" in result["stale"]
