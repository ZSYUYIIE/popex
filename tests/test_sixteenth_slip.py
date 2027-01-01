"""A beat that glides onto the sixteenth beside it is put back where the groove lies (Cycle 383)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from app import score_api
from app.score_api import score_evidence_warnings
from app.sixteenth_slip import beats_in_the_groove
from test_steady_drums import _raw

BARS, BEATS = 24, 96
SNARE = [4 * bar + place for bar in range(BARS) for place in (1.0, 2.75, 3.0)]
KICK = [4 * bar + place for bar in range(BARS) for place in (0.0, 1.5, 1.75, 2.5)]
NOTES = [4 * bar + place for bar in range(BARS) for place in (0.0, 0.75, 1.5, 2.25, 2.5, 3.25, 3.5)]
SONG = (SNARE, KICK, [], NOTES)


def slid(places: list[float], first: float, last: float, by: float) -> list[float]:
    """Where these places lie when the tracked beats are ``by`` too early from ``first`` to ``last``."""
    return [place + by if first <= place < last else place for place in places]


@pytest.mark.parametrize("by", [0.25, -0.25])
def test_a_glide_is_undone(by: float) -> None:
    found = beats_in_the_groove([slid(voice, 32, 64, by) for voice in SONG], 0, BEATS)
    assert found is not None
    beats = np.array(found)
    assert beats[(beats > 42) & (beats < 54)] % 1 == pytest.approx(by % 1, abs=0.02)
    for outside in (beats[beats < 26], beats[(beats > 70) & (beats < 95)]):
        assert np.abs((outside + 0.5) % 1 - 0.5).max() < 0.02
    assert np.diff(beats).min() > 0.9 and np.diff(beats).max() < 1.1  # no beat is much longer than the others


def test_most_of_a_song_may_lie_beside_the_beat() -> None:
    """The snare says which side is the beat, however long the tracker stayed on the other one."""
    found = beats_in_the_groove([slid(voice, 24, BEATS + 1, 0.25) for voice in SONG], 0, BEATS)
    assert found is not None
    beats = np.array(found)
    assert beats[(beats > 40) & (beats < 90)] % 1 == pytest.approx(0.25, abs=0.02)
    assert np.abs((beats[beats < 16] + 0.5) % 1 - 0.5).max() < 0.02


def test_right_beats_stay() -> None:
    assert beats_in_the_groove(SONG, 0, BEATS) is None
    fill = [*SNARE, *(40 + place / 4 for place in range(16))]
    assert beats_in_the_groove((fill, KICK, [], NOTES), 0, BEATS) is None
    other_part = [place for place in NOTES if place < 48] + [place + 0.25 for place in NOTES if place >= 48]
    assert beats_in_the_groove((SNARE, KICK, [], other_part), 0, BEATS) is None  # the drums go on as before


def test_too_little_is_heard() -> None:
    assert beats_in_the_groove(([], [], [], slid(NOTES, 32, 64, 0.25)), 0, BEATS) is None
    assert beats_in_the_groove(([], [], [], []), 0, 0) is None
    assert beats_in_the_groove([[place for place in voice if place < 24] for voice in SONG], 0, 24) is None


def test_the_timing_follows_the_groove(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(score_api, "broad_voice_for_hit", lambda kind, _confidence: (kind, True))
    at = lambda place: 0.5 + place * 0.5  # noqa: E731
    hits = sorted([(at(place), "mid") for place in slid(SNARE, 32, 64, 0.25)] + [(at(place), "low") for place in slid(KICK, 32, 64, 0.25)])
    timing = {"beatsSeconds": [at(place) for place in range(BEATS + 1)], "tempoBpm": 120.0, "downbeatsSeconds": [0.5]}
    monkeypatch.setattr(score_api, "_followed_beats", lambda _job, _settings, followed, _raw: followed)
    found = score_api._timing_of_the_beats("job", SimpleNamespace(), {}, timing, _raw([time for time, _voice in hits], hits))
    assert found["slidOneSixteenth"] and found["downbeatsSeconds"] is None
    beats = (np.array(found["beatsSeconds"]) - 0.5) / 0.5
    assert beats[(beats > 42) & (beats < 54)] % 1 == pytest.approx(0.25, abs=0.05)
    assert timing["beatsSeconds"][40] == at(40)  # the saved analysis stays as it is


def test_the_notes_say_so() -> None:
    evidence = {
        "tempoConfidence": 0.9, "meterConfidence": None, "tempoStable": True, "meterSource": "drums-and-bass", "slidOneSixteenth": True,
        "beatGrid": SimpleNamespace(tempo_bpm=112.0, mode="steady", bar_phase_source="drums", short_found=False),
        "beatsHalved": False, "percussionEventCount": 300, "beatsPerMeasure": 4, "compound": False,
    }
    warnings = score_evidence_warnings({"warnings": [], "measures": [{}]}, evidence)
    assert any("slid onto a sixteenth" in warning for warning in warnings)
