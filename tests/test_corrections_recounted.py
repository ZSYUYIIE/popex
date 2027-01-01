"""What a musician wrote stays with its moment when the song is counted in another way (Cycle 421)."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from app.recorded_places import RecordedBars
from app.score_corrections import anchor_operations, apply_corrections, new_operation, new_step
from test_harmony_api import make_settings
from test_score_corrections import build, client_for, hits_of, notes_of, stored_document
from test_score_percussion import create_drum_job


@pytest.fixture()
def document(tmp_path: Path) -> dict:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
    return stored_document(settings, job_id)


def counted(document: dict, *, first: float = 0.0, beat: float = 0.5, meter: int = 4, short: dict | None = None, until: float = 24.0) -> dict:
    """An empty score of the same recording whose bars start at ``first`` and have ``meter`` beats."""
    empty = copy.deepcopy(document)
    empty["timing"]["beatsPerMeasure"] = meter
    empty["timing"]["tempoBpm"] = 60 / beat
    blank = {**copy.deepcopy(document["measures"][0]), "notes": [], "percussionHits": [], "chordSymbol": None}
    measures, start = [], first
    while start < until - 0.01:
        beats = (short or {}).get(len(measures), meter)
        bar = {**copy.deepcopy(blank), "measureIndex": len(measures), "startSeconds": start, "endSeconds": start + beats * beat}
        if beats != meter:
            bar["beats"] = beats
        measures.append(bar)
        start += beats * beat
    empty["measures"] = measures
    return empty


def seconds(document: dict, beat: float) -> float:
    meter = document["timing"]["beatsPerMeasure"]
    bar = document["measures"][int(beat // meter)]
    length = (bar["endSeconds"] - bar["startSeconds"]) / bar.get("beats", meter)
    return round(bar["startSeconds"] + beat % meter * length, 3)


def line(document: dict) -> str:
    return document["rhythmGrids"][0]["sourceKind"]


def written(document: dict, operations: list[dict], other: dict) -> tuple[list, dict]:
    stored = anchor_operations(document, operations)
    after, report = apply_corrections(other, stored)
    notes = [(seconds(after, note["quantizedBeat"]), note["quantizedDurationBeats"], note["midiNote"]) for note in notes_of(after)]
    hits = [(seconds(after, hit["quantizedBeat"]), hit["broadVoice"]) for hit in hits_of(after)]
    return sorted(notes) + sorted(hits), report


NOTE = {"op": "add_note", "measureIndex": 3, "beat": 1.5, "durationBeats": 1, "midiNote": 72}
HIT = {"op": "add_hit", "measureIndex": 3, "beat": 2.5, "broadVoice": "cowbell"}


@pytest.mark.parametrize(
    ("other", "length"),
    [
        ({}, 1),
        ({"first": 0.5}, 1),  # the bar lines one beat later
        ({"first": 1.0}, 1),
        ({"first": 0.25}, 1),  # half a beat later
        ({"meter": 3}, 1),
        ({"short": {1: 2}}, 1),  # a shorter bar before it
        ({"beat": 0.25}, 2),  # twice the tempo
        ({"beat": 0.25, "first": 0.5}, 2),
        ({"beat": 1.0}, 0.5),  # half the tempo
        ({"first": 0.04}, 1),  # the same bars, a little beside
    ],
)
def test_a_note_and_a_hit_stay_with_their_moment(document: dict, other: dict, length: float) -> None:
    old = counted(document)
    operations = [new_operation({**NOTE, "line": line(document)}), new_operation(HIT)]
    found, report = written(old, operations, counted(document, **other))
    assert report["notApplicable"] == []
    aside = 0.04 if other.get("first") == 0.04 else 0
    assert found == [(6.75 + aside, length, 72), (7.25 + aside, "cowbell")]


def test_a_moved_note_and_hit_stay_where_they_were_put(document: dict) -> None:
    note, hit = notes_of(document)[0], hits_of(document)[0]
    operations = anchor_operations(document, [
        new_operation({"op": "set_note_timing", "target": {"noteId": note["id"]}, "measureIndex": 1, "beat": 1, "durationBeats": 0.5}),
        new_operation({"op": "set_hit_timing", "target": {"eventId": hit["eventId"], "hitIndex": hit["hitIndex"]}, "measureIndex": 1, "beat": 1}),
    ])
    bars = document["measures"]
    at = bars[1]["startSeconds"] + (bars[1]["endSeconds"] - bars[1]["startSeconds"]) / 4
    faster = counted(document, first=bars[0]["startSeconds"], beat=(bars[1]["endSeconds"] - bars[1]["startSeconds"]) / 8)
    faster["measures"][0]["notes"], faster["measures"][0]["percussionHits"] = [copy.deepcopy(note)], [copy.deepcopy(hit)]
    after, report = apply_corrections(faster, operations)
    assert report["notApplicable"] == []
    assert [(seconds(after, item["quantizedBeat"]), item["quantizedDurationBeats"]) for item in notes_of(after)] == [(round(at, 3), 1)]
    assert [seconds(after, item["quantizedBeat"]) for item in hits_of(after)] == [round(at, 3)]


@pytest.mark.parametrize("other", [{"first": 0.5}, {"beat": 0.25}, {"beat": 1.0}, {"meter": 3}, {"short": {2: 3}}])
def test_a_written_bar_replaces_the_same_stretch_of_the_recording(document: dict, other: dict) -> None:
    name = line(document)
    old, new = counted(document), counted(document, **other)
    # Notes that the recording has on every beat of the new draft, and a hit on each.
    meter, index = new["timing"]["beatsPerMeasure"], 0
    beat = 60 / new["timing"]["tempoBpm"]
    template, drum = notes_of(document)[0], hits_of(document)[0]
    for measure in new["measures"]:
        for place in range(measure.get("beats", meter)):
            start = measure["measureIndex"] * meter + place
            measure["notes"].append({**copy.deepcopy(template), "id": f"n{index}", "sourceKind": name, "midiNote": 50, "tab": None,
                                     "quantizedBeat": start, "quantizedEndBeat": start + 1, "quantizedDurationBeats": 1})
            measure["percussionHits"].append({**copy.deepcopy(drum), "eventId": f"h{index}", "broadVoice": "low_drum", "quantizedBeat": start})
            index += 1
    operations = [
        new_operation({"op": "set_bar_notes", "target": {"measureIndex": 3}, "line": name,
                       "notes": [{"beat": beat, "durationBeats": 1, "midiNote": 60 + beat} for beat in range(4)]}),
        new_operation({"op": "set_bar_drums", "target": {"measureIndex": 3},
                       "hits": [{"beat": beat, "broadVoice": "cowbell"} for beat in range(4)]}),
    ]
    found, report = written(old, operations, new)
    assert report["notApplicable"] == []
    notes = [item for item in found if len(item) == 3]
    assert [(at, pitch) for at, _length, pitch in notes if 6 <= at < 8] == [(6.0, 60), (6.5, 61), (7.0, 62), (7.5, 63)]
    assert {pitch for at, _length, pitch in notes if not 6 <= at < 8} == {50}
    assert len(notes) == index - round(2 / beat) + 4
    hits = [item for item in found if len(item) == 2]
    assert [at for at, voice in hits if voice == "cowbell"] == [6.0, 6.5, 7.0, 7.5]
    assert not any(6 <= at < 8 for at, voice in hits if voice == "low_drum")


def test_copied_bars_follow_together(document: dict) -> None:
    name = line(document)
    operations = new_step(
        {"op": "set_bar_notes", "target": {"measureIndex": bar}, "line": name, "notes": [{"beat": 3, "durationBeats": 2, "midiNote": 60 + bar}]}
        for bar in (2, 3, 4)
    )
    found, report = written(counted(document), operations, counted(document, first=0.5))
    assert report["notApplicable"] == []
    assert found == [(5.5, 2, 62), (7.5, 2, 63), (9.5, 2, 64)]


def test_the_last_bar_may_end_after_the_song(document: dict) -> None:
    drums = {"op": "set_bar_drums", "target": {"measureIndex": 11}, "hits": [{"beat": 0, "broadVoice": "cowbell"}]}
    found, report = written(counted(document), [new_operation(drums)], counted(document, first=0.5, until=23.0))
    assert report["notApplicable"] == [] and found == [(22.0, "cowbell")]


@pytest.mark.parametrize(
    ("operation", "other"),
    [
        (HIT, {"beat": 0.4}),  # beats that have nothing to do with the old ones
        (HIT, {"first": 0.14}),  # neither on the beat nor between two
        ({**HIT, "beat": 0.125}, {"beat": 1.0}),  # would be a sixty-fourth
        ({**HIT, "measureIndex": 11}, {"until": 20.0}),  # the song ends before it
        ({"op": "set_bar_drums", "target": {"measureIndex": 3}, "hits": [{"beat": 0.125, "broadVoice": "cowbell"}]}, {"beat": 1.0}),
    ],
)
def test_what_has_no_place_is_reported_and_changes_nothing(document: dict, operation: dict, other: dict) -> None:
    found, report = written(counted(document), [new_operation(operation)], counted(document, **other))
    assert found == [] and len(report["notApplicable"]) == 1
    assert "counted differently" in report["notApplicable"][0]["reason"]


def test_a_short_note_gets_the_nearest_length(document: dict) -> None:
    for length, here in ((0.25, 0.125), (0.125, 0.25)):  # a sixteenth is a thirty-second in half the beats
        note = new_operation({**NOTE, "line": line(document), "beat": 1, "durationBeats": length})
        found, _report = written(counted(document), [note], counted(document, beat=1.0))
        assert found == [(6.5, here, 72)]


def test_a_sixteenth_is_a_thirty_second_in_half_the_beats(document: dict) -> None:
    found, report = written(counted(document), [new_operation({**HIT, "beat": 0.25})], counted(document, beat=1.0))
    assert len(found) == 1 and found[0][0] % 0.25 == 0.125 and report["notApplicable"] == []


def test_an_older_anchor_learns_its_beats_only_where_it_fits(document: dict) -> None:
    old = counted(document)
    hit = anchor_operations(old, [new_operation(HIT)])[0]
    hit["anchor"] = {"barSeconds": hit["anchor"]["barSeconds"]}
    assert anchor_operations(old, [hit])[0]["anchor"]["barBeats"] == 4
    assert anchor_operations(counted(document, first=0.5), [hit])[0]["anchor"] == hit["anchor"]


def test_a_first_bar_cut_off_by_the_recording_keeps_its_beats(document: dict) -> None:
    cut = counted(document, first=-1.0)
    cut["measures"][0]["startSeconds"] = 0.0
    described = RecordedBars(cut).describe(0)
    assert described == {"barEndSeconds": 1.0, "beatSeconds": 0.5, "barBeats": 4}
    found = RecordedBars(counted(document, first=-0.5)).find(described)
    assert found is not None and found.place(3) == (0, 2)


def chorded(document: dict, **other) -> dict:
    """The same recording with an F that PopEx heard throughout."""
    score = counted(document, **other)
    for measure in score["measures"]:
        measure["chordSymbol"], measure["chordChanges"] = "F", []
    return score


def chords_in_time(document: dict) -> list[tuple[float, str | None]]:
    """When the chords change, in seconds."""
    meter, found = document["timing"]["beatsPerMeasure"], []
    for measure in document["measures"]:
        for chord in measure.get("chordChanges") or [{"beat": 0, "symbol": measure["chordSymbol"]}]:
            if not found or found[-1][1] != chord["symbol"]:
                found.append((seconds(document, measure["measureIndex"] * meter + chord["beat"]), chord["symbol"]))
    return found


CHORD = {"op": "set_chord", "target": {"measureIndex": 3}, "symbol": "C"}
TWO = {"op": "set_bar_chords", "target": {"measureIndex": 3}, "chords": [{"beat": 0, "symbol": "C"}, {"beat": 2, "symbol": "G"}]}


@pytest.mark.parametrize("other", [{}, {"first": 0.5}, {"first": 1.0}, {"beat": 0.25}, {"beat": 1.0}, {"meter": 3}, {"meter": 5}, {"short": {1: 3}}])
def test_written_chords_stay_with_their_moment(document: dict, other: dict) -> None:
    for operation, expected in ((CHORD, [(0, "F"), (6.0, "C"), (8.0, "F")]), (TWO, [(0, "F"), (6.0, "C"), (7.0, "G"), (8.0, "F")])):
        stored = anchor_operations(chorded(document), [new_operation(operation)])
        after, report = apply_corrections(chorded(document, **other), stored)
        assert report["notApplicable"] == []
        assert chords_in_time(after)[1:] == expected[1:]
        for measure in after["measures"]:
            symbols = [chord["symbol"] for chord in measure["chordChanges"]]
            assert len(symbols) != 1 and all(a != b for a, b in zip(symbols, symbols[1:]))
            assert (measure["chordSymbol"] is None) == bool(symbols)


def test_a_chord_beside_nothing_fills_its_bar(document: dict) -> None:
    empty = counted(document, first=0.5)
    for measure in empty["measures"]:
        measure["chordChanges"] = []
    stored = anchor_operations(chorded(document), [new_operation(CHORD)])
    after, _report = apply_corrections(empty, stored)
    assert [(measure["measureIndex"], measure["chordSymbol"]) for measure in after["measures"] if measure["chordSymbol"]] == [(2, "C"), (3, "C")]


def test_a_chord_between_two_beats_is_reported(document: dict) -> None:
    stored = anchor_operations(chorded(document), [new_operation(CHORD)])
    other = chorded(document, first=0.25)
    after, report = apply_corrections(other, stored)
    assert len(report["notApplicable"]) == 1 and chords_in_time(after) == chords_in_time(other)


def test_checked_chords_stay_checked_only_in_bars_heard_as_a_whole(document: dict) -> None:
    stored = anchor_operations(chorded(document), [new_operation({"op": "confirm_chords", "target": {"measureIndex": 3}})])
    for other, bars in (({}, [3]), ({"beat": 0.25}, [6, 7]), ({"beat": 1.0}, []), ({"first": 0.5}, [])):
        _after, report = apply_corrections(chorded(document, **other), stored)
        assert report["checkedBars"] == bars and len(report["notApplicable"]) == (not bars)


@pytest.mark.parametrize(
    ("other", "bar"), [({"first": 0.5}, 3), ({"first": -0.5}, 3), ({"beat": 0.25}, 6), ({"first": 1.0}, None), ({"beat": 1.0}, None)]
)
def test_sections_start_at_the_bar_line_that_moved(document: dict, other: dict, bar: int | None) -> None:
    prediction = RecordedBars(counted(document)).describe(3)
    assert RecordedBars(counted(document, **other)).nearest(prediction) == bar
