"""Without drums, the notes say whether the tracker counted quarters or eighths (Cycle 251)."""

from __future__ import annotations

import json
from pathlib import Path
import random
import sys

import pytest

from app import pulse_level
from app.bar_path import find_bars
from app.score_api import score_beat_grid, score_evidence_warnings, score_meter
from app.score_pipeline import score_outdated_reason
from test_note_metre import FIRST, recording

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from train_pulse_level import counted_so  # noqa: E402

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


@pytest.mark.parametrize("bpm", [50.0, 60.0, 75.0, 90.0])
@pytest.mark.parametrize("struck", [2, 4, 8])
@pytest.mark.parametrize("tempo_set", [True, False])
def test_a_slow_song_in_four_is_not_written_in_two(bpm: float, struck: int, tempo_set: bool) -> None:
    bars = find_bars(ballad(1, struck=struck), [pulse * 60 / bpm for pulse in range(64)], pulses_are_beats=tempo_set)
    assert (bars.beats_per_bar, bars.halved, bars.first_bar % 4) == (4, False, 0)


def test_only_older_scores_in_two_without_drums_are_flagged_for_it() -> None:
    record = {
        "score_version": "score-pipeline-v63", "score_note_count": 40, "percussion_event_count": 0, "tempo_bpm": 58.0,
        "score_time_signature": "2/4",
    }  # fmt: skip
    assert score_outdated_reason(record) == "note-metre"
    for changed in (
        {"score_version": "score-pipeline-v65"}, {"score_time_signature": "4/4"}, {"percussion_event_count": 90},
        {"score_note_count": 0}, {"score_meter_request": "2/4"},
    ):  # fmt: skip
        assert score_outdated_reason({**record, **changed}) is None


@pytest.mark.parametrize(("beats", "other"), [(2, "choose 4/4"), (4, "choose 2/4"), (3, None)])
def test_the_note_says_how_to_choose_the_other_metre(beats: int, other: str | None) -> None:
    evidence = {
        "meterSource": "notes", "beatsPerMeasure": beats, "tempoBpm": 60.0, "tempoConfidence": 0.9, "meterConfidence": 0.9,
        "tempoStable": True, "percussionEventCount": 0,
    }  # fmt: skip
    text = next(text for text in score_evidence_warnings({"warnings": []}, evidence) if text.startswith("Without drums, the bars"))
    assert (other in text) if other else ("choose" not in text)


def sung(per_quarter: int, *, struck: int, seed: int, bars: int = 16):
    """A bass on 1 and 3, broken chords and a tune sung a little late, in pulses. One note in five is not heard."""
    pick, notes = random.Random(seed), []
    for bar in range(bars):
        chord, start, step = CHORDS[bar % 4], 4 * bar, 4 / struck
        notes += [(start + at, start + at + 2, chord[0] - 12, 0.8) for at in (0, 2)]
        notes += [(start + n * step, start + (n + 1) * step, chord[(0, 1, 2, 1)[n % 4]], 0.5) for n in range(struck)]
        for at, length, tone in ((0.5, 0.5, 1), (1, 0.5, 2), (1.5, 1, 1), (2.5, 0.5, 1), (3, 1, 0)):
            notes.append((start + at + pick.uniform(0, 0.12), start + at + length, chord[tone] + 24, 0.9))
    return [(a * per_quarter, b * per_quarter, midi, w) for a, b, midi, w in notes if pick.random() >= 0.2]


@pytest.mark.parametrize("seed", range(4))
@pytest.mark.parametrize("bpm", [60.0, 66.0, 72.0])
def test_a_loosely_sung_ballad_keeps_its_tempo(seed: int, bpm: float) -> None:
    for struck in (8, 16):
        bars = find_bars(sung(2, struck=struck, seed=seed), [pulse * 30 / bpm for pulse in range(128)])
        assert bars.halved and bars.beats_per_bar == 4


@pytest.mark.parametrize("seed", range(4))
def test_a_loosely_sung_faster_song_does_too(seed: int) -> None:
    for struck in (8, 16):
        bars = find_bars(sung(1, struck=struck, seed=seed), [pulse * 60 / 120 for pulse in range(64)])
        assert bars.beats_per_bar == 4 and not bars.halved


def test_a_heard_song_teaches_only_what_fits_its_beats() -> None:
    notes = [(start / 2 + 1, end / 2 + 1, midi, weight) for start, end, midi, weight in ballad(1)]
    song = {"notes": notes, "beats": [1 + n / 2 for n in range(64)], "downbeats": [1 + 2 * bar for bar in range(16)]}
    quarters, eighths = [0.5 + n / 2 for n in range(66)], [0.75 + n / 4 for n in range(130)]
    for pulses, way in ((quarters, (4, 1)), (eighths, (8, 1))):
        right, _signs, _weight, bpm = counted_so(song, pulses)
        assert right == [way == other for other in ((length, first) for length in (4, 8) for first in range(length))]
        assert bpm == pytest.approx(120)
    assert counted_so(song, [0.75 + n / 2 for n in range(66)]) is None  # between the beats
    assert counted_so(song, [0.5 + n / 3 for n in range(98)]) is None  # three pulses to two beats
