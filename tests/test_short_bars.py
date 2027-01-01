"""One bar of two beats inside a song in 4/4 (Cycle 113)."""

from __future__ import annotations

import copy
import json
import os
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db
from app.audio_chords import audio_chords_file_name
from app.beat_grid import build_beat_grid
from app.main import _with_short_bar, create_app
from app.score_api import chord_grid_is_current, chord_grid_version
from app.score_artifacts import ScoreArtifactValidationError, load_score_artifact, validate_score_artifact
from app.score_construction import (
    ScoreConstructionError,
    build_score_document,
    score_to_midi_bytes,
    score_to_musicxml_text,
)
from app.score_corrections import apply_corrections
from app.score_pipeline import _map_harmony
from app.score_sources import (
    encode_short_bars_request,
    score_source_fingerprint,
    stored_short_bars_request,
    validate_short_bars_request,
)
from app.short_bars import beats_between, measure_beats, position_after, settled, short_bars
from test_audio_chords_pipeline import write_analysis_audio
from test_frontend_score import DETAIL, SUMMARY, _run_node
from test_harmony_api import create_job, make_settings

BEAT = 0.5
FIRST = 0.1
CHORDS = ((48, 52, 55), (57, 60, 64), (53, 57, 60), (55, 59, 62))
# Eight bars of four beats, one of two, then seven more of four.
LENGTHS = [4] * 8 + [2] + [4] * 7
STARTS = [sum(LENGTHS[:index]) for index in range(len(LENGTHS) + 1)]


def at(beat: float) -> float:
    """The moment of a counted beat: no beat is missing in the recording."""
    return FIRST + beat * BEAT


def song_notes():
    """A chord on every bar and its root an octave below: ``(start, end, midi, weight)``."""
    notes = []
    for bar, (start, length) in enumerate(zip(STARTS, LENGTHS)):
        chord = CHORDS[bar % 4]
        notes += [(at(start), at(start + length * 0.95), midi, 0.8) for midi in (*chord, chord[0] - 12)]
    return notes


def song_drums():
    hits = []
    for start, length in zip(STARTS, LENGTHS):
        hits += [(at(start + beat), "low" if beat % 2 == 0 else "mid") for beat in range(length)]
    return hits


def grid_of(**choices):
    grid = build_beat_grid(
        [at(index) for index in range(STARTS[-1])],
        meter=4,
        end_seconds=at(STARTS[-1]),
        drum_hits=song_drums(),
        notes=song_notes(),
        **choices,
    )
    assert grid is not None
    return grid


MARK = [(at(STARTS[8]), 2)]


def bar_starts(grid, bars: int = 16) -> list[float]:
    return [round((grid.seconds_at(bar * 4) - FIRST) / BEAT, 3) for bar in range(bars)]


def note(number: int, start: float, end: float, midi: int, **extra):
    return {
        "id": f"n{number}", "startSeconds": at(start), "endSeconds": at(end), "midiNote": midi,
        "confidence": 0.9, "sourceKind": "vocals", **extra,
    }


def hit(number: int, beat: float, voice: str):
    return {
        "eventId": f"h{number}", "hitIndex": 0, "sourceKind": "drums", "rawKind": voice, "broadVoice": voice,
        "resolved": True, "timeSeconds": at(beat), "strength": 0.7, "confidence": 0.9, "interpretationPlacement": "placed",
    }


def document_of(events, hits=None):
    return build_score_document(events, tempo_bpm=120, beat_grid=grid_of(short_bars=MARK), percussion_hits=hits)


# -- counting ---------------------------------------------------------------


def test_missing_beats_are_never_counted() -> None:
    short = short_bars([{}, {"beats": 2}, {}], 4)
    assert short == {1: 2}
    # Bar 2 has beats 4 and 5; positions 6 and 7 do not exist.
    assert [settled(position, 4, short) for position in (5.75, 6.0, 7.5, 8.0)] == [5.75, 8.0, 8.0, 8.0]
    assert beats_between(4.0, 8.0, 4, short) == 2.0 and beats_between(5.0, 9.0, 4, short) == 2.0
    assert beats_between(0.0, 12.0, 4, short) == 10.0 and beats_between(8.0, 9.5, 4, short) == 1.5
    assert position_after(5.0, 1.0, 4, short) == 8.0 and position_after(3.0, 4.0, 4, short) == 9.0
    assert position_after(4.0, 1.5, 4, short) == 5.5 and position_after(8.0, 2.0, 4, short) == 10.0
    for start in (0.0, 3.5, 4.25, 5.75, 8.0):
        for length in (0.25, 1.0, 2.5, 6.0):
            assert beats_between(start, position_after(start, length, 4, short), 4, short) == length


