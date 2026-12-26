"""A covered kick is known by the clear kicks around it (Cycle 137)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import random

import numpy as np
import pytest

from app import drum_voices
from app.drum_voices import FEATURE_COUNT, KINDS, second_signs
from app.percussion_transcription import _MIN_IN_MIX
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node

ROOT = Path(__file__).resolve().parents[1]
BEAT, KICK = 0.5, KINDS.index("kick")
NEEDED = _MIN_IN_MIX[0]
REPEATS = 15  # the first columns: what sounds half a beat, a beat and a bar away


def heard(missing: int, bars: int = 8, steady: bool = True) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Eighths of hi-hats, a kick on 1 and 3 and a snare on 2 and 4, with one kick hardly heard."""
    times = 0.3 + np.arange(bars * 8) * BEAT / 2
    alone = np.zeros((len(times), len(KINDS)))
    alone[:, KINDS.index("closed_hihat")] = 0.9
    for beat in range(bars * 4):
        alone[beat * 2, KINDS.index("snare") if beat % 2 else KICK] = 0.95 if steady else 0.02
    alone[missing, KICK] = 0.15
    # Hits of one drum sound alike, and the hidden kick half like the others.
    sounds = np.random.default_rng(3).normal(size=(len(KINDS), FEATURE_COUNT))
    features = sounds[alone.argmax(axis=1)]
    if missing % 8 in (0, 4) and steady:
        features[missing] = (sounds[KICK] + sounds[KINDS.index("closed_hihat")]) / 2
    return times, np.full(len(times), 0.8), features, alone


def chances(*onsets: np.ndarray) -> np.ndarray:
    return drum_voices._each_kind(drum_voices._model(drum_voices.DRUM_VOICES_VERSION)["together"], second_signs(*onsets))[:, KICK]


def test_a_covered_kick_is_known_by_the_kicks_around_it() -> None:
    beat_three = 3 * 8 + 4
    together = chances(*heard(beat_three))
    assert together[beat_three] > NEEDED
    # As faint a sign where no kick ever falls stays out.
    off_beat = 3 * 8 + 3
    assert chances(*heard(off_beat))[off_beat] < NEEDED


def test_a_clear_hit_needs_no_others_around_it(monkeypatch: pytest.MonkeyPatch) -> None:
    onsets, alone = heard(28)[:3], np.zeros((64, len(KINDS)))
    alone[40, KINDS.index("snare")] = 0.95
    looks = iter((alone, np.zeros_like(alone)))
    monkeypatch.setattr(drum_voices, "_each_kind", lambda *_: next(looks))
    assert drum_voices.drum_probabilities(*onsets)[40, KINDS.index("snare")] == 0.95


def test_faint_signs_without_any_kicks_around_stay_faint() -> None:
    place = 3 * 8 + 4
    assert chances(*heard(place, steady=False))[place] < NEEDED


def test_the_second_look_does_not_depend_on_where_a_song_starts() -> None:
    times, strengths, features, alone = heard(28, bars=20)
    first, later = second_signs(times, strengths, features, alone), second_signs(times + 12.0, strengths, features, alone)
    np.testing.assert_allclose(first[30:-30, :REPEATS], later[30:-30, :REPEATS], atol=0.01)


def test_an_onset_that_sounds_like_the_kicks_of_the_recording_stands_out() -> None:
    sounds = np.random.default_rng(7).normal(size=(2, FEATURE_COUNT))
    is_kick = np.arange(80) % 2 == 0
    features = np.where(is_kick[:, None], sounds[0], sounds[1]) + np.random.default_rng(8).normal(0, 0.3, (80, FEATURE_COUNT))
    voices = np.zeros((80, 3))
    voices[is_kick, 0] = 0.9
    voices[10, 0] = 0.0  # covered: the first look heard nothing of it
    voices[11, 0] = 0.9  # and took this other sound for a kick
    like_a_kick = drum_voices._own_sound(features, voices)[:, 0]
    assert like_a_kick[10] > 0.6 and like_a_kick[11] < 0.3
    assert (drum_voices._own_sound(features[:5], voices[:5]) == 0).all()


def test_a_kick_and_a_bass_note_differ_in_the_lows() -> None:
    rate, seconds = 44_100, np.arange(int(0.8 * 44_100)) / 44_100
    kick = np.sin(2 * np.pi * (52 * seconds + 3.5 * (1 - np.exp(-seconds / 0.02)))) * np.exp(-seconds / 0.1)
    bass = np.sin(2 * np.pi * 55 * seconds) * np.minimum(1, seconds / 0.01)
    rings = []
    for sound in (kick, bass):
        audio = np.concatenate([np.zeros(rate // 2), sound, np.zeros(rate // 2)]).astype(np.float32)
        lows = drum_voices._lows(audio, np.array([50]))
        assert lows.shape == (1, 80)
        rings.append(lows[0, 63:67].mean())  # 65 to 108 Hz, 200 ms after the hit
    assert rings[0] < rings[1] - 2  # 20 dB


def test_long_songs_are_read_in_reasonable_time_and_size() -> None:
    times = np.arange(12_000) * 0.15
    features = np.random.default_rng(3).normal(size=(len(times), FEATURE_COUNT))
    signs = second_signs(times, np.ones(len(times)), features, np.full((len(times), len(KINDS)), 0.4))
    assert signs.shape == (12_000, drum_voices.SECOND_COUNT) and np.isfinite(signs).all()


def test_drummers_in_the_training_clips_vary_what_they_play() -> None:
    spec = importlib.util.spec_from_file_location("train_drum_voices", ROOT / "scripts" / "train_drum_voices.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    bar = [(0, 36, 100), (1, 38, 100), (2, 36, 100), (3, 38, 100), *((step / 2, 42, 60) for step in range(8))]
    assert sorted(script.varied(random.Random(1), bar, 4, 0)) == sorted(bar)
    played = [tuple(sorted(script.varied(random.Random(seed), bar, 4, 0.5))) for seed in range(20)]
    assert len(set(played)) > 15
    for hits in played:
        assert {(0, 36, 100), (1, 38, 100), (3, 38, 100)} <= set(hits)
        assert len({hit[:2] for hit in hits}) == len(hits)


def test_older_scores_of_a_full_mix_with_drums_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-v65", "score_note_count": 40, "percussion_event_count": 90,
        "transcription_version": "stem-notes-onset-" + "v16", "separation_status": "not_started",
    }
    assert score_outdated_reason(record) == "drum-rhythm"
    assert score_outdated_reason({**record, "separation_status": "completed"}) != "drum-rhythm"
    assert score_outdated_reason({**record, "percussion_event_count": 0}) == "full-lines"
    assert score_outdated_reason({**record, "transcription_version": "stem-notes-onset-v31"}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"drum-rhythm"}}}})}}));
""")["html"]
    assert "kicks and hi-hats that other instruments cover were often left out" in page
