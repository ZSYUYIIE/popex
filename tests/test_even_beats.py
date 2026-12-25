"""Where the tracked beats stumble, the beat is followed at a tempo at which it runs evenly (Cycle 221)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from app import chosen_tempo
from app.beat_grid import unevenness
from app.chosen_tempo import timing_that_runs_evenly
from app.score_api import score_evidence_warnings, score_timing

RATE = 22050
EIGHTH = 60 / 84 / 2  # eighths at 84 beats per minute


def knocks(seconds: float = 24.0) -> np.ndarray:
    """Wooden knocks on every eighth, the ones on the beat louder."""
    audio = np.random.default_rng(1).normal(0, 1e-4, int(seconds * RATE))
    ring = np.exp(-np.arange(int(0.05 * RATE)) / (0.012 * RATE)) * np.sin(2 * np.pi * 900 * np.arange(int(0.05 * RATE)) / RATE)
    for index in range(int(seconds / EIGHTH) - 1):
        at = int((0.1 + index * EIGHTH) * RATE)
        audio[at : at + ring.size] += (0.9 if index % 2 == 0 else 0.5) * ring
    return audio.astype("float32")


def jumping(tempo: float = 126.0, seconds: float = 23.0) -> list[float]:
    """Beats at a wrong tempo, each on the knock nearest to it."""
    wanted = np.arange(0.1, seconds, 60 / tempo)
    return sorted({round(0.1 + round((moment - 0.1) / EIGHTH) * EIGHTH, 4) for moment in wanted})


@pytest.fixture
def settings(tmp_path):
    (tmp_path / "song").mkdir()
    sf.write(tmp_path / "song" / "analysis.wav", knocks(), RATE)
    return SimpleNamespace(exports_dir=tmp_path)


def test_even_and_uneven_beats() -> None:
    even = [index * 0.5 for index in range(40)]
    assert unevenness(even) == pytest.approx(0.0) and unevenness([1.0]) == 0.0
    # A slowly moving tempo is no stumbling.
    slowing = list(np.cumsum(0.5 + 0.002 * np.arange(60)))
    assert unevenness(slowing) < 0.01
    assert unevenness(jumping()) > 0.1


def test_stumbling_beats_are_followed_where_they_run_evenly(settings) -> None:
    timing = timing_that_runs_evenly("song", settings, {"tempoBpm": 126.0, "beatsSeconds": jumping()})
    assert timing["stumblingBpm"] > 80 and unevenness(timing["beatsSeconds"]) < 0.02
    tempo = 60 / np.median(np.diff(timing["beatsSeconds"]))
    assert min(abs(tempo / right - 1) for right in (84, 168)) < 0.03


def test_even_beats_cost_nothing_and_stay(settings, monkeypatch) -> None:
    monkeypatch.setattr(chosen_tempo, "_envelope_of", lambda *_args: pytest.fail("nothing needs to be read"))
    even = {"tempoBpm": 84.0, "beatsSeconds": [0.1 + index * 2 * EIGHTH for index in range(30)]}
    assert timing_that_runs_evenly("song", settings, even) == even
    assert timing_that_runs_evenly("song", settings, {"beatsSeconds": None}) == {"beatsSeconds": None}


def test_a_player_who_stretches_time_keeps_the_beats(settings, monkeypatch) -> None:
    chance = np.random.default_rng(5)
    rubato = {"tempoBpm": 100.0, "beatsSeconds": list(np.cumsum(chance.normal(0.6, 0.05, 36)))}
    loose = {"tempoBpm": 75.0, "beatsSeconds": list(np.cumsum(chance.normal(0.8, 0.066, 28)))}
    monkeypatch.setattr(chosen_tempo, "_timing_at", lambda *_args: loose)
    assert timing_that_runs_evenly("song", settings, rubato) == rubato


def test_weak_attacks_are_no_beat(settings, monkeypatch) -> None:
    # Even, but between the knocks.
    between = {"tempoBpm": 84.0, "beatsSeconds": [0.1 + (index * 2 + 0.5) * EIGHTH for index in range(30)]}
    monkeypatch.setattr(chosen_tempo, "_timing_at", lambda *_args: between)
    tracked = {"tempoBpm": 126.0, "beatsSeconds": jumping()}
    assert timing_that_runs_evenly("song", settings, tracked) == tracked


def test_without_the_recording_the_tracked_beats_stand(tmp_path) -> None:
    tracked = {"tempoBpm": 126.0, "beatsSeconds": jumping()}
    assert timing_that_runs_evenly("song", SimpleNamespace(exports_dir=tmp_path), tracked) == tracked


def test_a_musicians_choice_comes_first_and_a_note_names_the_tempo(settings) -> None:
    raw = {"percussionEvents": [], "pitchedNoteEvents": []}
    tracked = {"tempoBpm": 126.0, "beatsSeconds": jumping()}
    assert score_timing("song", settings, {}, tracked, raw)["stumblingBpm"]
    assert "stumblingBpm" not in score_timing("song", settings, {"score_tempo_request": 126}, tracked, raw)
    evidence = {
        "tempoConfidence": 0.8, "meterConfidence": None, "tempoStable": True, "meterSource": "drums-and-bass", "misheardBpm": None,
        "stumblingBpm": 126.2, "beatGrid": SimpleNamespace(tempo_bpm=84.4, mode="steady", bar_phase_source="drums", lead_in_beats=0),
        "beatsHalved": False, "percussionEventCount": 0, "beatsPerMeasure": 4, "compound": False,
    }
    assert any("first followed at 126 per minute" in item and "written at 84" in item for item in score_evidence_warnings({"warnings": []}, evidence))
