"""A whole song gets its tempo as surely as a minute of it (Cycle 311)."""

from __future__ import annotations

import random

import numpy as np
import pytest

from app.bar_path import bar_start_odds, find_bars
from app.groove_bars import Heard, find_groove_bars
from app.pulse_level import FEWEST_FOR_STRETCHES, LEAST_NOTES, longer_bar_lead, notes_between, stretches
from app.score_pipeline import score_outdated_reason
import test_groove_bars
from test_pulse_level import sung

BARS = 48


def without(beat: float, first: float, length: float) -> float | None:
    """Where a beat lies once ``length`` beats from ``first`` on are cut out, or ``None`` when it is one of them."""
    return beat if beat < first else None if beat < first + length else beat - length


def sung_with_half_a_bar(per_quarter: int, seed: int) -> list[tuple[float, float, int, float]]:
    """48 bars, sung over broken sixteenths, with half a bar after the 23rd; in pulses."""
    notes = []
    for start, end, midi, weight in sung(1, struck=16, seed=seed, bars=BARS):
        at = without(max(start, 0.0), 94, 2)
        if at is not None:
            notes.append((per_quarter * at, per_quarter * (at + end - start), midi, weight))
    return notes


@pytest.mark.parametrize("seed", range(4))
@pytest.mark.parametrize("bpm", [60, 66, 72])
def test_a_long_ballad_with_half_a_bar_keeps_its_tempo(seed: int, bpm: float) -> None:
    pulses = [pulse * 30 / bpm for pulse in range(2 * (4 * BARS - 2))]
    assert find_bars(sung_with_half_a_bar(2, seed), pulses, beats=4).halved


@pytest.mark.parametrize("seed", range(4))
def test_a_long_song_at_120_does_too(seed: int) -> None:
    pulses = [pulse * 0.5 for pulse in range(4 * BARS - 2)]
    assert not find_bars(sung_with_half_a_bar(1, seed), pulses, beats=4).halved


def with_a_lost_half_beat(name: str, per_beat: int, seed: int, monkeypatch) -> Heard:
    """48 bars with drums of which three hits in five are not heard; the tracker loses half a beat in the middle."""
    monkeypatch.setattr(test_groove_bars, "BARS", BARS)
    pick, parts = random.Random(seed), test_groove_bars.song(name)

    def heard(beat: float) -> float | None:
        return without(max(beat, 0.0), 94, 0.5) if pick.random() >= 0.6 else None

    notes = [
        (per_beat * at, per_beat * (at + end - start), midi, weight)
        for start, end, midi, weight in parts["notes"]
        if (at := heard(start)) is not None
    ]
    voices = {
        voice: [per_beat * at for beat in parts[voice] if (at := heard(beat)) is not None]
        for voice in ("bass", "kicks", "snares", "others")
    }
    seconds = 0.43 if per_beat == 2 else 0.5
    return Heard(pulses=int(per_beat * (4 * BARS - 0.5)), pulse_seconds=seconds, notes=notes, **voices)


@pytest.mark.parametrize("seed", range(4))
@pytest.mark.parametrize("name", ["plain", "dance", "syncopated"])
def test_with_drums_a_lost_half_beat_does_not_change_the_tempo(name: str, seed: int, monkeypatch) -> None:
    for per_beat in (1, 2):
        assert find_groove_bars(with_a_lost_half_beat(name, per_beat, seed, monkeypatch)).pulses_per_beat == per_beat


def test_a_tempo_that_is_set_is_not_asked_about(monkeypatch) -> None:
    song = with_a_lost_half_beat("dance", 2, 1, monkeypatch)
    assert find_groove_bars(song, pulses_are_beats=True).pulses_per_beat == 1


@pytest.mark.parametrize("pulses", [FEWEST_FOR_STRETCHES, 150, 191, 192, 400, 2001])
def test_stretches_cover_the_whole_song(pulses: int) -> None:
    parts = stretches(pulses)
    assert parts[0][0] == 0 and sum(parts[-1]) == pulses and len(parts) > 1
    assert all(0 < later[0] - earlier[0] <= 48 for earlier, later in zip(parts, parts[1:]))


def test_a_short_song_is_asked_as_a_whole() -> None:
    assert stretches(FEWEST_FOR_STRETCHES - 1) == [(0, FEWEST_FOR_STRETCHES - 1)]


def test_a_stretch_counts_from_its_first_pulse() -> None:
    notes = [(9.4, 11.0, 60, 0.5), (9.6, 11.0, 62, 0.5), (12.0, 40.0, 64, 0.5), (29.8, 31.0, 65, 0.5)]
    assert notes_between(notes, 10, 20) == [(pytest.approx(-0.4), 1.0, 62, 0.5), (2.0, 20, 64, 0.5)]


def test_silent_stretches_have_no_say() -> None:
    song = sung(2, struck=8, seed=0, bars=16)  # 128 pulses, and then nothing for as long
    lead = longer_bar_lead(song, 384, 0.5, bar_start_odds(song, 384))
    assert np.isfinite(lead) and lead > 1.35
    assert longer_bar_lead(song[: LEAST_NOTES - 1], 384, 0.5, np.zeros(384)) == 0.0


def test_older_scores_of_long_songs_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-v71", "score_note_count": 400, "percussion_event_count": 0, "tempo_bpm": 120.0,
        "score_time_signature": "4/4", "score_measure_count": 90,
    }  # fmt: skip
    assert score_outdated_reason(record) == "beat-level"
    assert score_outdated_reason({**record, "percussion_event_count": 300}) == "beat-level"
    for changed in (
        {"score_version": "score-pipeline-v76"}, {"tempo_bpm": 80.0}, {"score_measure_count": 31}, {"score_note_count": 5},
        {"score_time_signature": "3/4"}, {"score_tempo_request": 120},
    ):  # fmt: skip
        assert score_outdated_reason({**record, **changed}) is None, changed
