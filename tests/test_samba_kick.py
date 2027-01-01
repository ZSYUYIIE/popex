"""The kick of a samba and of a bossa nova says where the beat is (Cycle 405)."""

from __future__ import annotations

import numpy as np
import pytest

from app import score_api
from app.samba_kick import beat_of_the_kick
from test_steady_drums import _raw

BEATS = 64


def kicks(places: tuple[float, ...], every: int, after: float = 0.0) -> list[float]:
    """Kicks at these places of every ``every`` beats, a little beside them, where the beat lies ``after`` the first pulse."""
    pick = np.random.default_rng(405)
    found = [start + place + after + float(pick.normal(0, 0.01)) for start in range(0, BEATS, every) for place in places]
    return [place for place in found if 0 <= place <= BEATS - 1]


@pytest.mark.parametrize("after", [0, 0.25, 0.5, 0.75])
def test_the_later_of_two_close_kicks_is_the_beat(after: float) -> None:
    assert beat_of_the_kick(kicks((0, 0.75), 1, after), BEATS) == (after, 1)
    assert beat_of_the_kick(kicks((0, 1.5), 2, 2 * after), BEATS) == (2 * after, 2)


def test_other_kicks_say_nothing() -> None:
    for places, every in (((0,), 1), ((0, 2), 4), ((0, 0.5), 1), ((0, 0.25, 0.5, 0.75), 1), ((0, 1.75, 2), 4), ((0, 1.5, 2, 2.5), 4)):
        assert beat_of_the_kick(kicks(places, every), BEATS) is None, places
    assert beat_of_the_kick([], BEATS) is None and beat_of_the_kick([0, 0.75, 1], 2) is None


@pytest.mark.parametrize("bpm, written", [(100, 100), (70, 140)])
@pytest.mark.parametrize("after", [0.25, 0.5])
def test_beats_beside_the_kick_are_moved(monkeypatch: pytest.MonkeyPatch, bpm: float, written: float, after: float) -> None:
    """At 70 it is a bossa nova that was followed at half its speed."""
    monkeypatch.setattr(score_api, "broad_voice_for_hit", lambda kind, _confidence: (kind, True))
    at = lambda place: 0.3 + place * 60 / bpm  # noqa: E731
    hits = sorted([(at(place), "low") for place in kicks((0, 0.75), 1, after)] + [(at(place + after), "mid") for place in range(1, BEATS - 2, 2)])
    timing = {"beatsSeconds": [at(place) for place in range(BEATS)], "tempoBpm": bpm, "downbeatsSeconds": [0.3]}
    found = score_api._at_written_speed(timing, _raw([time for time, _voice in hits], hits))
    assert found["tempoBpm"] == pytest.approx(written, abs=0.5) and found["downbeatsSeconds"] is None
    places = (np.asarray(found["beatsSeconds"]) - at(after)) * written / 60
    assert np.abs(places - np.round(places)).max() < 0.03 and np.diff(places) == pytest.approx(1, abs=0.02)


def test_beats_on_the_kick_stay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(score_api, "broad_voice_for_hit", lambda kind, _confidence: (kind, True))
    at = lambda place: 0.3 + place * 0.6  # noqa: E731
    hits = sorted([(at(place), "low") for place in kicks((0, 0.75), 1)] + [(at(place), "mid") for place in range(1, BEATS, 2)])
    timing = {"beatsSeconds": [at(place) for place in range(BEATS)], "tempoBpm": 100.0, "downbeatsSeconds": [0.3]}
    found = score_api._at_written_speed(timing, _raw([time for time, _voice in hits], hits))
    assert found["beatsSeconds"] == timing["beatsSeconds"] and found["downbeatsSeconds"] == [0.3]