@pytest.mark.parametrize("beats", [0, 4, 5, -1, 2.0, "2", True])
def test_a_short_bar_has_fewer_beats_and_at_least_one(beats) -> None:
    with pytest.raises(ValueError):
        measure_beats({"beats": beats}, 4)


# -- the grid ---------------------------------------------------------------


def test_a_marked_bar_puts_every_bar_line_right() -> None:
    assert bar_starts(grid_of()) != STARTS[:16]  # one side of the short bar is wrong without it
    grid = grid_of(short_bars=MARK)
    assert bar_starts(grid) == STARTS[:16]
    assert grid.short == {8: 2}


@pytest.mark.parametrize("later", [0, 1, 2, 3])
def test_marks_go_along_when_all_bar_lines_move_later(later: int) -> None:
    grid = grid_of(short_bars=MARK, bar_line_seconds=at(STARTS[12] + later))
    assert set(bar_starts(grid)[1:]) <= {start + later for start in STARTS}
    [bar] = grid.short
    assert (grid.seconds_at(bar * 4) - FIRST) / BEAT == pytest.approx(STARTS[8] + later, abs=0.01)


def test_the_first_mark_says_where_bars_start() -> None:
    """Whatever the drums and chords suggest, the bars on the right side stay."""
    grid = grid_of(short_bars=[(at(7), 2), (at(25), 2)])
    assert bar_starts(grid, 8) == [-1, 3, 7, 9, 13, 17, 21, 25] and grid.bar_phase_source == "musician"


@pytest.mark.parametrize("bar", [2, 7, 9, 14])
def test_a_moved_bar_line_counts_past_the_short_bar(bar: int) -> None:
    """The musician may point at beat 1 on either side of the short bar."""
    grid = grid_of(short_bars=MARK, bar_line_seconds=at(STARTS[bar]))
    assert bar_starts(grid) == STARTS[:16] and grid.bar_phase_source == "musician"


@pytest.mark.parametrize("beats", [1, 2, 3])
def test_a_bar_of_any_shorter_length(beats: int) -> None:
    grid = grid_of(short_bars=[(at(8), beats)], bar_line_seconds=at(0))
    assert bar_starts(grid, 5) == [0, 4, 8, 8 + beats, 12 + beats]


def test_several_short_bars_and_marks_that_mean_nothing() -> None:
    grid = grid_of(short_bars=[(at(18), 2), (at(8), 2), (at(8.2), 2), (at(4000), 2), (at(4), 4), (at(4), 0)], bar_line_seconds=at(0))
    assert bar_starts(grid, 7) == [0, 4, 8, 10, 14, 18, 20]
    # Beats that are really there: every tracked beat once, with its place in the bar.
    times, places = grid.real_beats()
    assert times[:14] == pytest.approx([at(index) for index in range(14)], abs=1e-6)
    assert places[:12] == [0, 1, 2, 3, 0, 1, 2, 3, 0, 1, 0, 1]


def test_times_and_positions_agree_around_the_short_bar() -> None:
    grid = grid_of(short_bars=MARK)
    for beat in (30.0, 31.5, 32.0, 32.25, 33.75, 34.0, 35.5):
        assert grid.seconds_at(grid.beat_at(at(beat))) == pytest.approx(at(beat), abs=1e-5)
    assert grid.beat_at(at(33.5)) == pytest.approx(33.5, abs=1e-4)  # inside the short bar
    assert grid.beat_at(at(34)) == pytest.approx(36.0, abs=1e-4)  # the bar line after it


# -- the score and its files --------------------------------------------------


