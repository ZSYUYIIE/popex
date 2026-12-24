"""Where the tracked beat slips against steady drums, the bars follow the drums (Cycle 195)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from app import score_api
from app.score_api import score_evidence_warnings
from app.steady_drums import steady_beats

BPM, FIRST = 125.0, 0.37
PERIOD = 60 / BPM


def drums(beats: int = 160, first: float = FIRST, period: float = PERIOD) -> tuple[list[float], list[tuple[float, str]]]:
    """Kick on 1 and 3, snare on 2 and 4, hi-hats in eighths, played a few milliseconds loosely."""
    pick = np.random.default_rng(195)
    loose = lambda beat: first + beat * period + float(pick.normal(0, 0.004))  # noqa: E731
    hits = [(loose(beat), "low" if beat % 2 == 0 else "mid") for beat in range(beats)]
    return sorted([time for time, _voice in hits] + [loose(step + 0.5) for step in range(beats)]), hits


def slipping(beats: int = 154) -> list[float]:
    """A tracker that counts 120 and jumps ahead whenever it is a third of a beat behind."""
    times, time = [], FIRST
    for _beat in range(beats):
        times.append(time)
        time += 60 / 120
        behind = (time - FIRST) / PERIOD
        if abs(behind - round(behind)) > 0.33:
            time = FIRST + round(behind) * PERIOD - 0.08
    return times


def test_the_drums_give_the_beat_when_the_tracked_one_slips() -> None:
    onsets, hits = drums()
    beats, bpm = steady_beats(slipping(), onsets, hits)
    assert bpm == pytest.approx(BPM, abs=0.05)
    places = (np.array(beats) - FIRST) / PERIOD
    assert np.abs(places - np.round(places)).max() < 0.03 and np.allclose(np.diff(beats), PERIOD, atol=1e-3)
    assert beats[0] <= slipping()[0] + PERIOD and beats[-1] >= slipping()[-1] - PERIOD


def test_a_beat_that_holds_stays_as_it_is() -> None:
    onsets, hits = drums()
    good = [FIRST + beat * PERIOD for beat in range(158)]
    assert steady_beats(good, onsets, hits) is None
    # Also when the tracker counts eighths, or wavers by a hundredth of a second.
    assert steady_beats([FIRST + step * PERIOD / 2 for step in range(316)], onsets, hits) is None
    assert steady_beats([time + 0.01 * np.sin(index) for index, time in enumerate(good)], onsets, hits) is None
    # One that wavers more gets the same beats, only steady.
    beats, _bpm = steady_beats([time + 0.03 * np.sin(index) for index, time in enumerate(good)], onsets, hits)
    assert np.abs(np.array(beats)[: len(good)] - good).max() < 0.03


def test_a_song_that_moves_keeps_its_tracked_beats() -> None:
    # The band waits for most of a beat in the middle; the tracker follows.
    first, second = drums(80), drums(80, first=FIRST + 80.6 * PERIOD)
    onsets, hits = first[0] + second[0], first[1] + second[1]
    tracked = [FIRST + beat * PERIOD for beat in range(80)] + [FIRST + (80.6 + beat) * PERIOD for beat in range(80)]
    assert steady_beats(tracked, onsets, hits) is None
    # A drummer who drifts plays on no steady grid.
    drift = lambda time: time + 0.4 * np.sin(time / 9)  # noqa: E731
    onsets, hits = drums()
    assert steady_beats(slipping(), [drift(time) for time in onsets], [(drift(time), voice) for time, voice in hits]) is None


def test_too_little_to_go_by() -> None:
    onsets, hits = drums()
    assert steady_beats([], onsets, hits) is None and steady_beats(slipping()[:10], onsets, hits) is None
    assert steady_beats(slipping(), onsets[:20], hits[:10]) is None
    # Hi-hats alone do not say which sixteenth is the beat.
    assert steady_beats(slipping(), onsets, []) is None


def _raw(onsets, hits) -> dict:
    named = dict(hits)
    kinds = {"low": "low_drum", "mid": "mid_drum"}
    return {
        "warnings": [], "pitchedNoteEvents": [],
        "percussionEvents": [
            {"timeSeconds": time, "hits": [{"kind": kinds[named[time]], "confidence": 0.9}] if time in named else []} for time in onsets
        ],
    }


def test_the_timing_says_so_and_a_chosen_tempo_is_mended_too(monkeypatch: pytest.MonkeyPatch) -> None:
    onsets, hits = drums()
    monkeypatch.setattr(score_api, "broad_voice_for_hit", lambda kind, _confidence: (kind, True))
    timing = {"beatsSeconds": slipping(), "tempoBpm": 120.2, "downbeatsSeconds": [0.4]}
    found = score_api._timing_of_the_beats("job", SimpleNamespace(), {}, timing, _raw(onsets, hits))
    assert found["slippingBeat"] and found["tempoBpm"] == pytest.approx(BPM, abs=0.05) and found["downbeatsSeconds"] is None
    assert timing["beatsSeconds"] == slipping()  # the saved analysis stays as it is

    monkeypatch.setattr(score_api, "stored_tempo_request", lambda _record: 125)
    monkeypatch.setattr(score_api, "chosen_timing", lambda *_args: {**timing, "tempoSource": "musician", "dottedBeat": False})
    chosen = score_api._timing_of_the_beats("job", SimpleNamespace(), {}, timing, _raw(onsets, hits))
    assert chosen["tempoSource"] == "musician" and np.allclose(np.diff(chosen["beatsSeconds"]), PERIOD, atol=1e-3)


def test_the_note_says_what_the_bars_follow() -> None:
    evidence = {
        "tempoConfidence": 0.9, "meterConfidence": None, "tempoStable": True, "meterSource": "drums-and-bass", "slippingBeat": True,
        "beatGrid": SimpleNamespace(tempo_bpm=125.0, mode="steady", bar_phase_source="drums", short_found=False),
        "beatsHalved": False, "percussionEventCount": 300, "beatsPerMeasure": 4, "compound": False,
    }
    warnings = score_evidence_warnings({"warnings": [], "measures": [{}]}, evidence)
    assert any("The drums keep a steady 125 per minute" in warning for warning in warnings)
