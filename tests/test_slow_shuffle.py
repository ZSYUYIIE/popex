"""The beats of a slow shuffle come from its backbeat, whatever the tracker followed."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from app import score_api
from app.score_api import score_evidence_warnings
from app.slow_shuffle import slow_shuffle_beats

BEAT, BEATS = 60 / 62, 48


def seconds(places: list[float]) -> list[float]:
    return [0.7 + place * BEAT for place in sorted(places)]


SNARES, KICKS, WALK = (seconds(list(range(first, BEATS, step))) for first, step in ((1, 2), (0, 2), (0, 1)))


def hats(short: float) -> list[float]:
    return seconds([beat + place for beat in range(BEATS) for place in (0, short)])


@pytest.mark.parametrize("short", [0.62, 2 / 3, 0.78])
def test_the_backbeat_says_the_beat(short: float) -> None:
    beats, swings = slow_shuffle_beats(hats(short), SNARES, KICKS, WALK, WALK[-1] + 1.5 * BEAT)
    assert swings and np.allclose(beats[:BEATS], WALK) and beats[-1] == pytest.approx(WALK[-1] + BEAT)


def test_ghost_strokes_lost_snares_and_a_drifting_tempo_are_allowed() -> None:
    slower = lambda times: [at * (1 + at / 2000) for at in times]  # noqa: E731
    ghosts = seconds([4.7, 12.7, 20.7, 28.7, 36.7])
    snares = sorted([at for at in SNARES if at not in (SNARES[5], SNARES[12])] + ghosts)
    beats, _swings = slow_shuffle_beats(slower(hats(2 / 3)), slower(snares), slower(KICKS), slower(WALK), slower(WALK)[-1])
    assert np.allclose(beats[:BEATS], slower(WALK), atol=0.04)


def test_without_a_hi_hat_only_the_bare_beat_counts() -> None:
    strokes = sorted([*KICKS, *SNARES])
    beats, swings = slow_shuffle_beats(strokes, SNARES, KICKS, WALK, WALK[-1])
    assert not swings and np.allclose(beats, WALK)
    assert slow_shuffle_beats(sorted([*strokes, *seconds([4.7, 12.7, 20.7, 28.7])]), SNARES, KICKS, WALK, WALK[-1]) is None


def test_other_slow_songs_keep_their_beats() -> None:
    straight, triplets = (seconds([place / parts for place in range(parts * BEATS)]) for parts in (2, 3))
    for strokes in (straight, triplets):
        assert slow_shuffle_beats(strokes, SNARES, KICKS, WALK, WALK[-1]) is None
    swung = hats(2 / 3)
    assert slow_shuffle_beats(swung, SNARES, KICKS, WALK[::2], WALK[-1]) is None  # the bass leaves out every other beat
    assert slow_shuffle_beats(swung, SNARES, KICKS[::4], WALK, WALK[-1]) is None  # no kick between the snares
    assert slow_shuffle_beats(swung, SNARES[:6], KICKS, WALK, WALK[-1]) is None
    faster = lambda times: [at / 2 for at in times]  # noqa: E731
    assert slow_shuffle_beats(*map(faster, (swung, SNARES, KICKS, WALK)), WALK[-1] / 2) is None  # 124 is no slow shuffle
    random = np.random.default_rng(1)
    assert slow_shuffle_beats(swung, sorted(random.uniform(0, 45, 24).tolist()), KICKS, WALK, WALK[-1]) is None
    assert slow_shuffle_beats([], [], [], [], 0.0) is None


@pytest.mark.parametrize("unplayed", [None, 77.1])
def test_the_score_says_which_beat_it_follows(monkeypatch: pytest.MonkeyPatch, unplayed: float | None) -> None:
    hits = [*((at, "mid") for at in SNARES), *((at, "low") for at in KICKS)]
    monkeypatch.setattr(score_api, "_grid_drum_hits", lambda _raw_: (hats(0.78), hits, WALK[-1]))
    monkeypatch.setattr(score_api, "_bass_onsets", lambda _raw_: WALK)
    tracked = [0.7 + index * BEAT * 0.8 for index in range(BEATS * 5 // 4)]  # in no simple ratio, as when a tracker wanders
    timing = {"beatsSeconds": tracked, "downbeatsSeconds": tracked[::3], **({"unplayedBpm": unplayed} if unplayed else {})}
    found = score_api._at_written_speed(timing, {})
    assert found["swings"] and found["tempoBpm"] == pytest.approx(62) and np.allclose(found["beatsSeconds"][:BEATS], WALK)
    assert found["backbeatBpm"] == (unplayed or 77.5) and "unplayedBpm" not in found and found["downbeatsSeconds"] is None
    evidence = {
        "tempoConfidence": 0.9, "meterConfidence": None, "tempoStable": True, "meterSource": "drums-and-bass",
        "backbeatBpm": found["backbeatBpm"],
        "beatGrid": SimpleNamespace(tempo_bpm=62.0, mode="steady", bar_phase_source="drums", short_found=False),
        "beatsHalved": False, "percussionEventCount": 300, "beatsPerMeasure": 4, "compound": False,
    }
    warnings = score_evidence_warnings({"warnings": [], "measures": [{}]}, evidence)
    assert any("Kick and snare take turns on the beats of a slow 62" in warning for warning in warnings)
