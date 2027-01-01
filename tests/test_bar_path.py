"""Bars without drums follow a player who stretches time (Cycle 104)."""

from __future__ import annotations

import json
import math

import numpy as np
import pytest

from app import bar_path, pulse_level
from app.bar_path import bar_signs, find_bars
from app.score_api import score_beat_grid, score_compound, score_evidence_warnings, score_meter
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node
from test_note_metre import FIRST, recording, song


def positions(notes, times):
    """Notes given in true beats, as positions between the tracked pulses ``times`` (in true beats)."""
    place = lambda beat: float(np.interp(beat, times, np.arange(len(times))))  # noqa: E731
    return [(place(a), place(b), midi, weight) for a, b, midi, weight in notes]


def starts_of(bars, times) -> list[float]:
    """Bar starts in true beats, for pulses given in true beats."""
    return list(bars.beats[bars.first_bar :: bars.beats_per_bar])


def test_a_lost_beat_does_not_shift_the_bars_after_it() -> None:
    times = [float(beat) for beat in range(96) if beat not in (30, 61)]  # the tracker missed two beats
    bars = find_bars(positions(song(4), times), times)
    assert bars is not None and bars.beats_per_bar == 4 and bars.slips == 2
    found = starts_of(bars, times)
    right = [start for start in found if abs(start - round(start / 4) * 4) < 0.1]
    assert len(right) >= len(found) - 3 and len(found) >= 22


def test_a_beat_counted_twice_does_not_shift_them_either() -> None:
    times = sorted([float(beat) for beat in range(72)] + [40.5])
    bars = find_bars(positions(song(3), times), times)
    assert bars is not None and bars.beats_per_bar == 3 and bars.slips == 1
    late = [start for start in starts_of(bars, times) if start > 45]
    assert late and all(abs(start - round(start / 3) * 3) < 0.1 for start in late)


def test_steady_playing_has_no_slips() -> None:
    times = [float(beat) for beat in range(96)]
    bars = find_bars(song(4), times)
    assert bars.slips == 0 and len(bars.beats) == 96


@pytest.mark.parametrize("beats", [3, 4])
def test_a_beat_followed_between_the_notes_is_moved_onto_them(beats: int) -> None:
    times = [beat + 0.5 for beat in range(96)]  # the tracker follows the off-beats
    bars = find_bars(positions(song(beats), times), times)
    assert bars.moved_half and bars.beats_per_bar == beats and bars.slips == 0
    assert all(abs(start - round(start / beats) * beats) < 0.1 for start in starts_of(bars, times))
    on_the_beat = [float(beat) for beat in range(96)]
    assert not find_bars(song(beats), on_the_beat).moved_half


def test_the_musicians_bar_line_says_which_is_the_beat() -> None:
    times = [float(beat) for beat in range(96)]
    kept = find_bars(song(4), times, bar_line_seconds=40.05)
    assert not kept.moved_half and any(abs(beat - 40) < 1e-6 for beat in kept.beats[kept.first_bar :: 4])
    moved = find_bars(song(4), times, bar_line_seconds=40.45)
    assert moved.moved_half and any(abs(beat - 40.5) < 1e-6 for beat in moved.beats[moved.first_bar :: 4])


def test_the_score_says_that_the_beat_was_moved() -> None:
    evidence = {
        "meterSource": "notes", "beatsPerMeasure": 4, "tempoBpm": 90.0, "tempoConfidence": 0.9, "meterConfidence": 0.9,
        "tempoStable": True, "percussionEventCount": 0,
    }
    assert any("half a beat" in text for text in score_evidence_warnings({"warnings": []}, {**evidence, "offBeat": True}))
    assert not any("half a beat" in text for text in score_evidence_warnings({"warnings": []}, evidence))


@pytest.mark.parametrize(("four", "beats"), [(0.1, 2), (0.5, 4)])
def test_two_slow_beats_are_a_bar_only_when_four_are_unlikely(monkeypatch, four: float, beats: int) -> None:
    # A low note and a new chord every two beats of 60 a minute, with the chord struck after each beat: bars of two,
    # or bars of four with two chords. The trees say how likely four are beside two.
    monkeypatch.setattr(
        pulse_level, "probabilities", lambda _model, rows: np.array([0.4] * 4 + [0.4 * four] * (len(rows) - 4))
    )
    notes = []
    for bar in range(40):
        root, at = (48, 45, 41, 43)[bar % 4], bar * 2
        notes += [(at, at + 2, root - 12, 0.9), (at, at + 1, root + 24, 0.8)]
        notes += [(at + 1, at + 1.5, root + 26, 0.8), (at + 1.5, at + 2, root + 28, 0.8)]
        notes += [(at + half, at + half + 0.5, root + tone, 0.5) for half in (0.5, 1.5) for tone in (12, 16, 19)]
    analysis, raw = recording(notes, 80, 60.0)
    assert score_meter(analysis, raw)[:2] == (beats, "notes")
    grid = score_beat_grid(analysis, raw, beats_per_measure=beats)
    assert grid.tempo_bpm == pytest.approx(60.0, abs=0.5) and round(grid.beat_at(FIRST)) % 2 == 0


