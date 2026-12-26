"""Without drums, the notes say whether the tracker counted quarters or eighths (Cycle 251)."""

from __future__ import annotations

import json

import pytest

from app import pulse_level
from app.bar_path import find_bars
from app.score_api import score_beat_grid, score_meter
from test_note_metre import FIRST, recording

CHORDS = ((48, 52, 55), (57, 60, 64), (53, 57, 60), (55, 59, 62))


def ballad(per_quarter: int, *, bars: int = 16, struck: int = 8):
    """Bass on beats 1 and 3, ``struck`` chords to the bar and a tune in eighths; a new chord every bar, in pulses."""
    notes = []
    for bar in range(bars):
        chord, start = CHORDS[bar % 4], 4 * bar
        notes += [(start + at, start + at + 2, chord[0] - 12, 0.8) for at in (0, 2)]
        step = 4 / struck
        notes += [(start + n * step, start + (n + 1) * step, midi, 0.5) for n in range(struck) for midi in chord]
        tune = ((0, 1.5, 2), (1.5, 0.5, 1), (2, 1, 0), (3, 0.5, 1), (3.5, 0.5, 2))
        notes += [(start + at, start + at + length, chord[tone] + 24, 0.9) for at, length, tone in tune]
    return [(a * per_quarter, b * per_quarter, midi, weight) for a, b, midi, weight in notes]


@pytest.mark.parametrize("struck", [4, 8])
def test_a_ballad_counted_in_eighths_keeps_its_tempo(struck: int) -> None:
    analysis, raw = recording(ballad(2, struck=struck), 128, 120.0)
    beats, source, _chance = score_meter(analysis, raw)
    assert (beats, source) == (4, "notes")
    grid = score_beat_grid(analysis, raw, beats_per_measure=beats)
    assert grid.tempo_bpm == pytest.approx(60.0, abs=0.5)
    assert round(grid.beat_at(FIRST)) % 4 == 0


@pytest.mark.parametrize("struck", [4, 8])
@pytest.mark.parametrize("bpm", [72.0, 90.0, 120.0])
def test_a_song_counted_in_quarters_keeps_its_tempo_too(struck: int, bpm: float) -> None:
    bars = find_bars(ballad(1, struck=struck), [pulse * 60 / bpm for pulse in range(64)])
    assert bars.beats_per_bar == 4 and not bars.halved and bars.first_bar % 4 == 0


def test_a_tempo_the_musician_set_is_never_halved() -> None:
    times = [pulse * 0.5 for pulse in range(128)]
    assert find_bars(ballad(2), times).halved
    assert not find_bars(ballad(2), times, pulses_are_beats=True).halved
    assert not find_bars(ballad(2), times, beats=4, pulses_are_beats=True).halved


def test_bars_are_the_same_once_the_metre_is_decided() -> None:
    times = [pulse * 0.5 for pulse in range(128)]
    first, second = find_bars(ballad(2), times), find_bars(ballad(2), times, beats=4)
    assert first.halved and second.halved and first.beats == second.beats and first.first_bar == second.first_bar


def test_the_model_belongs_to_this_version(monkeypatch, tmp_path) -> None:
    saved = json.loads(pulse_level._MODEL_PATH.read_text(encoding="utf-8"))
    assert saved["version"] == pulse_level.PULSE_LEVEL_VERSION and saved["features"] == pulse_level.FEATURE_COUNT
    other = tmp_path / "model.json"
    other.write_text(json.dumps({**saved, "version": "pulse-level-v0"}), encoding="utf-8")
    monkeypatch.setattr(pulse_level, "_MODEL_PATH", other)
    pulse_level._model.cache_clear()
    with pytest.raises(RuntimeError, match="pulse model"):
        pulse_level._model()
    pulse_level._model.cache_clear()


def test_held_chords_alone_do_not_change_the_tempo() -> None:
    notes = [(4.0 * bar, 4.0 * bar + 3.8, midi, 0.8) for bar in range(24) for midi in CHORDS[bar % 4]]
    bars = find_bars(notes, [pulse * 0.5 for pulse in range(96)])
    assert bars.beats_per_bar == 4 and not bars.halved
