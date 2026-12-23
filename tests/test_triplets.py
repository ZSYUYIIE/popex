"""Beats whose onsets divide them in three are written as triplets (cycle 56)."""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET

import pytest
from midi_reader import note_events

from app.score_construction import (
    build_score_document,
    choose_triplet_beats,
    choose_tuplet_beats,
    is_triplet_position,
    score_to_midi_bytes,
    score_to_musicxml_text,
)
from test_score_construction import _note

BPM = 100.0
BEAT = 60.0 / BPM


def figure(bars: int = 4, triplet_beats: tuple[int, ...] = (1, 3), offsets=(0.0, 1 / 3, 2 / 3)) -> list[float]:
    """Onsets: straight eighths, and three equal notes in the listed beats of each bar."""
    times = []
    for bar in range(bars):
        for beat in range(4):
            start = (bar * 4 + beat) * BEAT
            positions = offsets if beat in triplet_beats else (0.0, 0.5)
            times += [start + position * BEAT for position in positions]
    return times


def line(times: list[float], length: float | None = None) -> list[dict]:
    notes = []
    for index, time in enumerate(times):
        end = times[index + 1] if length is None and index + 1 < len(times) else time + (length or 0.2)
        notes.append(_note(f"n{index}", time, end, 64 + index % 5))
    return notes


def beats_of(notes):
    return choose_triplet_beats(notes, beat_of=lambda s: s / BEAT, seconds_of=lambda b: b * BEAT)


def test_beats_divided_in_three_are_triplet_beats():
    assert beats_of(line(figure())) == [1, 3, 5, 7, 9, 11, 13, 15]


@pytest.mark.parametrize(
    "times",
    [
        figure(triplet_beats=()),  # straight eighths
        figure(bars=1, triplet_beats=(1,)),  # one triplet beat is not enough
        figure(offsets=(0.0, 2 / 3)),  # long-short (shuffle) without the middle third
        figure(offsets=(0.0, 1 / 3, 0.5)),  # a third mixed with an eighth
        [t + 0.0 for t in figure(offsets=(0.0, 0.29, 2 / 3))],  # the "e" played late is not a third
    ],
)
def test_straight_sparse_shuffled_or_mixed_beats_are_not_triplets(times):
    assert beats_of(line(times)) == []


def test_a_triplet_too_fast_to_read_is_not_written():
    fast = 60.0 / 240.0
    times = [(beat + offset) * fast for beat in range(16) for offset in (0.0, 1 / 3, 2 / 3)]
    assert choose_triplet_beats(line(times), beat_of=lambda s: s / fast, seconds_of=lambda b: b * fast) == []


def test_triplet_notes_are_placed_on_thirds_and_counted():
    document = build_score_document(line(figure()), tempo_bpm=BPM)
    notes = [note for measure in document["measures"] for note in measure["notes"]]
    beat_two = sorted(note["quantizedBeat"] for note in notes if 1 <= note["quantizedBeat"] < 2)
    assert beat_two == pytest.approx([1.0, 4 / 3, 5 / 3])
    assert all(note["quantizedBeat"] % 1 in (0.0, 0.5) for note in notes if int(note["quantizedBeat"]) % 2 == 0)
    assert document["rhythmGrids"][0]["tripletBeats"] == 8
    assert document["rhythmGrids"][0]["unit"] == "eighth"
    assert any(warning.startswith("8 beat(s) in 1 line(s) are written as triplets") for warning in document["warnings"])
    assert not any("note start(s) moved" in warning for warning in document["warnings"])
    assert is_triplet_position(4 / 3) and not is_triplet_position(1.5) and not is_triplet_position(2.0)


def test_straight_lines_have_no_triplet_beats():
    document = build_score_document(line(figure(triplet_beats=())), tempo_bpm=BPM)
    assert document["rhythmGrids"][0]["tripletBeats"] == 0
    assert not any("triplet" in warning for warning in document["warnings"])


def test_midi_places_triplets_exactly():
    document = build_score_document(line(figure(bars=1)), tempo_bpm=BPM)
    ons = sorted(tick for tick, status, _key, _velocity in note_events(score_to_midi_bytes(document)) if status & 0xF0 == 0x90)
    assert ons[:8] == [0, 240, 480, 640, 800, 960, 1200, 1440]


def _first_part_notes(document) -> list[ET.Element]:
    root = ET.fromstring(score_to_musicxml_text(document))
    return list(root.find("part").find("measure").iter("note"))