def test_notes_and_drums_never_land_on_a_missing_beat() -> None:
    late = 0.06  # played just before the bar line after the short bar
    document = document_of(
        [note(1, 32, 33, 60), note(2, 33, 34, 62), note(3, 34 - late, 36, 64)],
        [hit(1, 32, "low_drum"), hit(2, 33, "mid_drum"), hit(3, 34 - late, "low_drum")],
    )
    bar, following = document["measures"][8], document["measures"][9]
    assert bar["beats"] == 2 and [item for item in document["measures"] if "beats" in item] == [bar]
    assert bar["endSeconds"] - bar["startSeconds"] == pytest.approx(1.0, abs=1e-3)
    assert [item["quantizedBeat"] for item in bar["notes"]] == [32.0, 33.0]
    assert [item["quantizedDurationBeats"] for item in bar["notes"]] == [1.0, 1.0]
    assert [item["quantizedBeat"] for item in following["notes"]] == [36.0]
    assert following["notes"][0]["quantizationShiftSeconds"] == pytest.approx(late * BEAT, abs=1e-3)
    assert [item["quantizedBeat"] for item in following["percussionHits"]] == [36.0]


def time_signatures(xml: str) -> list[list[tuple[str, str]]]:
    return [
        [(measure.get("number"), measure.findtext("attributes/time/beats"))
         for measure in part.findall("measure") if measure.find("attributes/time") is not None]
        for part in ET.fromstring(xml).findall("part")
    ]


def measure_length(measure: ET.Element) -> int:
    position = longest = 0
    for child in measure:
        length = int(child.findtext("duration") or 0)
        if child.tag == "backup":
            position -= length
        elif child.tag in ("note", "forward") and child.find("chord") is None:
            position += length
        longest = max(longest, position)
    return longest


def held_document():
    events = [note(index, start, start + 1, 60) for index, start in enumerate((0, 28, 40))]
    events += [note(10, 31, 36, 67, sourceKind="bass"), note(11, 33, 34, 64)]
    hits = [hit(index, beat, "low_drum") for index, beat in enumerate((0, 32, 34, 38))]
    return document_of(events, hits)


def test_musicxml_changes_the_time_signature_for_one_bar() -> None:
    document = held_document()
    xml = score_to_musicxml_text(document)
    parts = time_signatures(xml)
    assert len(parts) >= 2 and all(part == [("1", "4"), ("9", "2"), ("10", "4")] for part in parts)
    divisions = document["divisions"]
    for part in ET.fromstring(xml).findall("part"):
        lengths = [measure_length(measure) for measure in part.findall("measure")]
        assert lengths == [4 * divisions] * 8 + [2 * divisions] + [4 * divisions] * (len(lengths) - 9)


def test_a_held_note_is_tied_through_the_short_bar() -> None:
    document = held_document()
    [held] = [item for measure in document["measures"] for item in measure["notes"] if item["midiNote"] == 67]
    assert (held["quantizedBeat"], held["quantizedDurationBeats"]) == (31.0, 5.0)
    pieces = [
        (int(measure.get("number")), int(item.findtext("duration")) / document["divisions"])
        for measure in ET.fromstring(score_to_musicxml_text(document)).iter("measure")
        for item in measure.findall("note") if item.findtext("pitch/step") == "G"
    ]
    assert pieces == [(8, 1.0), (9, 2.0), (10, 2.0)]


def midi_events(payload: bytes):
    """``(track, tick, status, data)`` for every event but the names."""
    offset, track = 14, 0
    while offset < len(payload):
        size = struct.unpack(">I", payload[offset + 4 : offset + 8])[0]
        data, cursor, tick = payload[offset + 8 : offset + 8 + size], 0, 0

        def number():
            nonlocal cursor
            value = 0
            while True:
                byte = data[cursor]
                cursor += 1
                value = value << 7 | byte & 0x7F
                if byte < 0x80:
                    return value

        while cursor < len(data):
            tick += number()
            status = data[cursor]
            if status == 0xFF:
                kind = data[cursor + 1]
                cursor += 2
                length = number()
                yield track, tick, kind, data[cursor : cursor + length]
                cursor += length
            else:
                length = 1 if status & 0xF0 == 0xC0 else 2
                yield track, tick, status, data[cursor + 1 : cursor + 1 + length]
                cursor += 1 + length
        offset, track = offset + 8 + size, track + 1


def test_midi_plays_no_missing_beats() -> None:
    document = held_document()
    events = list(midi_events(score_to_midi_bytes(document)))
    quarter = document["divisions"]
    assert [(tick / quarter, data[0]) for _track, tick, kind, data in events if kind == 0x58] == [(0, 4), (32, 2), (34, 4)]
    starts = {(data[0], tick / quarter) for _track, tick, status, data in events if status & 0xF0 == 0x90}
    assert {(60, 0.0), (60, 28.0), (60, 40.0), (67, 31.0), (64, 33.0)} <= starts
    assert (67, 36.0) in {(data[0], tick / quarter) for _track, tick, status, data in events if status & 0xF0 == 0x80}
    assert {tick / quarter for _track, tick, kind, _data in events if kind == 0x2F} == {document["measureCount"] * 4 - 2}


