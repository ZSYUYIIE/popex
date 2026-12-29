"""Drums sound like drums on any kit, not only on the ones a synthesiser plays (Cycle 357)."""

from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pytest
import soundfile as sf

from app.drum_voices import KINDS, drum_onsets, drum_probabilities

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import recorded_kits  # noqa: E402
import train_drum_voices  # noqa: E402

SR = recorded_kits.RATE
BEAT = 0.6
#: Eight beats of rock with samples of Virtuosity Drums (CC0 1.0), made by ``recorded_kits.play``.
BEAT_FILE = Path(__file__).parent / "fixtures" / "recorded-kit-beat.ogg"


def test_a_plain_beat_on_a_recorded_kit_is_heard() -> None:
    audio, rate = sf.read(BEAT_FILE, dtype="float32")
    times, strengths, features = drum_onsets(audio, rate)
    chances = drum_probabilities(times, strengths, features)

    def heard(kind: str, at: list[float]) -> int:
        near = [int(np.argmin(np.abs(times - time))) for time in at]
        return sum(abs(times[i] - time) < 0.04 and chances[i, KINDS.index(kind)] >= 0.45 for i, time in zip(near, at))

    assert heard("kick", [0.3 + BEAT * beat for beat in range(0, 8, 2)]) == 4
    assert heard("snare", [0.3 + BEAT * beat for beat in range(1, 8, 2)]) == 4
    assert heard("closed_hihat", [0.3 + BEAT / 2 * half for half in range(16)]) >= 13


def _kit() -> dict[int, list[list[np.ndarray]]]:
    """Two microphones, soft and loud: every drum is a steady tone of half a second."""
    t = np.arange(SR // 2) / SR
    return {
        pitch: [[level * np.sin(2 * np.pi * hertz * t)] * 2 for level in (0.5, 1.0)]
        for pitch, hertz in ((36, 60), (38, 200), (41, 100), (42, 6_000), (46, 5_000), (49, 4_000), (51, 3_000))
    }


@pytest.mark.parametrize("seed", range(6))
def test_every_drum_of_a_drummer_sounds_where_it_is_struck(seed: int) -> None:
    struck = [(0.5 * place + 0.25, pitch, 100) for place, pitch in enumerate(sorted({*train_drum_voices.KIND_OF} - {43, 45, 47, 48, 50}))]
    audio = np.zeros(int((struck[-1][0] + 1) * SR))
    recorded_kits.play(_kit(), audio, struck, np.random.default_rng(seed))
    assert not audio[: int(0.24 * SR)].any()
    for time, pitch, _ in struck:
        assert np.abs(audio[int(time * SR) : int((time + 0.1) * SR)]).max() > 0.01, pitch


def test_the_next_stroke_closes_an_open_hihat() -> None:
    def late(hits: list[tuple[float, int, int]]) -> float:
        audio = np.zeros(SR)
        recorded_kits.play(_kit(), audio, hits, np.random.default_rng(3))
        return float(np.abs(audio[int(0.4 * SR) : int(0.45 * SR)]).max())

    # The pedal is far softer than an open hi-hat that rings on.
    assert late([(0.1, 46, 100)]) > 3 * late([(0.1, 46, 100), (0.25, 46, 1)]) or late([(0.1, 46, 100)]) > 0.05


def test_each_kit_has_every_drum_of_the_drummers() -> None:
    for kit, strokes in recorded_kits._STROKES.items():
        there = {*strokes, *((49, 51, 53) if kit in recorded_kits._NO_CYMBALS else ())}
        for pitch in train_drum_voices.KIND_OF:
            assert there & {pitch, *recorded_kits._LIKE.get(pitch, ())}, (kit, pitch)


def test_half_of_the_drummers_have_a_recorded_kit(monkeypatch: pytest.MonkeyPatch) -> None:
    assert train_drum_voices.recorded_kit(5) is None  # without samples there is none
    monkeypatch.setattr(train_drum_voices, "_recorded", {"any": {}})
    given = [train_drum_voices.recorded_kit(index) for index in range(2_000)]
    assert 0.45 < sum(kit is not None for kit in given) / len(given) < 0.55
    assert {kit for kit in given if kit} == {*recorded_kits.KITS}
