"""The kick of a samba and of a bossa nova says where the beat is (Cycle 405)."""

from __future__ import annotations

import numpy as np
import pytest

from app import score_api
from app.samba_kick import beat_of_the_kick, kick_beside, kick_on_every_beat
from app.swung_beats import SwungBeats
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


def dance(after: float, *, on: float = 0.0) -> list[float]:
    """A kick on every beat, ``after`` the pulse, and on every pulse with the chance ``on``."""
    pick = np.random.default_rng(454)
    return sorted([*kicks((0,), 1, after), *(float(beat) for beat in range(BEATS) if pick.random() < on)])


def test_a_kick_between_nearly_all_beats_is_the_beat() -> None:
    assert kick_beside(dance(0.5), BEATS) == 0.5 and kick_beside(dance(0.5, on=0.2), BEATS) == 0.5
    assert kick_beside(dance(0), BEATS) is None and kick_beside(dance(0.5)[:10], 10) is None
    assert kick_beside(dance(0.5, on=0.6), BEATS) is None  # metal, where a cymbal hides some kicks on the beat
    assert kick_beside(kicks((0, 1.5, 2.5), 4), BEATS) is None and kick_beside([], BEATS) is None


@pytest.mark.parametrize("after", [0.25, 0.75])
def test_a_kick_a_sixteenth_beside_the_beats_is_the_beat(after: float) -> None:
    assert kick_beside(dance(after), BEATS) == after
    assert kick_beside(kicks((0,), 2, after), BEATS) is None  # on every other beat it is a syncopation


def test_claps_say_which_of_two_kicks_is_the_beat() -> None:
    both, claps = sorted([*dance(0.5), *dance(0)]), [place + 0.5 for place in range(1, BEATS - 1, 2)]
    assert kick_beside(both, BEATS) is None and kick_beside(both, BEATS, claps) == 0.5
    assert kick_beside(both, BEATS, [place - 0.5 for place in claps]) is None and kick_beside(both, BEATS, claps[:6]) is None


def test_hi_hats_do_not_move_beats_from_the_kick(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(score_api, "broad_voice_for_hit", lambda kind, _confidence: (kind, True))
    monkeypatch.setattr(score_api, "swung_beats", lambda *_heard: SwungBeats(tuple(beat + 1 / 3 for beat in range(BEATS - 1)), 1.0, True))
    at = lambda place: 0.3 + place * 0.48  # noqa: E731
    timing = {"beatsSeconds": [at(place) for place in range(BEATS)], "tempoBpm": 125.0, "downbeatsSeconds": None}
    for every, stays in ((1, True), (2, False)):
        low = [(at(place), "low") for place in kicks((0,), every)]
        found = score_api._at_written_speed(timing, _raw([time for time, _voice in low], low))
        assert (found["beatsSeconds"] == timing["beatsSeconds"]) is stays
    assert kick_on_every_beat(dance(0), BEATS) and not kick_on_every_beat(kicks((0,), 2), BEATS)


def test_dance_music_is_written_on_its_kick(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(score_api, "broad_voice_for_hit", lambda kind, _confidence: (kind, True))
    at = lambda place: 0.3 + place * 60 / 125  # noqa: E731
    # An open hi-hat on every other tracked beat is heard as a snare.
    hits = sorted([(at(place), "low") for place in dance(0.5)] + [(at(place), "mid") for place in range(1, BEATS, 2)])
    timing = {"beatsSeconds": [at(place) for place in range(BEATS)], "tempoBpm": 125.0, "downbeatsSeconds": [0.3], "meter": 3, "meterConfidence": 0.4}
    found = score_api._at_written_speed(timing, _raw([time for time, _voice in hits], hits))
    places = (np.asarray(found["beatsSeconds"]) - at(0.5)) * 125 / 60
    assert np.abs(places - np.round(places)).max() < 0.03 and found["tempoBpm"] == pytest.approx(125) and found["meter"] is None