def test_six_eighths_in_threes_are_six_eight() -> None:
    # One bass note to the bar, chords on the two dotted quarters, and a tune of a long, a longer and a short note.
    notes = []
    for bar in range(20):
        root, at = (48, 45, 41, 43)[bar % 4], bar * 6
        notes.append((at, at + 6, root - 12, 0.9))
        notes += [(at + half, at + half + 3, root + tone, 0.5) for half in (0, 3) for tone in (12, 16, 19)]
        notes += [(at, at + 3, root + 28, 0.9), (at + 3, at + 5, root + 26, 0.9), (at + 5, at + 6, root + 24, 0.9)]
    analysis, raw = recording(notes, 120, 184.0)
    beats, source, _chance = score_meter(analysis, raw)
    assert (beats, source) == (3, "notes")
    compound = score_compound(analysis, raw, beats_per_measure=beats, meter_source=source)
    assert compound == "eighth"
    grid = score_beat_grid(analysis, raw, beats_per_measure=3, compound=compound)
    assert grid.tempo_bpm == pytest.approx(92.0, abs=1)
    assert round(grid.beat_at(FIRST)) % 3 == 0


def test_a_bar_line_the_musician_set_stays() -> None:
    times = [index * 0.6 for index in range(96)]
    bars = find_bars(song(4), times, bar_line_seconds=times[42] + 0.05)
    assert any(abs(beat - times[42]) < 1e-6 for beat in bars.beats[bars.first_bar :: 4])


def _bars(bars) -> list[float]:
    return list(bars.beats[bars.first_bar :: bars.beats_per_bar])


@pytest.mark.parametrize("beats", [3, 4])
@pytest.mark.parametrize("missed", [(), (40,), (30, 61)])
def test_all_bars_move_with_the_bar_line_and_stay_there(beats: int, missed: tuple[int, ...]) -> None:
    # The music clearly says where bars start, and the musician still wants them elsewhere.
    times = [float(beat) for beat in range(96) if beat not in missed]
    notes = positions(song(beats), times)
    found = find_bars(notes, times)
    for step in range(1, beats):
        line = found.beats[found.first_bar + 10 * beats + step]  # as shown in the score
        moved = find_bars(notes, times, bar_line_seconds=line)
        assert moved.beats_per_bar == beats and moved.slips == found.slips and not moved.moved_half
        assert min(abs(start - line) for start in _bars(moved)) < 0.7
        if not missed:
            assert line in _bars(moved)
            assert all((start - line) % beats == 0 for start in _bars(moved))
            assert len(_bars(moved)) >= len(_bars(found)) - 1


@pytest.mark.parametrize("pickup", [1, 2, 3])
def test_a_first_beat_just_before_the_recording_is_left_out(pickup: int) -> None:
    times = [beat * 0.6 - 0.03 for beat in range(96)]  # smoothed, the first beat lies before the recording
    line = times[40]
    bars = find_bars(song(4, pickup=pickup), times, pulses_are_beats=True, bar_line_seconds=line)
    assert bars.beats == tuple(times[1:])  # every beat as followed, none before the recording
    assert line in _bars(bars)


def test_a_first_bar_of_two_may_lose_its_first_beat() -> None:
    times = [beat * 0.6 - 0.03 for beat in range(12)]
    assert bar_path._divided(times, [0, 2, 6, 10], 4, 4) == (times[1:], 1, [])
    assert bar_path._divided(times, [0, 4, 6, 10], 4, 4) == (times[1:], 3, [3])


def test_a_beat_in_one_even_row_was_never_lost(monkeypatch: pytest.MonkeyPatch) -> None:
    times = [index * 0.5 for index in range(96)]
    odds = np.full(96, -2.0)
    odds[:40:4] = odds[43::4] = 4.0  # signs that point to a bar of three in the middle
    monkeypatch.setattr(bar_path, "bar_start_odds", lambda _notes, pulses: odds[:pulses])
    assert find_bars(song(4), times, beats=4).slips == 0
    swaying = [time + 0.05 * math.sin(time) for time in times]
    assert find_bars(song(4), swaying, beats=4).slips == 1


def test_every_pulse_is_described_against_its_surroundings() -> None:
    signs = bar_signs(song(4), 96)
    assert signs.shape == (96, bar_path.FEATURE_COUNT) and np.isfinite(signs).all()
    starts, others = signs[8:88:4, 0].mean(), signs[9:88:4, 0].mean()  # the harmony moves
    assert starts > 2 * others


def test_the_score_says_where_the_beat_slipped() -> None:
    evidence = {
        "meterSource": "notes", "beatsPerMeasure": 3, "tempoBpm": 90.0, "tempoConfidence": 0.9,
        "meterConfidence": 0.9, "tempoStable": True, "percussionEventCount": 0,
    }
    texts = score_evidence_warnings({"warnings": []}, {**evidence, "slippedBars": 2})
    assert any("in 2 bars" in text and "stretches time" in text for text in texts)
    assert not any("stretches time" in text for text in score_evidence_warnings({"warnings": []}, evidence))


def test_the_shipped_model_is_plain_bounded_numbers() -> None:
    saved = json.loads(bar_path._MODEL_PATH.read_text(encoding="utf-8"))
    assert saved["version"] == bar_path.BAR_PATH_VERSION and saved["features"] == bar_path.FEATURE_COUNT
    assert bar_path._MODEL_PATH.stat().st_size < 500_000
    bars = find_bars(song(4), [float(beat) for beat in range(96)])
    assert 0 < bars.chance <= 1 and 0 < bars.place_chance <= 1 and math.isfinite(bars.chance)


def test_older_scores_without_drums_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-v34", "score_note_count": 40, "score_measure_count": 12,
        "percussion_event_count": 0, "transcription_version": "stem-notes-onset-v31",
    }
    assert score_outdated_reason(record) == "free-bars"
    assert score_outdated_reason({**record, "percussion_event_count": 30}) == "first-bar"  # a later reason
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v35"}) == "free-bars"
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v76"}) is None
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"free-bars"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "older way of finding the bars" in result["stale"]
