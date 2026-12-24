"""Swung eighths are written straight under a Swing marking (cycle 54)."""

from __future__ import annotations

import xml.etree.ElementTree as ET

import pytest
from midi_reader import note_events

from app.score_construction import (
    build_score_document,
    detect_swing,
    score_to_midi_bytes,
    score_to_musicxml_text,
    swung_beat,
)
from test_score_construction import _note
from test_score_percussion import hit_input

BPM = 120.0
BEAT = 60.0 / BPM


def eighths(offbeat: float, bars: int = 4, jitter: float = 0.0) -> list[float]:
    """Onset times of a line of eighths with the offbeat at ``offbeat`` of the beat."""
    times = []
    for beat in range(bars * 4):
        wobble = jitter * ((beat * 7) % 5 - 2) / 2
        times += [(beat + wobble) * BEAT, (beat + offbeat + wobble) * BEAT]
    return times


def line(times: list[float], midi: int = 67) -> list[dict]:
    return [_note(f"n{index}", time, time + 0.18, midi + index % 3) for index, time in enumerate(times)]


def test_swung_offbeats_are_detected_with_their_ratio():
    swing = detect_swing([time / BEAT for time in eighths(0.66)])
    assert swing == {"ratio": 0.66, "swungOnsets": 16, "straightOnsets": 0}


@pytest.mark.parametrize(
    "beats",
    [
        [time / BEAT for time in eighths(0.5)],  # straight
        [time / BEAT for time in eighths(0.5, jitter=0.04)],  # straight, loosely played
        [time / BEAT for time in eighths(0.66, bars=2)],  # too few offbeats
        [time / BEAT for time in eighths(0.66)] + [b + 0.25 for b in range(16)],  # sixteenths too
        [time / BEAT for time in eighths(0.66)] + [b + 0.5 for b in range(12)],  # half straight
    ],
)
def test_straight_sparse_or_sixteenth_lines_are_not_swing(beats):
    assert detect_swing(beats) is None


def test_swung_eighths_are_written_straight_and_timed_against_the_swing():
    document = build_score_document(line(eighths(0.66)), tempo_bpm=BPM)
    notes = [note for measure in document["measures"] for note in measure["notes"]]
    assert {note["quantizedBeat"] % 1 for note in notes} == {0.0, 0.5}
    # Each start is where its written position is played.
    assert max(abs(swung_beat(note["quantizedBeat"], 0.66) * BEAT - note["startSeconds"]) for note in notes) < 0.001
    assert document["swing"]["ratio"] == 0.66
    assert {grid["reason"] for grid in document["rhythmGrids"]} == {"swing"}
    assert any(warning.startswith("The eighths swing: 16 off-beat notes") for warning in document["warnings"])
    assert not any("note start(s) moved" in warning for warning in document["warnings"])


def test_straight_eighths_are_unchanged():
    document = build_score_document(line(eighths(0.5)), tempo_bpm=BPM)
    assert document["swing"] is None
    assert {grid["reason"] for grid in document["rhythmGrids"]} != {"swing"}
    assert not any("swing" in warning.lower() for warning in document["warnings"])


def test_drum_hits_follow_the_swing():
    hits = [hit_input(f"e{index}", "closed_high_frequency", time) for index, time in enumerate(eighths(0.66))]
    document = build_score_document([], tempo_bpm=BPM, percussion_hits=hits)
    placed = [hit for measure in document["measures"] for hit in measure["percussionHits"]]
    assert document["swing"] is not None  # drum hits alone are evidence
    assert {hit["quantizedBeat"] % 1 for hit in placed} == {0.0, 0.5}
    assert max(hit["quantizationShiftSeconds"] for hit in placed) < 0.01


def test_midi_plays_the_offbeats_swung():
    document = build_score_document(line(eighths(0.66)), tempo_bpm=BPM)
    ons = sorted(tick for tick, status, _key, _velocity in note_events(score_to_midi_bytes(document)) if status & 0xF0 == 0x90)
    assert ons[:4] == [0, round(0.66 * 480), 480, 480 + round(0.66 * 480)]
    assert swung_beat(1.5, 0.66) == pytest.approx(1.66)
    assert swung_beat(1.25, 0.66) == pytest.approx(1.33)


def test_musicxml_marks_swing_on_the_first_bar_only():
    document = build_score_document(line(eighths(0.66)), tempo_bpm=BPM)
    root = ET.fromstring(score_to_musicxml_text(document))
    first, second = root.find("part").findall("measure")[:2]
    assert [words.text for words in first.iter("words")] == ["Swing"]
    assert first.find(".//metronome") is not None
    assert not list(second.iter("words"))
    straight = ET.fromstring(score_to_musicxml_text(build_score_document(line(eighths(0.5)), tempo_bpm=BPM)))
    assert not [words for words in straight.iter("words") if words.text == "Swing"]


def test_saved_scores_record_the_swing_and_reject_tampering(tmp_path):
    import copy

    from app.score_artifacts import ScoreArtifactValidationError, validate_score_artifact
    from test_rhythm_grids import _saved_document

    _settings, _job_id, document = _saved_document(tmp_path)
    assert document["schemaVersion"] == 26
    assert document["timing"]["swing"] is None  # the fixture plays straight
    validate_score_artifact(document)
    swing = {"ratio": 0.66, "swungOnsets": 20, "straightOnsets": 2}
    claimed = copy.deepcopy(document)
    claimed["timing"]["swing"] = swing
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(claimed)  # the grids were not written swung
    for grid in claimed["rhythmGrids"]:
        grid.update(unit="eighth", unitBeats=0.5, reason="swing")
    validate_score_artifact(claimed)
    for bad in ({**swing, "ratio": 0.9}, {**swing, "swungOnsets": 3}, {**swing, "straightOnsets": 30}, {**swing, "extra": 1}):
        tampered = copy.deepcopy(claimed)
        tampered["timing"]["swing"] = bad
        with pytest.raises(ScoreArtifactValidationError):
            validate_score_artifact(tampered)
    older = copy.deepcopy(claimed)
    older["schemaVersion"] = 10
    older["percussion"].pop("gridUnit")  # from schema 19
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(older)  # schema 10 has no swing