def test_musicxml_brackets_each_triplet_beat():
    document = build_score_document(line(figure(bars=1)), tempo_bpm=BPM)
    notes = _first_part_notes(document)
    durations = [int(note.find("duration").text) for note in notes]
    assert durations == [240, 240, 160, 160, 160, 240, 240, 160, 160, 160]
    modified = [note.find("time-modification") is not None for note in notes]
    assert modified == [False, False, True, True, True, False, False, True, True, True]
    tuplets = [note.find("notations/tuplet").get("type") if note.find("notations/tuplet") is not None else None for note in notes]
    assert tuplets == [None, None, "start", None, "stop", None, None, "start", None, "stop"]


def test_gaps_inside_a_triplet_beat_are_rests_and_crossing_notes_are_tied():
    # Beat 2: notes on its second and third thirds only; the last one rings
    # into beat 3. Beat 4: a triplet again, so the line has two triplet beats.
    notes = [
        _note("a", 0.0, 0.5 * BEAT, 60),
        _note("b", (1 + 1 / 3) * BEAT, (1 + 2 / 3) * BEAT, 62),
        _note("c", (1 + 2 / 3) * BEAT, 2.5 * BEAT, 64),
        _note("d", 3 * BEAT, (3 + 1 / 3) * BEAT, 65),
        _note("e", (3 + 1 / 3) * BEAT, (3 + 2 / 3) * BEAT, 67),
        _note("f", (3 + 2 / 3) * BEAT, 4 * BEAT, 69),
    ]
    document = build_score_document(notes, tempo_bpm=BPM)
    assert document["rhythmGrids"][0]["tripletBeats"] == 2
    elements = _first_part_notes(document)
    kinds = ["rest" if note.find("rest") is not None else note.find("pitch/step").text for note in elements]
    # C, then a triplet rest, D, E (tied across the beat), the rest of E, then F G A.
    # The rest of beat 1 and of beat 3 are plain rests.
    assert kinds == ["C", "rest", "rest", "D", "E", "E", "rest", "F", "G", "A"]
    assert [elements[index].findtext("type") for index in (1, 6)] == ["eighth", "eighth"]
    rest = elements[2]
    assert rest.find("time-modification") is not None and rest.find("notations/tuplet").get("type") == "start"
    tied = elements[4:6]
    assert [int(note.find("duration").text) for note in tied] == [160, 240]
    assert tied[0].find("tie[@type='start']") is not None and tied[1].find("tie[@type='stop']") is not None
    assert tied[0].find("notations/tuplet").get("type") == "stop" and tied[1].find("time-modification") is None


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
def test_triplet_musicxml_validates_against_the_schema():
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    document = build_score_document(line(figure()), tempo_bpm=BPM)
    assert schema.validate(etree.fromstring(score_to_musicxml_text(document).encode("utf-8"))), schema.error_log


def test_a_swung_recording_has_no_triplet_beats():
    swung = [(beat + offset) * BEAT for beat in range(16) for offset in (0.0, 0.66)]
    document = build_score_document(line(swung), tempo_bpm=BPM)
    assert document["swing"] is not None
    assert document["rhythmGrids"][0]["tripletBeats"] == 0


def test_saved_scores_record_triplet_beats_and_reject_tampering(tmp_path):
    import copy

    from app.score_artifacts import ScoreArtifactValidationError, validate_score_artifact
    from test_rhythm_grids import _saved_document

    _settings, _job_id, document = _saved_document(tmp_path)
    assert document["schemaVersion"] == 21
    assert all(grid["tripletBeats"] == 0 for grid in document["rhythmGrids"])
    note = next(note for measure in document["measures"] for note in measure["notes"])
    on_third = copy.deepcopy(document)
    moved = next(n for m in on_third["measures"] for n in m["notes"] if n["id"] == note["id"])
    moved["quantizedEndBeat"] = moved["quantizedBeat"] + 1 / 3
    moved["quantizedDurationBeats"] = 1 / 3
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(on_third)  # a third without triplet beats
    grid = next(g for g in on_third["rhythmGrids"] if g["sourceKind"] == note["sourceKind"])
    grid["tripletBeats"] = 2
    validate_score_artifact(on_third)
    grid["tripletBeats"] = 1
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(on_third)  # one triplet beat is never claimed
    older = copy.deepcopy(document)
    older["schemaVersion"] = 11
    older["percussion"].pop("gridUnit")  # from schema 19
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(older)  # schema 11 grids have no tripletBeats


def test_a_line_heard_early_throughout_still_shows_its_triplets():
    # Every onset 25 ms early: the middle third lands 0.29 of the beat after
    # the beat line, but only 0.042 beats after the line's own (early) downbeat.
    early = [time - 0.025 for time in figure()]
    assert beats_of(line(early)) == [1, 3, 5, 7, 9, 11, 13, 15]


