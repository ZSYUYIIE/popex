"""Drums of a phone recording, a hall or a poor copy are heard too (Cycle 170)."""

from __future__ import annotations

import json

import numpy as np
import pytest
import soundfile as sf
from scipy.signal import butter, fftconvolve, sosfilt

from app import db, drum_voices, percussion_transcription as drums
from app.drum_voices import FEATURE_COUNT, KINDS, SECOND_COUNT, WORN_DRUM_VOICES_VERSION
from app.percussion_transcription import transcribe_percussion_audio
from test_harmony_api import create_job, make_settings
from test_score_percussion import build_and_load

RATE = 44_100
BEAT = 0.55


def band(*, kit: bool = True, bars: int = 14) -> np.ndarray:
    """A plain beat under chords and a bass of sines."""
    noise = np.random.default_rng(3)
    sound = np.zeros(int((bars * 4 + 2) * BEAT * RATE))

    def add(at: float, piece: np.ndarray) -> None:
        first = int(at * RATE)
        sound[first : first + len(piece)] += piece[: len(sound) - first]

    def tone(midi: int, seconds: float, level: float) -> np.ndarray:
        t = np.arange(int(seconds * RATE)) / RATE
        wave = sum(0.5**k * np.sin(2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * (k + 1) * t) for k in range(4))
        return level * wave * np.minimum(1, t / 0.01) * np.exp(-2 * t)

    t = np.arange(int(0.3 * RATE)) / RATE
    hiss = noise.standard_normal(len(t))
    kick = np.sin(2 * np.pi * (52 * t + 3 * (1 - np.exp(-t / 0.02)))) * np.exp(-t / 0.1)
    snare = 0.4 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.05) + 0.6 * sosfilt(butter(2, 1500, "highpass", fs=RATE, output="sos"), hiss) * np.exp(-t / 0.07)
    hat = 0.35 * sosfilt(butter(4, 7000, "highpass", fs=RATE, output="sos"), hiss) * np.exp(-t / 0.03)
    for beat in range(bars * 4):
        chord = ((60, 64, 67), (57, 60, 64), (53, 57, 60), (55, 59, 62))[beat // 4 % 4]
        for midi in chord:
            add(0.5 + beat * BEAT, tone(midi, BEAT, 0.1))
        add(0.5 + beat * BEAT, tone(chord[0] - 24, BEAT, 0.25))
        if kit:
            add(0.5 + beat * BEAT, kick if beat % 2 == 0 else snare)
            add(0.5 + beat * BEAT, hat)
            add(0.5 + (beat + 0.5) * BEAT, hat)
    return 0.5 * sound / np.abs(sound).max()


def as_a_phone_memo(clean: np.ndarray) -> np.ndarray:
    noise = np.random.default_rng(1)
    t = np.arange(int(0.45 * RATE)) / RATE
    walls = sosfilt(butter(1, 5000, fs=RATE, output="sos"), noise.standard_normal(len(t)) * np.exp(-6.9 * t / 0.45))
    around = fftconvolve(clean, walls)[: len(clean)]
    heard = clean + 1.2 * around * np.sqrt(np.mean(clean**2) / np.mean(around**2))
    heard = sosfilt(butter(2, [95, 9_500], "band", fs=RATE, output="sos"), heard)
    heard = np.tanh(1.5 * heard / np.abs(heard).max())
    return 0.6 * heard + 0.0025 * noise.standard_normal(len(heard))


def heard_in(tmp_path, audio: np.ndarray, kind: str = "full_mix") -> dict:
    path = tmp_path / "song.wav"
    sf.write(path, audio, RATE)
    return transcribe_percussion_audio(path, source_kind=kind)


def test_a_phone_memo_keeps_its_drum_part(tmp_path) -> None:
    result = heard_in(tmp_path, as_a_phone_memo(band()))
    onsets = np.array([event["timeSeconds"] for event in result["events"]])
    beats = 0.5 + BEAT * np.arange(56)
    assert np.mean([np.abs(onsets - beat).min() < 0.05 for beat in beats]) > 0.7
    kinds = {hit["kind"] for event in result["events"] for hit in event["hits"]}
    assert {"kick", "snare"} <= kinds


def test_a_memo_without_drums_gets_none(tmp_path) -> None:
    result = heard_in(tmp_path, as_a_phone_memo(band(kit=False)))
    assert result["events"] == [] and "drumVoices" not in result["diagnostics"]


def opinions(monkeypatch, usual: list[int], worn: list[int], count: int = 200, surely: float = 0.95) -> None:
    """Both models hear kicks and hi-hats, in turn, at the given onsets of a recording of 100 seconds."""
    def chances(onsets: list[int], surely: float) -> np.ndarray:
        rows = np.full((count, len(KINDS)), 0.05)
        for order, onset in enumerate(onsets):
            rows[onset, KINDS.index("kick" if order % 2 else "closed_hihat")] = surely
        return rows

    monkeypatch.setattr(drums, "drum_onsets", lambda mono, rate: (np.arange(count) / 2, np.ones(count), np.zeros((count, FEATURE_COUNT))))
    monkeypatch.setattr(drums, "drum_probabilities", lambda times, strengths, features, worn_=worn, *, worn=False: chances(worn_, 0.95) if worn else chances(usual, surely))


@pytest.mark.parametrize(
    ("usual", "worn", "taken"),
    [
        (range(0), range(0, 200, 2), True),
        (range(0, 40), range(0, 200, 2), True),  # the usual one hears 40 of 100
        (range(0, 80), range(0, 200, 2), False),
        (range(0), range(0, 60), False),  # a third of the recording only
        (range(0), range(0), False),
    ],
)
def test_when_the_second_opinion_is_taken(tmp_path, monkeypatch, usual, worn, taken) -> None:
    opinions(monkeypatch, list(usual), list(worn))
    result = heard_in(tmp_path, 0.1 * np.random.default_rng(1).standard_normal(100 * RATE))
    assert (result["diagnostics"].get("drumVoices") == WORN_DRUM_VOICES_VERSION) is taken
    assert any("sound far away or dull" in warning for warning in result["warnings"]) is taken


def test_the_score_says_what_the_sound_hides() -> None:
    """Cycle 283: the review of a score, not only the transcription, tells of drums that may be missing."""
    heard = ["mix_bass: The lowest line.", 3, f"full_mix: {drums.DULL_DRUMS}"]
    assert drums.drums_note(heard, 24, RATE) == drums.DULL_DRUMS
    assert drums.drums_note(heard[:2], 24, 8_000) is None
    missed = drums.drums_note([], 0, 8_000)
    assert missed.startswith("No drums were heard, but this file holds no sounds above 4,000 hertz")
    assert "above 5,512 hertz" in drums.drums_note([], 0, 11_025)
    # Music without drums in an ordinary file is nothing to warn of.
    assert [drums.drums_note([], 0, rate) for rate in (16_000, RATE, 0, None)] == [None] * 4


@pytest.mark.parametrize(("rate", "said"), [(8_000, True), (RATE, False)])
def test_a_score_from_a_telephone_quality_file_says_why_it_has_no_drums(tmp_path, rate, said) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    db.update_job(settings.database_path, job_id, sample_rate=rate)
    _, details = build_and_load(settings, job_id)
    assert any("No drums were heard, but this file" in warning for warning in details["warnings"]) is said


@pytest.mark.parametrize(
    ("surely", "worn", "written"),
    [
        (0.75, range(0), 0),  # hardly a sure hit, and the second trees hear no drums
        (0.75, range(0, 60), 80),  # not sure either, but both hear some
        (0.95, range(0), 80),  # sure enough alone
    ],
)
def test_drums_that_are_nowhere_sure_need_a_second_witness(tmp_path, monkeypatch, surely, worn, written) -> None:
    opinions(monkeypatch, list(range(0, 80)), list(worn), surely=surely)
    result = heard_in(tmp_path, 0.1 * np.random.default_rng(1).standard_normal(100 * RATE))
    assert len(result["events"]) == written
    assert any("no steady drum part" in warning for warning in result["warnings"]) is (written == 0)
    assert "drumVoices" not in result["diagnostics"]


def test_a_drums_stem_is_not_asked_twice(tmp_path, monkeypatch) -> None:
    opinions(monkeypatch, [], list(range(0, 200, 2)))
    assert "drumVoices" not in heard_in(tmp_path, 0.1 * np.ones(100 * RATE), "drums")["diagnostics"]


def test_a_second_opinion_that_fails_changes_nothing(tmp_path, monkeypatch) -> None:
    ask = drums.drum_probabilities

    def broken(times, strengths, features, *, worn=False):
        if worn:
            raise RuntimeError("no model")
        return ask(times, strengths, features)

    clean = band()
    usual = heard_in(tmp_path, clean)
    monkeypatch.setattr(drums, "drum_probabilities", broken)
    assert heard_in(tmp_path, clean) == usual and usual["events"]


def test_the_model_matches_the_code() -> None:
    saved = json.loads((drum_voices._MODELS / f"{WORN_DRUM_VOICES_VERSION}.json").read_text(encoding="utf-8"))
    assert saved["version"] == WORN_DRUM_VOICES_VERSION and saved["featureCounts"] == [FEATURE_COUNT, SECOND_COUNT]
    assert set(saved["alone"]) == set(saved["together"]) == set(KINDS) and saved["clips"] == 6_700


def part(sure: int, clear: int, faint: int, snares: int) -> list[list[dict]]:
    """A part of kicks and hi-hats, the first ``snares`` clear hits of it with a snare."""
    hits = [[{"kind": "kick", "confidence": level}] for level, count in ((0.9, sure), (0.6, clear), (0.4, faint)) for _ in range(count)]
    for hit in hits[sure : sure + snares]:
        hit.append({"kind": "snare", "confidence": 0.55})
    return hits


@pytest.mark.parametrize("heard, drums_play", [
    (part(3, 89, 8, 4), True),  # dense metal: few sure hits, nearly all clear, with snares
    (part(3, 89, 8, 1), False),  # the chugging guitars of the same band without its drummer
    (part(15, 50, 35, 1), False),  # the same, surer, and still no snare
    (part(15, 30, 55, 4), True),  # a recorded kit
    (part(3, 40, 57, 4), False),  # mostly faint
    (part(80, 10, 10, 0), True),  # swing that is all ride cymbal
])
def test_what_only_the_usual_trees_hear_needs_sure_hits_or_snares(heard, drums_play) -> None:
    """Cycle 395."""
    assert drums._sounds_like_drums(heard) is drums_play
