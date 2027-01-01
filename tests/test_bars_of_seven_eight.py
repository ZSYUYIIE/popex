"""A bar that ends in the middle of a beat, such as one of 7/8 among bars of 4/4."""

from __future__ import annotations

import json
import os
import xml.etree.ElementTree as ET
from itertools import accumulate

import pytest
from fastapi.testclient import TestClient

from app.beat_grid import build_beat_grid
from app.main import _with_short_bar, create_app
from app.score_artifacts import validate_score_artifact
from app.score_construction import build_score_document, score_to_midi_bytes, score_to_musicxml_text
from app.score_corrections import apply_corrections
from app.score_sources import validate_short_bars_request
from app.short_bars import bar_lengths, beats_between, in_half_beat, measure_beats, position_after, settled, signature_of
from test_audio_chords_pipeline import write_analysis_audio
from test_frontend_score import DETAIL, SUMMARY, _run_node
from test_harmony_api import create_job, make_settings
from test_short_bars import _document, _draft, _drafted, at, hit, measure_length, midi_events, note

LENGTHS = [4] * 8 + [3.5] + [4] * 7
STARTS = list(accumulate(LENGTHS, initial=0))


def grid_of(beats, lengths=LENGTHS, meter=4, **choices):
    starts = list(accumulate(lengths, initial=0))
    grid = build_beat_grid([at(beat) for beat in beats], meter=meter, end_seconds=at(starts[-1]), **choices)
    assert grid is not None
    return grid


