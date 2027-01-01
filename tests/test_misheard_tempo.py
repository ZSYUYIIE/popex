"""A tempo the drums contradict is followed again at the one they support (Cycle 92)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from app import chosen_tempo
from app.beat_grid import is_better_tempo, is_misheard_tempo, tempo_fit
from app.chosen_tempo import timing_the_drums_support
from app.score_api import score_evidence_warnings, score_timing

BEAT = 0.6  # 100 beats per minute


def beats(step: float, seconds: float = 48.0) -> list[float]:
    return [index * step for index in range(int(seconds / step))]


# Snares on beats 2 and 4, notes on syncopated sixteenths.
SNARES = [((2 * index + 1) * BEAT, "mid") for index in range(38)]
STARTS = sorted((bar * 4 + place) * BEAT for bar in range(19) for place in (0, 0.75, 1.5, 2.25, 2.5, 3.25, 3.75))
WRONG = BEAT * 3 / 4  # four beats counted where three are played


def test_the_two_signs_of_a_misheard_tempo() -> None:
    right = tempo_fit(beats(BEAT), drum_hits=SNARES, starts=STARTS)
    wrong = tempo_fit(beats(WRONG), drum_hits=SNARES, starts=STARTS)
    assert right[0] == 1.0 and right[1] == 0.0 and not is_misheard_tempo(right)
    assert wrong[0] < 0.35 and wrong[1] > 0.3 and is_misheard_tempo(wrong)
    assert is_better_tempo(right, wrong) and not is_better_tempo(wrong, wrong)


def test_swing_and_odd_bars_are_not_misheard() -> None:
    swing = sorted((beat + place) * BEAT for beat in range(76) for place in (0, 2 / 3))
    assert not is_misheard_tempo(tempo_fit(beats(BEAT), drum_hits=SNARES, starts=swing))  # thirds, but a backbeat
    five = [((5 * bar + place) * BEAT, "mid") for bar in range(15) for place in (2, 3.5)]
    straight = [index * BEAT / 2 for index in range(150)]
    fit = tempo_fit(beats(BEAT), drum_hits=five, starts=straight)
    assert fit[1] == 0.0 and not is_misheard_tempo(fit)  # no backbeat, but nothing on thirds
    assert tempo_fit(beats(BEAT), drum_hits=SNARES[:15], starts=STARTS) is None  # too few snares to tell
    assert not is_misheard_tempo(None) and not is_better_tempo(None, (0.2, 0.4))


@pytest.fixture
def job(tmp_path, monkeypatch):
    folder = tmp_path / "song"
    folder.mkdir()
    sf.write(folder / "analysis.wav", np.zeros(2205, dtype="float32"), 22050)
    followed: list[float] = []

    def follow(_path, _modified, _size, bpm, _spans=()):
        followed.append(bpm)
        step = min((BEAT, BEAT / 2, WRONG), key=lambda value: abs(60 / value - bpm))
        return {"tempoBpm": 60 / step, "beatsSeconds": beats(step), "tempoConfidence": 0.8}

    monkeypatch.setattr(chosen_tempo, "_timing_at", follow)
    return SimpleNamespace(exports_dir=tmp_path), followed


def test_the_beat_is_followed_where_the_snare_repeats(job) -> None:
    settings, followed = job
    tracked = {"tempoBpm": 60 / WRONG, "beatsSeconds": beats(WRONG)}
    timing = timing_the_drums_support("song", settings, tracked, drum_hits=SNARES, starts=STARTS)
    # The snare also repeats at twice the tempo; the slower count is written.
    assert timing["tempoBpm"] == pytest.approx(100) and timing["tempoSource"] == "drums"
    assert timing["misheardBpm"] == pytest.approx(133.3) and len(followed) == 3
    followed.clear()
    fine = {"tempoBpm": 100.0, "beatsSeconds": beats(BEAT)}
    assert timing_the_drums_support("song", settings, fine, drum_hits=SNARES, starts=STARTS) == fine
    assert not followed  # a tempo that fits costs nothing


def test_without_the_recording_the_tracked_beats_stand(tmp_path) -> None:
    tracked = {"tempoBpm": 60 / WRONG, "beatsSeconds": beats(WRONG)}
    settings = SimpleNamespace(exports_dir=tmp_path)
    assert timing_the_drums_support("song", settings, tracked, drum_hits=SNARES, starts=STARTS) == tracked


def _raw() -> dict:
    return {
        "percussionEvents": [],
        "pitchedNoteEvents": [
            {"startSeconds": start, "endSeconds": start + 0.1, "midiNote": 60, "confidence": 0.7, "sourceKind": "other"}
            for start in STARTS
        ],
    }


def test_a_musicians_choice_comes_first(job, monkeypatch) -> None:
    settings, _followed = job
    monkeypatch.setattr("app.score_api._grid_drum_hits", lambda _raw: ([second for second, _voice in SNARES], SNARES, 48.0))
    tracked = {"tempoBpm": 60 / WRONG, "beatsSeconds": beats(WRONG)}
    assert score_timing("song", settings, {}, tracked, _raw())["tempoSource"] == "drums"
    assert score_timing("song", settings, {"score_tempo_request": 133}, tracked, _raw())["tempoSource"] == "musician"
    assert score_timing("song", settings, {"score_meter_request": "6/8"}, tracked, _raw()) == tracked


def test_the_score_says_the_tempo_was_changed() -> None:
    evidence = {
        "tempoConfidence": 0.8, "meterConfidence": None, "tempoStable": True, "meterSource": "drums-and-bass",
        "misheardBpm": 133.3, "beatGrid": SimpleNamespace(tempo_bpm=100.2, mode="steady", bar_phase_source="drums", lead_in_beats=0),
        "beatsHalved": False, "percussionEventCount": 0, "beatsPerMeasure": 4, "compound": False,
    }
    warnings = score_evidence_warnings({"warnings": []}, evidence)
    assert any("first followed at 133 per minute" in item and "at 100 it does" in item for item in warnings)