def test_a_beat_mixing_thirds_with_a_corrected_sixteenth_keeps_plain_durations():
    document = build_score_document(line(figure(bars=1)), tempo_bpm=BPM)
    notes = document["measures"][0]["notes"]
    # A musician moves the last triplet note of beat 2 to its "a" (quarter steps).
    last = max((note for note in notes if 1 < note["quantizedBeat"] < 2), key=lambda note: note["quantizedBeat"])
    last["quantizedBeat"], last["quantizedEndBeat"], last["quantizedDurationBeats"] = 1.75, 2.0, 0.25
    elements = _first_part_notes(document)
    beat_two = elements[2:5]
    assert all(note.find("time-modification") is None for note in beat_two)
    assert [int(note.find("duration").text) for note in elements[3:5]] == [160, 120]  # 1⅓→1⅔, then 1.75→2
    # Beat 4 is still a bracketed triplet.
    assert sum(note.find("time-modification") is not None for note in elements) == 3


# ---------------------------------------------------------------------------
# Rarer triplets (cycle 58)


def test_sixteenth_triplets_are_six_to_a_beat():
    times = figure(triplet_beats=(1, 3), offsets=tuple(step / 6 for step in range(6)))
    divisions = choose_tuplet_beats(line(times), beat_of=lambda s: s / BEAT, seconds_of=lambda b: b * BEAT)
    assert divisions == {beat: 6 for beat in (1, 3, 5, 7, 9, 11, 13, 15)}
    document = build_score_document(line(times), tempo_bpm=BPM)
    beat_two = sorted(n["quantizedBeat"] for m in document["measures"] for n in m["notes"] if 1 <= n["quantizedBeat"] < 2)
    assert beat_two == pytest.approx([1 + step / 6 for step in range(6)])


def test_sixteenth_triplets_are_written_as_sextuplets():
    times = figure(bars=1, triplet_beats=(1, 3), offsets=tuple(step / 6 for step in range(6)))
    elements = _first_part_notes(build_score_document(line(times), tempo_bpm=BPM))
    beat_two = elements[2:8]
    assert [int(note.find("duration").text) for note in beat_two] == [80] * 6
    assert {(note.find("time-modification/actual-notes").text, note.find("time-modification/normal-notes").text) for note in beat_two} == {("6", "4")}
    assert beat_two[0].find("notations/tuplet").get("type") == "start" and beat_two[-1].find("notations/tuplet").get("type") == "stop"


def quarter_triplet_times(bars: int = 4) -> list[float]:
    """Each bar: a quarter-note triplet over beats 1-2, then two straight eighths per beat."""
    times = []
    for bar in range(bars):
        start = bar * 4 * BEAT
        times += [start + position * BEAT for position in (0.0, 2 / 3, 4 / 3, 2.0, 2.5, 3.0, 3.5)]
    return times


def test_quarter_note_triplets_span_two_beats():
    notes = line(quarter_triplet_times())
    divisions = choose_tuplet_beats(notes, beat_of=lambda s: s / BEAT, seconds_of=lambda b: b * BEAT)
    assert divisions == {beat: 3 for bar in range(4) for beat in (bar * 4, bar * 4 + 1)}
    document = build_score_document(notes, tempo_bpm=BPM)
    first_bar = sorted(n["quantizedBeat"] for n in document["measures"][0]["notes"])
    assert first_bar == pytest.approx([0.0, 2 / 3, 4 / 3, 2.0, 2.5, 3.0, 3.5])
    elements = _first_part_notes(document)
    group = elements[:3]
    assert [int(note.find("duration").text) for note in group] == [320, 320, 320]
    assert all(note.find("tie") is None for note in group)  # the middle note is not split at beat 2
    assert group[0].find("notations/tuplet").get("type") == "start" and group[2].find("notations/tuplet").get("type") == "stop"
    assert all(note.find("time-modification") is None for note in elements[3:])


def test_a_long_note_inside_a_sextuplet_is_split_into_written_values():
    from app.score_construction import _tuplet_values

    assert _tuplet_values(400, 6, 4) == [320, 80]  # five sixteenth triplets: a quarter-triplet value tied to one
    assert _tuplet_values(800, 3, 2) == [640, 160]
    assert _tuplet_values(160, 3, 2) == [160]


def test_sixths_are_triplet_positions_but_halves_are_not():
    assert is_triplet_position(1 + 1 / 6) and is_triplet_position(5 / 6)
    assert not is_triplet_position(0.5) and not is_triplet_position(0.25)


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
def test_rarer_triplet_musicxml_validates_against_the_schema():
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    for times in (quarter_triplet_times(), figure(offsets=tuple(step / 6 for step in range(6)))):
        text = score_to_musicxml_text(build_score_document(line(times), tempo_bpm=BPM))
        assert schema.validate(etree.fromstring(text.encode("utf-8"))), schema.error_log
