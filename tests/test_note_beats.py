"""Without drums the beat is followed on the notes that were heard (Cycle 261)."""

from __future__ import annotations

import json
import random

import numpy as np
import pytest

from app import score_api
from app.note_beats import MIN_NOTES, attacks, beats_of_the_notes
from app.score_pipeline import score_outdated_reason

FIRST, BEAT = 0.8, 60 / 76
CHORDS = ((48, 52, 55), (57, 60, 64), (53, 57, 60), (55, 59, 62))


def song(bars: int = 20, seed: int = 0) -> list[tuple[float, float, int, float]]:
    """Bass on 1 and 3, broken chords in eighths, and a tune that comes late and off the beat; one note in five is lost."""
    pick, notes = random.Random(seed), []
    for bar in range(bars):
        chord, start = CHORDS[bar % 4], 4 * bar
        notes += [(start + at, 1.9, chord[0] - 12, 0.8) for at in (0, 2)]
        notes += [(start + n / 2, 0.45, chord[(0, 1, 2, 1)[n % 4]], 0.5) for n in range(8)]
        notes += [(start + at + pick.uniform(0, 0.2), 0.4, chord[2] + 12, 0.9) for at in (0.5, 1.5, 2.25, 3.5)]
    return sorted((FIRST + a * BEAT, FIRST + (a + b) * BEAT, midi, w) for a, b, midi, w in notes if pick.random() >= 0.2)


def raw_of(notes: list[tuple[float, float, int, float]], drums: int = 0) -> dict:
    keys = ("startSeconds", "endSeconds", "midiNote", "confidence")
    hits = [{"timeSeconds": FIRST + n * BEAT, "hits": [{"kind": ("kick", "snare")[n % 2], "confidence": 0.9}]} for n in range(drums)]
    return {"pitchedNoteEvents": [{**dict(zip(keys, note)), "warnings": []} for note in notes], "percussionEvents": hits, "warnings": []}


def off_the_beat(times: list[float]) -> np.ndarray:
    """How far each time is from an eighth note of the song, in beats."""
    places = 2 * (np.array(times) - FIRST) / BEAT
    return np.abs(places - np.rint(places)) / 2


# What a tracker makes of a singer's consonants: five beats where four are played.
LOST = {"tempoBpm": 95.0, "beatsSeconds": [0.5 + n * 0.8 * BEAT for n in range(95)], "tempoStable": True, "meter": 4}


@pytest.mark.parametrize("seed", range(4))
def test_the_beat_is_found_on_the_notes(seed: int) -> None:
    timing = beats_of_the_notes(song(seed=seed))
    assert min(abs(timing["tempoBpm"] / tempo - 1) for tempo in (76, 152)) < 0.04
    assert np.median(off_the_beat(timing["beatsSeconds"])) < 0.08


def test_beats_come_as_long_after_the_notes_as_in_audio() -> None:
    clicks = [(FIRST + n * 0.5, FIRST + n * 0.5 + 0.4, 60, 0.8) for n in range(80)]
    late = np.array(beats_of_the_notes(clicks)["beatsSeconds"][2:-2]) - FIRST
    assert np.median((late + 0.25) % 0.5 - 0.25) == pytest.approx(0.03, abs=0.015)


def test_low_and_long_notes_count_more() -> None:
    strength = attacks([(1.0, 1.1, 72, 0.8), (2.0, 2.1, 40, 0.8), (3.0, 4.0, 40, 0.8)])
    high, low, long = (strength[int((second - 0.2) * len(strength) / 4) : int((second + 0.2) * len(strength) / 4)].max() for second in (1, 2, 3))
    assert high < low < long


def test_a_lost_beat_is_found_again_without_drums() -> None:
    timing = score_api.score_timing("job", None, {}, LOST, raw_of(song()))
    assert np.median(off_the_beat(timing["beatsSeconds"])) < 0.08
    analysis = {"timing": timing}
    meter = score_api.score_meter(analysis, raw_of(song()))[0]
    grid = score_api.score_beat_grid(analysis, raw_of(song()), beats_per_measure=meter)
    assert (meter, round(grid.tempo_bpm)) == (4, 76)


