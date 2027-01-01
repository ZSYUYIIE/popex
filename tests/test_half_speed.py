"""A slow song with a snare on every beat is written twice as fast, with the snare on every other beat (Cycle 398)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from app import score_api
from app.score_api import score_evidence_warnings
from app.steady_drums import snare_on_every_beat
from test_steady_drums import _raw

BEATS = 64


def snares(places: tuple[float, ...], every: int = 4) -> list[float]:
    """Snares at these places of every ``every`` beats, a little beside them."""
    pick = np.random.default_rng(398)
    return [bar + place + float(pick.normal(0, 0.01)) for bar in range(0, BEATS, every) for place in places]


@pytest.mark.parametrize("places", [(0, 1, 2, 3), (0.5, 1.5, 2.5, 3.5)])
def test_a_snare_on_every_beat_of_a_slow_song(places: tuple[float, ...]) -> None:
    assert snare_on_every_beat(snares(places), BEATS, 90)
    assert not snare_on_every_beat(snares(places), BEATS, 110)  # a soul beat, and 220 is no tempo


def test_punk_is_told_from_soul_by_its_kick() -> None:
    every = snares((0, 1, 2, 3))
    punk, soul = snares((0.5, 1.25, 1.5, 2.5, 3.25, 3.5)), snares((0, 1.5, 2, 2.5, 3.5))
    assert snare_on_every_beat(every, BEATS, 104, punk) and snare_on_every_beat(every, BEATS, 90, punk)
    assert snare_on_every_beat(every[::3] + every[1::3], BEATS, 104, punk)  # some are not heard
    assert not snare_on_every_beat(every, BEATS, 104, soul)
    assert not snare_on_every_beat(every, BEATS, 104, snares((0.5,)))  # a kick now and then
    assert not snare_on_every_beat(every, BEATS, 115, punk)  # 230 is no tempo
    assert not snare_on_every_beat([], BEATS, 104, punk)


def test_ghost_notes_on_the_other_beats_are_no_backbeat() -> None:
    assert not snare_on_every_beat(snares((1, 3)) + snares((0,)) + snares((0.5,), every=8), BEATS, 94)
    assert snare_on_every_beat(snares((1, 3)) + snares((0, 2))[:24], BEATS, 94)  # a few strokes are not heard


def test_other_slow_songs_stay() -> None:
    assert not snare_on_every_beat(snares((1, 3)), BEATS, 90)
    assert not snare_on_every_beat(snares((1, 2.75, 3, 3.25)), BEATS, 90)  # ghost notes around a backbeat
    assert not snare_on_every_beat(snares((0, 1, 2, 3))[:20], BEATS, 90)  # one loud part
    assert not snare_on_every_beat([], BEATS, 90) and not snare_on_every_beat([1.0] * 8, 8, 90)


def test_the_timing_and_the_notes_say_so(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(score_api, "broad_voice_for_hit", lambda kind, _confidence: (kind, True))
    beat = 60 / 90
    hits = sorted([(0.3 + place * beat, "mid") for place in snares((0.5, 1.5, 2.5, 3.5))] + [(0.3 + place * beat, "low") for place in range(BEATS)])
    timing = {"beatsSeconds": [0.3 + place * beat for place in range(BEATS)], "tempoBpm": 90.0, "downbeatsSeconds": [0.3]}
    found = score_api._at_written_speed(timing, _raw([time for time, _voice in hits], hits))
    assert found["tempoBpm"] == pytest.approx(180, abs=0.5) and found["halfSpeedBpm"] == pytest.approx(90, abs=0.2)
    assert np.diff(found["beatsSeconds"]) == pytest.approx(beat / 2, abs=0.01) and min(found["beatsSeconds"]) >= 0
    evidence = {
        "tempoConfidence": 0.9, "meterConfidence": None, "tempoStable": True, "meterSource": "drums-and-bass", "halfSpeedBpm": 90.0,
        "beatGrid": SimpleNamespace(tempo_bpm=180.0, mode="steady", bar_phase_source="drums", short_found=False),
        "beatsHalved": False, "percussionEventCount": 300, "beatsPerMeasure": 4, "compound": False,
    }
    warnings = score_evidence_warnings({"warnings": [], "measures": [{}]}, evidence)
    assert any("first followed at 90 per minute" in warning and "written at 180" in warning for warning in warnings)