@pytest.mark.parametrize("beats", [0, 4, "2"])
def test_a_bar_length_that_cannot_be_is_refused(beats) -> None:
    document = held_document()
    document["measures"][8]["beats"] = beats
    for export in (score_to_midi_bytes, score_to_musicxml_text):
        with pytest.raises(ScoreConstructionError):
            export(document)


def test_a_note_on_a_missing_beat_is_refused() -> None:
    document = held_document()
    document["measures"][8]["notes"][0].update(quantizedBeat=34.0, quantizedEndBeat=37.0)
    for export in (score_to_midi_bytes, score_to_musicxml_text):
        with pytest.raises(ScoreConstructionError, match="timing is inconsistent"):
            export(document)


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
def test_a_short_bar_validates_against_musicxml_schema() -> None:
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    assert schema.validate(etree.fromstring(score_to_musicxml_text(held_document()).encode("utf-8"))), schema.error_log


def test_chords_fill_the_beats_a_short_bar_has() -> None:
    measures = [
        {"measureIndex": 0, "startSeconds": 0.0, "endSeconds": 2.0},
        {"measureIndex": 1, "startSeconds": 2.0, "endSeconds": 3.0, "beats": 2},
        {"measureIndex": 2, "startSeconds": 3.0, "endSeconds": 5.0},
    ]

    def segment(name, start, end, root):
        return {"id": name, "rawStartSeconds": start, "rawEndSeconds": end, "unresolved": False,
                "primaryCandidate": {"symbol": root, "confidence": 0.9}}

    _map_harmony(
        measures, [segment("a", 0.0, 2.5, "C"), segment("b", 2.5, 3.0, "G"), segment("c", 3.0, 5.0, "F")],
        seconds_per_beat=0.5, beats_per_measure=4,
    )
    assert [measure["chordSymbol"] for measure in measures] == ["C", None, "F"]
    assert measures[1]["chordChanges"] == [{"beat": 0.0, "symbol": "C"}, {"beat": 1.0, "symbol": "G"}]
    assert [(item["startBeat"], item["endBeat"]) for item in measures[1]["harmony"]] == [(0.0, 1.0), (1.0, 2.0)]


# -- the choice -----------------------------------------------------------------


def test_the_choice_is_a_list_of_moments() -> None:
    whole = {"seconds": 1.0, "beats": 2}
    assert validate_short_bars_request(None) is None
    assert validate_short_bars_request({"bars": [], "barLine": None}) == {"bars": [], "barLine": None}  # every bar is whole
    assert validate_short_bars_request({"bars": [{"seconds": 9, "beats": 2}, {"seconds": 1.23456, "beats": 3}], "barLine": None}) == {
        "bars": [{"seconds": 1.235, "beats": 3}, {"seconds": 9.0, "beats": 2}], "barLine": None,
    }
    for bad in ("x", [whole] * 65, [1], [{"seconds": 1.0}], [{**whole, "beats": 0}], [{**whole, "beats": 12}],
                [{**whole, "beats": True}], [{**whole, "seconds": None}], [{**whole, "seconds": -1}], [whole, whole]):
        with pytest.raises(ValueError):
            validate_short_bars_request({"bars": bad, "barLine": None})
    for bad in ([whole], {"bars": [whole]}, {"bars": [whole], "barLine": "1"}, {"bars": [whole], "barLine": -1}):
        with pytest.raises(ValueError):
            validate_short_bars_request(bad)
    request = {"bars": [whole], "barLine": 1.0}
    assert stored_short_bars_request({"score_short_bars_request": encode_short_bars_request(request)}) == request
    for unreadable in (None, 3, "{", "[1]"):
        assert stored_short_bars_request({"score_short_bars_request": unreadable}) is None


def test_the_chord_grid_version_carries_the_short_bars() -> None:
    one, other = ({"bars": [{"seconds": 16.1, "beats": beats}], "barLine": 16.1} for beats in (2, 3))
    named = chord_grid_version(None, None, None, one)
    assert named.startswith("beat-grid-v36+s") and named != chord_grid_version(None, None, None, other)
    assert chord_grid_is_current(named, None, None, None, one)
    assert not chord_grid_is_current(named, None) and not chord_grid_is_current("beat-grid-v36", None, None, None, one)


