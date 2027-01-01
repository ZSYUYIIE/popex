"""Bars of two beats are found in songs in 4/4 (Cycle 114)."""

from __future__ import annotations

import json
from pathlib import Path
import random
from types import SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import beat_grid
from app.beat_grid import build_beat_grid
from app.half_bars import BarsOfFour, find_bars_of_four
from app.main import create_app
from app.score_api import score_evidence_warnings
from test_audio_chords_pipeline import write_analysis_audio
from test_bar_start import AM, C, F, G, build, chords, drums, starts_on
from test_frontend_score import DETAIL, SUMMARY, _run_node
from test_harmony_api import create_job, make_settings
from test_short_bars import _document, _draft, _drafted

BEAT = 0.5
FIRST = 0.1
VERSE = ((48, 52, 55), (57, 60, 64), (53, 57, 60), (55, 59, 62))
CHORUS = ((53, 57, 60), (55, 59, 62), (52, 55, 59), (57, 60, 64))


def song(lengths):
    """``(start, end, midi, weight)`` in beats: chord, bass and tune, played a little loosely."""
    pick, notes, start = random.Random(114), [], 0
    for bar, length in enumerate(lengths):
        chord = (CHORUS if bar // 8 % 2 else VERSE)[bar % 4]
        notes += [(start, start + length * 0.95, midi, 0.8) for midi in chord]
        notes.append((start, start + length * 0.9, chord[0] - 12, 0.8))
        notes += [(start + 2, start + 2.9, midi, 0.6) for midi in chord[1:] if length > 2]
        notes.append((start, start + min(2, length) - 0.1, chord[2] + 12, 0.8))
        notes += [(start + beat, start + beat + 0.8, chord[pick.randrange(3)] + 12, 0.7) for beat in range(2, length)]
        start += length
    return [(a + pick.gauss(0, 0.02), b, midi, weight) for a, b, midi, weight in notes], start


def starts(lengths):
    return [sum(lengths[:index]) for index in range(len(lengths))]


@pytest.mark.parametrize("bar", [10, 16, 25])
@pytest.mark.parametrize("pickup", [0, 1, 2, 3])
def test_the_bar_of_two_is_found(bar: int, pickup: int) -> None:
    lengths = [4] * bar + [2] + [4] * (40 - bar)
    notes, beats = song(lengths)
    moved = [(a + pickup, b + pickup, midi, weight) for a, b, midi, weight in notes]
    found = find_bars_of_four(moved, beats + pickup)
    assert found is not None and found.short_bars == ((starts(lengths)[bar] + pickup, 2),)
    assert found.first_beat % 4 == pickup and 0.5 < found.chance <= 1.0


def test_two_of_them_are_found() -> None:
    lengths = [4] * 14 + [2] + [4] * 14 + [2] + [4] * 14
    notes, beats = song(lengths)
    assert find_bars_of_four(notes, beats).short_bars == ((starts(lengths)[14], 2), (starts(lengths)[29], 2))


def test_a_song_without_one_keeps_its_bars() -> None:
    notes, beats = song([4] * 40)
    assert find_bars_of_four(notes, beats).short_bars == ()


@pytest.mark.parametrize("pickup", range(4))
def test_it_says_which_beat_starts_the_bars(pickup: int) -> None:
    notes, beats = song([4] * 40)
    moved = [(a + pickup, b + pickup, midi, weight) for a, b, midi, weight in notes]
    assert find_bars_of_four(moved, beats + pickup).first_beat == pickup


@pytest.mark.parametrize("first_beat", [0, 1, 2, 3])
def test_it_settles_only_what_the_drums_leave_open(first_beat: int, monkeypatch) -> None:
    notes = chords((C, AM, F, G), first_beat=first_beat)
    odds = [0.0, -1.0, -2.0, -3.0]
    monkeypatch.setattr(
        beat_grid, "find_bars_of_four",
        lambda *_music, bar_line=None, drummed_odds=None, resumed=(): BarsOfFour(first_beat=0, short_bars=(), chance=0.8, odds=tuple(odds)),
    )
    # A backbeat, and chords that move alike on beats 1 and 3: one of those two is taken.
    monkeypatch.setattr(beat_grid, "_first_half_lead", lambda *_music: (0.1, True, False))
    grid = build(drum_hits=drums(first_beat), notes=notes)
    assert starts_on(grid, first_beat % 2) and grid.bar_phase_source == "none"
    # Without any strong beats, every one of the four may be it.
    monkeypatch.setattr(beat_grid, "_MIN_PHASE_MARGIN", 9.0)
    assert starts_on(build(drum_hits=drums(first_beat), notes=notes), 0)


def test_short_or_empty_music_is_left_alone() -> None:
    notes, beats = song([4] * 6 + [2] + [4] * 6)
    assert find_bars_of_four(notes, beats) is None
    assert find_bars_of_four([], 200) is None


def _grid(lengths, **choices):
    notes, beats = song(lengths)
    at = lambda beat: FIRST + beat * BEAT  # noqa: E731
    return build_beat_grid(
        [at(beat) for beat in range(beats)], meter=choices.pop("meter", 4), end_seconds=at(beats),
        notes=[(max(0.0, at(a)), at(b), midi, weight) for a, b, midi, weight in notes], **choices,
    )


LENGTHS = [4] * 18 + [2] + [4] * 18


def _bar_starts(grid, count):
    return [round((grid.seconds_at(bar * 4) - FIRST) / BEAT) for bar in range(count)]


def test_the_grid_writes_it_and_says_who_found_it() -> None:
    grid = _grid(LENGTHS)
    assert grid.short == {18: 2} and grid.short_found
    assert _bar_starts(grid, 37) == starts(LENGTHS)
    assert grid.bar_phase_source == "harmony" and 0.0 < grid.bar_phase_confidence <= 1.0


def test_what_the_musician_decided_comes_first() -> None:
    assert _grid(LENGTHS, short_bars=[]).short == {}  # every bar is whole
    marked = _grid(LENGTHS, short_bars=[(FIRST + 40 * BEAT, 2)])
    assert marked.short == {10: 2} and not marked.short_found
    # A bar line they set stays a bar line, and the bar of two is still found.
    after = starts(LENGTHS)[25]
    kept = _grid(LENGTHS, bar_line_seconds=FIRST + after * BEAT)
    assert after in _bar_starts(kept, 37) and kept.short == {18: 2} and kept.bar_phase_source == "musician"


@pytest.mark.parametrize("later", [1, 2, 3])
def test_moving_the_bar_lines_moves_the_found_bar_and_never_makes_one(later: int) -> None:
    after = starts(LENGTHS)[25] + later
    grid = _grid(LENGTHS, bar_line_seconds=FIRST + after * BEAT)
    [bar] = grid.short
    assert after in _bar_starts(grid, 38)
    assert round((grid.seconds_at(bar * 4) - FIRST) / BEAT) == starts(LENGTHS)[18] + later
    whole = _grid([4] * 40, bar_line_seconds=FIRST + (80 + later) * BEAT)
    assert whole.short == {} and 80 + later in _bar_starts(whole, 38)


def test_only_music_in_four_is_searched() -> None:
    assert _grid(LENGTHS, meter=3).short == {}
    assert _grid(LENGTHS, whole_bars=(0, 0.9)).short == {}


def test_the_note_says_what_to_do() -> None:
    def warnings(short, found=True):
        measures = [{"beats": short[index]} if index in short else {} for index in range(40)]
        evidence = {
            "tempoConfidence": 0.8, "meterConfidence": None, "tempoStable": True, "meterSource": "drums-and-bass",
            "beatGrid": SimpleNamespace(tempo_bpm=90.0, mode="steady", bar_phase_source="harmony", short_found=found),
            "beatsHalved": False, "percussionEventCount": 0, "beatsPerMeasure": 4, "compound": False,
        }
        return [item for item in score_evidence_warnings({"warnings": [], "measures": measures}, evidence) if "ar 19" in item]

    [one] = warnings({18: 2})
    assert one.startswith("Bar 19 has 2 beats: after it, the harmony") and "The place can be a bar or two off" in one and "A shorter bar" in one
    [two] = warnings({18: 2, 30: 2})
    assert two.startswith("Bar 19 has 2 beats, bar 31 has 2 beats: after each of them")
    [marked] = warnings({18: 2}, found=False)
    assert marked == "Bars are counted from the shorter bar you marked: bar 19 has 2 beats."


def test_a_found_bar_can_be_made_whole_or_kept_beside_a_marked_one(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(
        beat_grid, "find_bars_of_four", lambda _notes, _beats, bar_line=None, drummed_odds=None, resumed=(): BarsOfFour(
            first_beat=0, short_bars=((4, 2),), chance=0.8, odds=(0.0,) * 4
        ),
    )
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        url = f"/api/jobs/{job_id}/score/short-bars"
        _drafted(client, job_id)
        _record, document = _document(settings, job_id)
        [found] = [measure for measure in document["measures"] if "beats" in measure]
        assert found["beats"] == 2 and "shortBars" not in document["sources"]
        assert client.get(url).json()["set"] is False

        # Marking another bar keeps the one that was found.
        other = next(index for index, measure in enumerate(document["measures"]) if index and measure is not found)
        both = client.post(url, json={"measureIndex": other, "beats": 3, "right": "before"}).json()
        assert both["set"] is True and {bar["beats"] for bar in both["bars"]} == {2, 3}
        assert client.delete(url).json() == {**both, "set": False, "bars": []}

        # Making it whole again means that no bar is shorter, not that it is looked for again.
        whole = client.delete(f"{url}/0").json()
        assert whole["set"] is True and whole["bars"] == []
        assert client.get(f"/api/jobs/{job_id}").json()["score"]["stale"] is True
        _draft(client, job_id)
        _record, document = _document(settings, job_id)
        assert not [measure for measure in document["measures"] if "beats" in measure]
        assert document["sources"]["shortBars"] == {"bars": [], "barLine": None}
        assert client.delete(f"{url}/0").status_code == 404

        client.delete(url)
        _draft(client, job_id)
        assert [measure for measure in _document(settings, job_id)[1]["measures"] if "beats" in measure]


def test_the_page_lists_found_bars_and_can_look_again() -> None:
    choice = {"set": False, "bars": [], "beats": [1, 2, 3], "settingsUrl": "/api/jobs/done/score/short-bars"}
    timed = {**DETAIL, "measures": [{**item, "startSeconds": 2.0 * index} for index, item in enumerate(DETAIL["measures"] * 2)]}
    timed["measures"][2]["beats"] = 2
    result = _run_node(
        f"""
t.setDetail("done", {json.dumps(timed)});
const show=choice=>t.renderScore({{id:"done",score:{{...{json.dumps(SUMMARY)}, shortBarChoice:choice}}}});
const found=show({json.dumps(choice)}), whole=show({json.dumps({**choice, "set": True})}), sent=[];
t.setFetch(async(url,options)=>{{if(options?.method&&options.method!=="GET")sent.push([options.method,url]);return {{ok:true,status:200,json:async()=>[]}}}});
const button={{dataset:{{action:"detect-short-bars",jobId:"done",settingsUrl:"/api/jobs/done/score/short-bars"}},
  closest(selector){{return selector==="button[data-action]"?this:null}}}};
await t.getListener("#jobs","click")({{target:button}});
console.log(JSON.stringify({{found,whole,sent}}));
"""
    )
    assert "Bar 3 at 0:04 has <strong>2 beats</strong>" in result["found"] and "found in the recording" in result["found"]
    assert "detect-short-bars" not in result["found"]
    assert "every bar has all its beats" in result["whole"] and "every bar has all" not in result["found"]
    assert "short-bar-list" not in result["whole"] and 'data-action="detect-short-bars"' in result["whole"]
    assert result["sent"] == [["DELETE", "/api/jobs/done/score/short-bars"]]


@pytest.mark.parametrize("more_each_bar, slips", [(1.3, False), (3.0, True)])
def test_a_beat_goes_missing_only_where_much_speaks_for_it(more_each_bar: float, slips: bool) -> None:
    """A drummer who enters late changes the signs of a bar's start a little for many bars (Cycle 393)."""
    beats = 34 * 4
    odds = np.full(beats, -3.0)
    odds[::4] = 0.0
    odds[17 * 4 + 3 :: 4] = more_each_bar
    notes = [(float(beat), beat + 0.9, 60, 0.8) for beat in range(beats)]
    found = find_bars_of_four(notes, beats, drummed_odds=odds)
    assert [length for _beat, length in found.short_bars] == ([3] if slips else [])