def followed(lengths=LENGTHS):
    """The beats a listener taps: every whole beat of each bar, and beat 1 after the half."""
    starts = list(accumulate(lengths, initial=0))
    return [start + beat for start, length in zip(starts, lengths) for beat in range(int(-(-length // 1)))]


def bar_starts(grid, bars=16):
    return [round((grid.seconds_at(bar * grid.meter) - at(0)) / 0.5, 2) for bar in range(bars)]


MARK = [(at(32), 3.5)]


def song(events=(), hits=None):
    return build_score_document(
        [note(1, 0, 1, 60), *events, note(99, 60, 61, 60)], tempo_bpm=120, percussion_hits=hits,
        beat_grid=grid_of(range(64), short_bars=MARK, bar_line_seconds=at(0)),
    )


def test_the_half_beat_is_counted() -> None:
    short = {1: 3.5}
    assert bar_lengths(4) == [1, 1.5, 2, 2.5, 3, 3.5] and bar_lengths(3) == [1, 1.5, 2, 2.5]
    assert (signature_of(3.5), signature_of(1.5), signature_of(2)) == ((7, 8), (3, 8), (2, 4))
    assert [settled(position, 4, short) for position in (7.25, 7.5, 7.75)] == [7.25, 8.0, 8.0]
    assert beats_between(4, 8, 4, short) == 3.5 and position_after(7, 1, 4, short) == 8.5
    assert [in_half_beat(position, 4, short) for position in (6.9, 7, 7.3, 8, 3.5)] == [False, True, True, False, False]
    for bad in (3.25, 0.5, 4.5, 2.0, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            measure_beats({"beats": bad}, 4)
        with pytest.raises(ValueError):
            validate_short_bars_request({"bars": [{"seconds": 1, "beats": bad if bad != 4.5 else 11.5}], "barLine": None})


@pytest.mark.parametrize("beats", [range(64), followed()], ids=["steady", "followed"])
@pytest.mark.parametrize("line", [0, 8, 9, 14])
def test_every_bar_line_is_right_on_both_sides(beats, line) -> None:
    exact = beats is not None and not isinstance(beats, range)
    grid = grid_of(beats, short_bars=MARK, bar_line_seconds=at(STARTS[line]), exact=exact)
    assert grid.short == {8: 3.5} and bar_starts(grid) == STARTS[:16]
    for beat in (30.5, 34.0, 34.75, 35.25, 35.5, 36.25, 40.0):
        assert grid.seconds_at(grid.beat_at(at(beat))) == pytest.approx(at(beat), abs=1e-4)
    assert grid.beat_at(at(35.25)) == pytest.approx(35.25, abs=1e-3)
    assert grid.beat_at(at(35.5) + 1e-6) == pytest.approx(36.0, abs=1e-3)


def test_a_long_last_beat_holds_the_half() -> None:
    beats = [beat for beat in followed() if beat != 35]
    grid = grid_of(beats, short_bars=MARK, bar_line_seconds=at(0), exact=True)
    assert bar_starts(grid) == STARTS[:16] and grid.seconds_at(35) == pytest.approx(at(35), abs=1e-3)


@pytest.mark.parametrize("line", [0, 8, 9, 14])
def test_tracked_beats_that_slide_to_the_new_place(line) -> None:
    # A tracker that smooths its beats loses the half over several beats, not at the bar line.
    slid = [beat - 0.5 * min(1.0, max(0.0, (beat - 32) / 8)) for beat in range(65)]
    grid = grid_of(slid, short_bars=MARK, bar_line_seconds=at(STARTS[line]), exact=True)
    assert grid.short == {8: 3.5} and bar_starts(grid) == pytest.approx(STARTS[:16], abs=0.1)
    assert grid.seconds_at(37) == pytest.approx(at(36.5), abs=0.05)


@pytest.mark.parametrize("line", [0, 4, 5, 9, 13])
@pytest.mark.parametrize("tapped", [False, True])
def test_several_bars_of_seven_eight_and_one_of_two(line, tapped) -> None:
    lengths = [4, 4, 4, 3.5, 4, 3.5, 4, 4, 2, 4, 2.5, 4, 4, 4, 4]
    starts = list(accumulate(lengths, initial=0))
    marks = [(at(start), length) for start, length in zip(starts, lengths) if length != 4]
    beats = followed(lengths) if tapped else range(int(starts[-1]) + 1)
    grid = grid_of(beats, lengths, short_bars=marks, bar_line_seconds=at(starts[line]), exact=tapped)
    assert bar_starts(grid, 15) == starts[:15]


def test_a_bar_of_five_eight_in_three_four() -> None:
    lengths = [3] * 6 + [2.5] + [3] * 6
    starts = list(accumulate(lengths, initial=0))
    grid = grid_of(range(38), lengths, meter=3, short_bars=[(at(18), 2.5)], bar_line_seconds=at(0))
    assert bar_starts(grid, 13) == starts[:13]


@pytest.mark.parametrize("line", [0, 9])
def test_the_side_called_right_stays(line) -> None:
    shown = {"timing": {"beatsPerMeasure": 4}, "measures": [
        {"startSeconds": at(start), "endSeconds": at(start + 4)} for start in range(0, 60, 4)]}
    if line:  # counted from the end of the song, where the bars start half a beat off
        shown["measures"] = [{"startSeconds": at(start - 0.5), "endSeconds": at(start + 3.5)} for start in range(0, 60, 4)]
    request = _with_short_bar({"bars": [], "barLine": None}, shown, 8, 3.5, "after" if line else "before")
    assert request["bars"] == [{"seconds": round(at(32), 3), "beats": 3.5}]
    grid = grid_of(range(64), short_bars=[(item["seconds"], item["beats"]) for item in request["bars"]], bar_line_seconds=request["barLine"])
    assert bar_starts(grid) == STARTS[:16]


def _score():
    events = [note(2, 32, 33, 62), note(3, 35, 35.5, 64), note(4, 35.5, 36.5, 65), note(5, 34, 37.5, 48, sourceKind="bass")]
    return song(events, [hit(index, beat, "low_drum") for index, beat in enumerate((0, 32, 33, 34, 35, 35.5, 36.5))])


def test_the_files_say_seven_eight_for_one_bar() -> None:
    document = _score()
    assert document["measures"][8]["beats"] == 3.5
    places = {item["midiNote"]: (item["quantizedBeat"], item["quantizedDurationBeats"]) for bar in document["measures"] for item in bar["notes"]}
    assert (places[64], places[65], places[48]) == ((35.0, 0.5), (36.0, 1.0), (34.0, 3.5))
    root = ET.fromstring(score_to_musicxml_text(document))
    for part in root.findall("part"):
        signs = [(bar.get("number"), bar.findtext("attributes/time/beats"), bar.findtext("attributes/time/beat-type"))
                 for bar in part.findall("measure") if bar.find("attributes/time") is not None]
        assert signs == [("1", "4", "4"), ("9", "7", "8"), ("10", "4", "4")]
        assert [measure_length(bar) for bar in part.findall("measure")][7:10] == [1920, 1680, 1920]
        assert all(item.find("type") is not None or item.find("rest[@measure]") is not None for item in part.iter("note"))
    events = list(midi_events(score_to_midi_bytes(document)))
    assert [(tick / 480, data[0], data[1]) for _track, tick, kind, data in events if kind == 0x58] == [(0, 4, 2), (32, 7, 3), (35.5, 4, 2)]
    assert (65, 35.5) in {(data[0], tick / 480) for _track, tick, status, data in events if status & 0xF0 == 0x90}


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
def test_a_bar_of_seven_eight_validates_against_musicxml_schema() -> None:
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    assert schema.validate(etree.fromstring(score_to_musicxml_text(_score()).encode("utf-8"))), schema.error_log


def test_a_bar_of_seven_eight_is_marked_drafted_and_corrected(tmp_path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        url = f"/api/jobs/{job_id}/score/short-bars"
        _drafted(client, job_id)
        assert client.get(url).json()["beats"] == [1, 1.5, 2, 2.5, 3, 3.5]
        for bad in (3.25, 4.5, 2.0001, "3.5"):
            assert client.post(url, json={"measureIndex": 1, "beats": bad, "right": "before"}).status_code == 422
        assert client.post(url, json={"measureIndex": 1, "beats": 3.5, "right": "before"}).status_code == 200
        _draft(client, job_id)
        document = _document(settings, job_id)[1]
        validate_score_artifact(document)
        index, bar = next((index, bar) for index, bar in enumerate(document["measures"]) if "beats" in bar)
        assert bar["beats"] == 3.5 and bar["endSeconds"] - bar["startSeconds"] == pytest.approx(1.75, abs=0.05)
        assert any("has 3.5 beats" in text for text in document["warnings"])
        for view in ("musicxml", "midi"):
            assert client.get(f"/api/jobs/{job_id}/score/saved/download?format={view}").status_code == 200
        assert client.get(f"/api/jobs/{job_id}/score/listen?sound=written").status_code in (200, 404)
    line = document["rhythmGrids"][0]["sourceKind"]

    def operation(number, kind, **fields):
        return {"id": f"{number:032x}", "op": kind, "createdAt": "2026-01-01T00:00:00+00:00", **fields}

    def added(number, beat, length):
        return operation(number, "add_note", measureIndex=index, beat=beat, durationBeats=length, midiNote=72, line=line)

    third = 1 / 3
    chords = [{"beat": float(beat), "symbol": symbol} for beat, symbol in enumerate(("C", "F", "G", "Am"))]
    corrected, report = apply_corrections(document, [
        added(1, 3.25, 0.5), added(2, 3.5, 0.5), added(3, 3 + third, 0.5), added(4, 2 + third, 2 * third),
        operation(5, "add_hit", measureIndex=index, beat=3 + third, broadVoice="mid_drum"),
        operation(6, "set_bar_chords", target={"measureIndex": index}, chords=chords),
        operation(7, "set_bar_notes", target={"measureIndex": index}, line=line, notes=[{"beat": 3 + third, "durationBeats": 1.0, "midiNote": 60}]),
    ])
    assert {item["id"][-1] for item in report["notApplicable"]} == {"2", "3", "5", "7"}
    assert sum("half a beat" in item["reason"] for item in report["notApplicable"]) == 3
    [crossing] = [item for bar in corrected["measures"] for item in bar["notes"] if item.get("added") and item["quantizedBeat"] % 4 == 3.25]
    assert crossing["quantizedEndBeat"] == index * 4 + 4.25
    assert corrected["measures"][index]["chordChanges"] == chords
    validate_score_artifact(corrected, typed_chords=frozenset([index]))


def test_the_page_shows_and_offers_the_half_beat() -> None:
    def bar(index, start, end, beat, **extra):
        return {"measureIndex": index, "startSeconds": start, "endSeconds": end, "chordSymbol": "C", "chordChanges": [], "harmony": [], "percussionHits": [],
                "notes": [{"id": f"n{index}", "midiNote": 60, "noteName": "C4", "quantizedBeat": beat, "quantizedEndBeat": beat + 1,
                           "quantizedDurationBeats": 1, "confidence": 0.9, "sourceKind": "vocals", "partId": None, "tab": None}], **extra}

    detail = {**DETAIL, "timing": {**DETAIL["timing"], "beatsPerMeasure": 4},
              "measures": [bar(0, 0, 2, 0), bar(1, 2, 3.75, 5, beats=3.5), bar(2, 3.75, 5.75, 8)]}
    choice = {"set": True, "bars": [{"seconds": 2.0, "beats": 3.5}], "beats": bar_lengths(4), "settingsUrl": "/api/jobs/done/score/short-bars"}
    html = _run_node(f"""
t.setDetail("done", {json.dumps(detail)});
console.log(JSON.stringify({{html:t.renderScore({{id:"done",score:{{...{json.dumps(SUMMARY)},shortBarChoice:{json.dumps(choice)}}}}})}}));
""")["html"]
    assert '2<span class="short-bar-mark">3.5 beats (7/8)</span>' in html and 'data-bar-starts="0,4,7.5,11.5"' in html
    assert "has <strong>3.5 beats (7/8)</strong>" in html and '<option value="3.5">3.5 beats (7/8)</option>' in html
    assert '<option value="2" selected>2 beats</option>' in html
    assert html.count('class="roll-bar"') == 4  # the three bar lines and the end