def _screen(starts, meter=4):
    """The bars of a score on screen, starting at counted beats."""
    return {"timing": {"beatsPerMeasure": meter},
            "measures": [{"startSeconds": at(a), "endSeconds": at(b)} for a, b in zip(starts, starts[1:])]}


def test_the_side_the_musician_calls_right_stays() -> None:
    # Counted from the start, bars are right up to bar 9 and half a bar off afterwards.
    none = {"bars": [], "barLine": None}
    document = _screen(range(0, 62, 4))
    request = _with_short_bar(none, document, 8, 2, "before")
    assert request == {"bars": [{"seconds": round(at(32), 3), "beats": 2}], "barLine": round(at(32), 3)}
    # Counted from the end, they are half a bar off up to bar 9 and right from bar 10.
    document = _screen(range(-2, 60, 4))
    assert _with_short_bar(none, document, 8, 2, "after") == request
    grid = grid_of(short_bars=[(at(32), 2)], bar_line_seconds=request["barLine"])
    assert bar_starts(grid) == STARTS[:16]
    # Said again with other beats, it replaces the first mark; another bar is added.
    again = _with_short_bar(request, document, 8, 3, "after")
    assert [item["beats"] for item in again["bars"]] == [3]
    assert len(_with_short_bar(request, document, 3, 2, "before")["bars"]) == 2


def _document(settings, job_id):
    record = db.get_job(settings.database_path, job_id)
    return record, load_score_artifact(job_id, settings, artifact_file_name=record["score_artifact_file_name"])


def _draft(client, job_id):
    assert client.post(f"/api/jobs/{job_id}/draft").status_code == 202
    return client.get(f"/api/jobs/{job_id}").json()


def _drafted(client, job_id):
    client.put(f"/api/jobs/{job_id}/score/tempo", json={"tempo": 120})
    client.put(f"/api/jobs/{job_id}/score/meter", json={"meter": "4/4"})
    return _draft(client, job_id)