def test_a_tempo_the_musician_set_is_followed_on_the_notes_too() -> None:
    timing = score_api.score_timing("job", None, {"score_tempo_request": 75}, LOST, raw_of(song()))
    assert timing["tempoSource"] == "musician" and timing["dottedBeat"] is False
    assert timing["tempoBpm"] == pytest.approx(76, rel=0.03)
    beats = timing["beatsSeconds"]  # their halves, and the bars say which of them are beats
    assert 60 / np.median(np.diff(beats)) == pytest.approx(152, rel=0.03) and np.median(off_the_beat(beats)) < 0.08


def drafted(record: dict, raw: dict) -> tuple:
    timing = score_api.score_timing("job", None, record, LOST, raw)
    meter, _source, _chance = score_api.score_meter({"timing": timing}, raw, record.get("score_meter_request"))
    return timing, meter, score_api.score_beat_grid({"timing": timing}, raw, beats_per_measure=meter)


@pytest.mark.parametrize("seed", range(3))
@pytest.mark.parametrize("meter", (None, "4/4"))
def test_half_beats_followed_at_a_chosen_tempo_become_whole_beats_in_bars(seed: int, meter: str | None) -> None:
    timing, beats, grid = drafted({"score_tempo_request": 75, "score_meter_request": meter}, raw_of(song(seed=seed)))
    assert timing["halvesFollowed"] and beats == 4 and grid.tempo_bpm == pytest.approx(76, rel=0.03)
    off = (np.array(grid.times[4:72]) - FIRST) / BEAT
    assert np.abs(off - np.rint(off)).max() < 0.2


def test_a_bar_line_moves_such_bars_by_a_half_beat() -> None:
    line = FIRST + 20.5 * BEAT
    _timing, _beats, grid = drafted({"score_tempo_request": 75, "score_bar_line_request": line}, raw_of(song()))
    assert min(abs(grid.seconds_at(4 * bar) - line) for bar in range(len(grid.times) // 4)) < 0.1 * BEAT
    assert grid.tempo_bpm == pytest.approx(76, rel=0.03)


@pytest.mark.parametrize(
    "record", ({"score_tempo_request": 150}, {"score_tempo_request": 75, "score_meter_request": "7/8"}, {"score_tempo_request": 50, "score_meter_request": "6/8"})
)
def test_fast_tempi_and_bars_in_eighths_are_followed_as_before(record: dict) -> None:
    assert "halvesFollowed" not in score_api.score_timing("job", None, record, LOST, raw_of(song()))


def test_the_score_does_not_say_that_such_beats_were_halved() -> None:
    raw = raw_of(song())
    timing, beats, _grid = drafted({"score_tempo_request": 75}, raw)
    bars = score_api._bars_without_drums(timing, raw, beats, None)
    assert bars.halved and not score_api._was_halved(timing, raw, beats, None, bars)


def test_drums_and_a_few_notes_leave_the_beat_to_the_sound(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(score_api, "timing_the_drums_support", lambda _job, _settings, timing, **_kinds: dict(timing))
    monkeypatch.setattr(score_api, "timing_that_runs_evenly", lambda _job, _settings, timing, _joined=None: dict(timing))
    monkeypatch.setattr(score_api, "steady_beats", lambda *_heard: None)
    assert score_api._timing_of_the_beats("job", None, {}, LOST, raw_of(song(), drums=40))["beatsSeconds"] == LOST["beatsSeconds"]
    few = raw_of(song()[: MIN_NOTES - 1])
    assert score_api._timing_of_the_beats("job", None, {}, LOST, few)["beatsSeconds"] == LOST["beatsSeconds"]
    assert beats_of_the_notes([]) is None


def test_only_older_scores_without_drums_are_flagged_for_it() -> None:
    record = {
        "score_version": "score-pipeline-v65", "score_note_count": 400, "score_measure_count": 30, "tempo_bpm": 90.0,
        "percussion_event_count": 0, "score_chord_symbol_count": 30,
    }  # fmt: skip
    assert score_outdated_reason(record) == "free-bars"
    for changed in (
        {"score_version": "score-pipeline-v76"}, {"percussion_event_count": 90}, {"score_note_count": 12},
        {"score_chord_symbol_count": 0},
        {"score_tapped_beats_request": json.dumps([n * 0.52 for n in range(40)])},
    ):  # fmt: skip
        assert score_outdated_reason({**record, **changed}) is None
