"""Jazz without a drummer is counted on its walking bass."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from app import score_api
from app.walking_beats import beats_of_a_walk
from test_walking_chords import band

BEATS = 96
SCALE = (36, 40, 43, 45, 47, 45, 41, 38)


def walk(step: float = 0.35, drift: float = 0.0) -> tuple[np.ndarray, list[tuple[float, int]], list[float]]:
    """The beats, a bass on nearly all of them, and a tune that swings over it."""
    beats = 0.5 + np.cumsum([0.0, *(step * (1 + drift * np.sin(np.arange(BEATS - 1) / 9)))])
    bass = [(float(at) + 0.01 * (number % 3 - 1), SCALE[number % 8]) for number, at in enumerate(beats) if number % 11 != 7]
    bass += [(float(beats[number] + 2 / 3 * step), 41) for number in range(5, BEATS - 1, 16)]  # a skip now and then
    others = [float(beats[number] + part * step) for number in range(BEATS - 1) for part in ((0, 2 / 3) if number % 3 else (0,))]
    return beats, sorted(bass), others


@pytest.mark.parametrize("step", [0.3, 0.45, 0.6])
@pytest.mark.parametrize("drift", [0.0, 0.05])
def test_the_beat_is_where_the_bass_walks(step: float, drift: float) -> None:
    beats, bass, others = walk(step, drift)
    found = beats_of_a_walk(bass, others)
    assert found is not None
    assert all(np.abs(beats - at).min() < 0.15 * step for at in found if beats[0] <= at <= beats[-1])
    assert np.median(np.diff(found)) == pytest.approx(np.median(np.diff(beats)), rel=0.02)
    assert abs(len(found) - BEATS) <= 2


def test_other_music_is_not_counted_so() -> None:
    beats, bass, others = walk()
    straight = [*beats, *(beats + 0.5 * 0.35)]
    triplets = [*beats, *(beats + 0.35 / 3), *(beats + 0.7 / 3)]
    assert beats_of_a_walk(bass, straight) is None and beats_of_a_walk(bass, triplets) is None
    assert beats_of_a_walk(bass, list(beats)) is None  # nothing swings
    assert beats_of_a_walk([(at, 36) for at, _midi in bass], others) is None  # one note again and again
    assert beats_of_a_walk(bass[:20], others) is None and beats_of_a_walk(bass, []) is None
    slow = [(2.5 * at, midi) for at, midi in bass]
    assert beats_of_a_walk(slow, [2.5 * at for at in others]) is None  # 69 a minute, which may be halves
    wild = np.cumsum(np.random.default_rng(1).uniform(0.15, 0.7, 90))
    assert beats_of_a_walk([(float(at), SCALE[number % 8]) for number, at in enumerate(wild)], others) is None


@pytest.fixture
def duo() -> dict:
    """Chords and a walking bass at 150 a minute that begin on the third beat, with swung notes between the beats and no drums."""
    step, notes = 0.4, [(note.start + 0.8, note.end + 0.8, note.midi, note.confidence, note.source) for note in band()]
    notes += [((beat + 2 / 3) * step + 0.8, (beat + 0.95) * step + 0.8, 76 + beat % 3, 0.6, "mix_melody") for beat in range(63)]
    events = [
        {"id": f"n{number}", "startSeconds": start, "endSeconds": end, "midiNote": midi, "confidence": sure, "strength": sure, "sourceKind": source}
        for number, (start, end, midi, sure, source) in enumerate(sorted(n for n in notes if abs(n[0] / step % 1 - 0.5) > 0.01))
    ]
    return {"pitchedNoteEvents": events, "percussionEvents": []}


@pytest.mark.parametrize("record, source", [({}, None), ({"score_tempo_request": 150}, "musician")])
def test_a_draft_without_drums_follows_the_bass(duo: dict, record: dict, source: str | None) -> None:
    halves = {"beatsSeconds": [0.8 * beat for beat in range(36)], "tempoBpm": 75.0, "downbeatsSeconds": None}
    timing = score_api.score_timing("job", SimpleNamespace(), record, halves, duo)
    assert timing["tempoBpm"] == pytest.approx(150, rel=0.01) and timing["swings"] and timing.get("tempoSource") == source
    meter, _source, _chance = score_api.score_meter({"timing": timing}, duo)
    grid = score_api.score_beat_grid({"timing": timing}, duo, beats_per_measure=meter)
    starts = [seconds for seconds, place in zip(*grid.real_beats()) if place == 0 and seconds > 0.5]
    assert meter == 4 and [round((seconds - 0.8) / 0.4) % 4 for seconds in starts] == [0] * len(starts)
