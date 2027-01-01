"""Where the tracked beats fit no drum hit at all, the hits say the tempo."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from app import score_api
from app.score_api import score_evidence_warnings
from app.steady_drums import beats_of_the_hits
from test_steady_drums import _raw

BPM, FIRST, BEATS = 96.0, 0.4, 104


def song(moving: float = 0.0) -> tuple[np.ndarray, list[float], list[tuple[float, str]], list[float]]:
    """The beats, all hits, kicks and snares, and notes of a groove in sixteenths whose tempo may move a little."""
    pick = np.random.default_rng(375)
    numbers = np.arange(BEATS + 1)
    beats = FIRST + numbers * 60 / BPM + moving * np.sin(numbers / 16)
    at = lambda place: float(np.interp(place, numbers, beats) + pick.normal(0, 0.005))  # noqa: E731
    bars = range(0, BEATS, 4)
    hits = [(at(bar + place), "low") for bar in bars for place in (0, 0.75, 2.25, 2.5)] + [(at(bar + place), "mid") for bar in bars for place in (1, 3)]
    onsets = sorted([time for time, _voice in hits] + [at(place) for place in np.arange(0, BEATS - 0.1, 0.25)])
    return beats, onsets, sorted(hits), [at(bar + place) for bar in bars for place in (0, 1, 2, 2.75, 3)]


@pytest.mark.parametrize("moving", [0.0, 0.12])
@pytest.mark.parametrize("ratio", [4 / 3, 5 / 4, 3 / 4, 1.19])
def test_the_played_tempo_is_found(ratio: float, moving: float) -> None:
    beats, onsets, hits, notes = song(moving)
    tracked = np.arange(beats[0] + 0.1, beats[-1], 60 / (BPM * ratio))
    found, bpm = beats_of_the_hits(tracked, onsets, hits, notes)
    assert bpm == pytest.approx(BPM, rel=0.01)
    places = np.interp(found, beats, np.arange(len(beats)))
    assert np.abs(places - np.round(places)).max() < 0.12 and np.diff(np.round(places)).tolist() == [1] * (len(found) - 1)


@pytest.mark.parametrize("ratio", [1, 2])
def test_beats_that_fit_stay(ratio: float) -> None:
    beats, onsets, hits, notes = song(0.12)
    tracked = np.interp(np.arange(0, BEATS, 1 / ratio), np.arange(len(beats)), beats)
    assert beats_of_the_hits(tracked, onsets, hits, notes) is None


def rough(bpm: float, backbeat: bool) -> tuple[np.ndarray, list[float], list[tuple[float, str]], list[float]]:
    """Beats, hits and notes of fast double kicks whose places are heard roughly, with or without snares on every other beat."""
    pick = np.random.default_rng(396)
    beats = FIRST + np.arange(BEATS + 1) * 60 / bpm
    at = lambda place: float(np.interp(place, np.arange(BEATS + 1), beats) + pick.normal(0, 0.018))  # noqa: E731
    places = np.arange(1, BEATS, 2) if backbeat else pick.choice(np.arange(0, BEATS, 0.25), BEATS // 2, replace=False)
    kicks = [(at(place), "low") for place in np.arange(0, BEATS, 0.25) if pick.random() < 0.6]
    hits = sorted(kicks + [(at(place), "mid") for place in places])
    return beats, [time for time, _voice in hits], hits, [at(place) for place in range(BEATS)]


@pytest.mark.parametrize("bpm", [172.0, 184.0])
def test_fast_hits_heard_roughly_need_a_backbeat(bpm: float) -> None:
    beats, onsets, hits, notes = rough(bpm, True)
    tracked = np.arange(0.5, beats[-1], 90 / bpm)
    found, heard = beats_of_the_hits(tracked, onsets, hits, notes)
    assert heard == pytest.approx(bpm, rel=0.01)
    places = np.interp(found, beats, np.arange(len(beats)))
    assert np.abs(places - np.round(places)).max() < 0.15
    _beats, onsets, hits, notes = rough(bpm, False)
    assert beats_of_the_hits(tracked, onsets, hits, notes) is None


def test_hits_that_keep_no_time_say_nothing() -> None:
    beats, onsets, hits, notes = song()
    tracked = np.arange(0.5, beats[-1], 0.47)
    loose = sorted(np.random.default_rng(1).uniform(0.4, beats[-1], len(onsets)))
    assert beats_of_the_hits(tracked, loose, hits, notes) is None
    assert beats_of_the_hits(tracked, onsets[:30], hits[:10], notes) is None  # too few
    assert beats_of_the_hits([], onsets, hits, notes) is None and beats_of_the_hits([1.0] * 20, onsets, hits, notes) is None


def test_the_timing_and_the_notes_say_so(monkeypatch: pytest.MonkeyPatch) -> None:
    beats, onsets, hits, _notes = song()
    monkeypatch.setattr(score_api, "broad_voice_for_hit", lambda kind, _confidence: (kind, True))
    tracked = np.arange(0.5, beats[-1], 60 / 128).tolist()
    timing = {"beatsSeconds": tracked, "tempoBpm": 128.0, "downbeatsSeconds": [0.5]}
    found = score_api._timing_of_the_beats("job", SimpleNamespace(), {}, timing, _raw(onsets, hits))
    assert found["tempoBpm"] == pytest.approx(BPM, abs=0.2) and found["unplayedBpm"] == pytest.approx(128, abs=0.1)
    assert found["downbeatsSeconds"] is None and timing["beatsSeconds"] == tracked
    evidence = {
        "tempoConfidence": 0.9, "meterConfidence": None, "tempoStable": True, "meterSource": "drums-and-bass", "unplayedBpm": 128.0,
        "beatGrid": SimpleNamespace(tempo_bpm=BPM, mode="steady", bar_phase_source="drums", short_found=False),
        "beatsHalved": False, "percussionEventCount": 300, "beatsPerMeasure": 4, "compound": False,
    }
    warnings = score_evidence_warnings({"warnings": [], "measures": [{}]}, evidence)
    assert any("first followed at 128 per minute" in warning and "keep 96" in warning for warning in warnings)