def test_marking_a_short_bar_redrafts_bars_and_chords(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        url = f"/api/jobs/{job_id}/score/short-bars"
        assert client.get(url).json() == {"set": False, "bars": [], "beats": [], "settingsUrl": url}
        assert client.post(url, json={"measureIndex": 0, "beats": 2, "right": "before"}).status_code == 404  # nothing drafted yet
        job = _draft(client, job_id)
        refused = client.post(url, json={"measureIndex": 1, "beats": 2, "right": "before"})
        assert refused.status_code == 409 and "Set the tempo" in refused.json()["detail"]

        job = _drafted(client, job_id)
        assert job["score"]["shortBarChoice"] == {"set": False, "bars": [], "beats": [1, 1.5, 2, 2.5, 3, 3.5], "settingsUrl": url}
        _record, before = _document(settings, job_id)
        start = before["measures"][1]["startSeconds"]
        saved = client.post(url, json={"measureIndex": 1, "beats": 3, "right": "before"}).json()
        saved = client.post(url, json={"measureIndex": 1, "beats": 2, "right": "before"}).json()  # said again: replaced
        assert saved["bars"] == [{"seconds": round(start, 3), "beats": 2}]
        assert client.get(f"/api/jobs/{job_id}").json()["score"]["stale"] is True

        job = _draft(client, job_id)
        steps = {step["key"]: step["outcome"] for step in job["draft"]["progress"]["steps"]}
        assert steps["harmonize"] == "ran"
        record, after = _document(settings, job_id)
        validate_score_artifact(after)
        [bar] = [measure for measure in after["measures"] if "beats" in measure]
        assert bar["measureIndex"] == 1 and bar["beats"] == 2 and bar["startSeconds"] == pytest.approx(start, abs=0.05)
        assert bar["endSeconds"] - bar["startSeconds"] == pytest.approx(1.0, abs=0.05)
        assert after["sources"]["shortBars"] == {"bars": saved["bars"], "barLine": round(start, 3)}
        assert "Bars are counted from the shorter bar you marked: bar 2 has 2 beats." in after["warnings"]
        heard = json.loads(
            (settings.exports_dir / job_id / audio_chords_file_name(record["harmonized_at"])).read_text(encoding="utf-8")
        )
        assert "+s" in heard["gridVersion"]
        assert client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml").text.count("<beats>2</beats>") >= 1

        # Moving all bar lines takes the marked bar along.
        client.put(f"/api/jobs/{job_id}/score/bar-lines", json={"moveBeats": 1})
        _draft(client, job_id)
        [moved] = [measure for measure in _document(settings, job_id)[1]["measures"] if "beats" in measure]
        assert moved["startSeconds"] == pytest.approx(start + 0.5, abs=0.05)
        client.put(f"/api/jobs/{job_id}/score/bar-lines", json={"moveBeats": None})

        assert client.delete(f"{url}/1").status_code == 404
        assert client.delete(f"{url}/0").json()["bars"] == []
        _draft(client, job_id)
        assert _document(settings, job_id)[1]["measures"][1]["endSeconds"] == before["measures"][1]["endSeconds"]


def test_bars_that_cannot_be_shortened_are_refused(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        url = f"/api/jobs/{job_id}/score/short-bars"
        _drafted(client, job_id)
        for bad in ({"measureIndex": 0, "beats": 2, "right": "before"}, {"measureIndex": 1, "beats": 4, "right": "before"}, {"measureIndex": 1, "beats": 0, "right": "before"}, {"measureIndex": 5000, "beats": 2, "right": "before"},
                    {"measureIndex": -1, "beats": 2, "right": "before"}, {"measureIndex": "1", "beats": 2, "right": "before"}, {"beats": 2, "right": "before"}, {"measureIndex": 1, "beats": 2}, {"measureIndex": 1, "beats": 2, "right": "both"}, {}):
            assert client.post(url, json=bad).status_code == 422
        assert client.get(f"/api/jobs/{'0' * 32}/score/short-bars").status_code == 404
        assert client.delete(f"/api/jobs/{'0' * 32}/score/short-bars/0").status_code == 404
        db.update_job(settings.database_path, job_id, score_time_signature="6/8")
        assert client.get(url).json()["beats"] == []
        assert client.post(url, json={"measureIndex": 0, "beats": 2, "right": "before"}).status_code == 422
        db.update_job(settings.database_path, job_id, score_time_signature="4/4", score_status="processing")
        # A build in progress keeps its settings.
        assert db.set_score_short_bars_request(settings.database_path, job_id, "[]") == "busy"


def _saved_with_short_bar(tmp_path: Path):
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        _drafted(client, job_id)
        client.post(f"/api/jobs/{job_id}/score/short-bars", json={"measureIndex": 1, "beats": 2, "right": "before"})
        _draft(client, job_id)
    return _document(settings, job_id)[1]


def test_saved_scores_accept_short_bars_from_schema_23(tmp_path: Path) -> None:
    document = _saved_with_short_bar(tmp_path)
    bar = next(index for index, measure in enumerate(document["measures"]) if "beats" in measure)
    validate_score_artifact(document)
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact({**document, "schemaVersion": 22})

    def tampered(change):
        copied = copy.deepcopy(document)
        change(copied)
        copied["sourceFingerprint"] = score_source_fingerprint(copied["sources"])
        with pytest.raises(ScoreArtifactValidationError):
            validate_score_artifact(copied)

    for beats in (0, 4, "2", None):
        tampered(lambda doc: doc["measures"][bar].update(beats=beats))
    for bars in ([], None, {"bars": [{"seconds": 1.0, "beats": 0}], "barLine": None}):
        tampered(lambda doc: doc["sources"].update(shortBars=bars))


def test_corrections_count_the_beats_that_are_there(tmp_path: Path) -> None:
    document = _saved_with_short_bar(tmp_path)
    bar = next(index for index, measure in enumerate(document["measures"]) if "beats" in measure)
    line = document["rhythmGrids"][0]["sourceKind"]

    def add(number, bar, beat, length):
        return {"id": f"{number:032x}", "op": "add_note", "measureIndex": bar, "beat": beat, "durationBeats": length,
                "midiNote": 72, "line": line, "createdAt": "2026-01-01T00:00:00+00:00"}

    corrected, report = apply_corrections(document, [add(1, bar, 1.0, 2.0), add(2, bar, 2.0, 1.0)])
    added = [item for measure in corrected["measures"] for item in measure["notes"] if item.get("added")]
    # Two beats from the last beat of the short bar reach beat 2 of the next bar.
    assert [(item["quantizedBeat"], item["quantizedEndBeat"], item["quantizedDurationBeats"]) for item in added] == [
        (4.0 * bar + 1, 4.0 * bar + 5, 2.0)
    ]
    assert len(report["notApplicable"]) == 1  # there is no beat 3 in that bar


# -- the page -------------------------------------------------------------------


def test_the_control_adds_lists_and_removes_short_bars() -> None:
    choice = {"set": True, "bars": [{"seconds": 2.0, "beats": 2}], "beats": [1, 2, 3], "settingsUrl": "/api/jobs/done/score/short-bars"}
    timed = {**DETAIL, "measures": [{**item, "startSeconds": 2.0 * index} for index, item in enumerate(DETAIL["measures"] * 2)]}
    result = _run_node(
        f"""
t.setDetail("done", {json.dumps(timed)});
const show=choice=>t.renderScore({{id:"done",score:{{...{json.dumps(SUMMARY)}, shortBarChoice:choice}}}});
const one=show({json.dumps(choice)}), sent=[], fields={{".short-bar-number":{{value:"3",focus(){{}}}},".short-bar-beats":{{value:"2"}},".short-bar-right":{{value:"after"}}}},
  group={{querySelector:selector=>fields[selector]}},
  button=(action,index)=>({{dataset:{{action,index,jobId:"done",settingsUrl:"/api/jobs/done/score/short-bars"}},
    closest(selector){{return selector==="button[data-action]"?this:selector===".short-bar-choice"?group:null}}}});
t.setFetch(async(url,options)=>{{if(options?.method&&options.method!=="GET")sent.push([options.method,url,options.body??null]);return {{ok:true,status:200,json:async()=>[]}}}});
const click=t.getListener("#jobs","click");
await click({{target:button("add-short-bar")}});
await click({{target:button("remove-short-bar","0")}});
fields[".short-bar-number"].value="";
await click({{target:button("add-short-bar")}});
t.setDetail("done", {{...{json.dumps(timed)},measures:{json.dumps(timed)}.measures.map((item,index)=>({{...item,startSeconds:index*2.4}}))}});const between=show({json.dumps({**choice, "bars": [{"seconds": 3.7, "beats": 2}]})});
console.log(JSON.stringify({{one,between,none:show({json.dumps({**choice, "bars": []})}),
  off:show({json.dumps({**choice, "set": False, "bars": [], "beats": []})}),sent}}));
"""
    )
    assert "Bar 2 at 0:02 has <strong>2 beats</strong>" in result["one"] and 'data-action="remove-short-bar"' in result["one"]
    # Until the song is drafted again a shorter bar may start inside a bar on screen, nearer to the next one.
    assert "Bar 2 at 0:04 has <strong>2 beats</strong>" in result["between"]
    assert '<option value="2" selected>2 beats</option>' in result["none"] and "remove-short-bar" not in result["none"]
    assert "short-bar-choice" not in result["off"]
    assert result["sent"] == [
        ["POST", "/api/jobs/done/score/short-bars", '{"measureIndex":2,"beats":2,"right":"after"}'],
        ["DELETE", "/api/jobs/done/score/short-bars/0", None],
    ]


def test_the_table_and_piano_roll_show_the_short_bar() -> None:
    def measure(index, start, end, beat, **extra):
        return {"measureIndex": index, "startSeconds": start, "endSeconds": end, "chordSymbol": "C", "chordChanges": [], "harmony": [],
                "percussionHits": [], "notes": [{"id": f"n{index}", "midiNote": 60, "noteName": "C4", "quantizedBeat": beat,
                "quantizedEndBeat": beat + 1, "quantizedDurationBeats": 1, "confidence": 0.9, "sourceKind": "vocals", "partId": None, "tab": None}], **extra}

    detail = {**DETAIL, "timing": {**DETAIL["timing"], "beatsPerMeasure": 4},
              "measures": [measure(0, 0, 2, 0), measure(1, 2, 3, 5, beats=2), measure(2, 3, 5, 8)]}
    result = _run_node(
        f"""
t.setDetail("done", {json.dumps(detail)});
console.log(JSON.stringify({{html:t.renderScore({{id:"done",score:{json.dumps(SUMMARY)}}})}}));
"""
    )["html"]
    assert '2<span class="short-bar-mark">2 beats</span>' in result
    assert 'data-bar-starts="0,4,6,10"' in result
