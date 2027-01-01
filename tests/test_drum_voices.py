"""Each drum is heard on its own, also under a kick and inside a mix (Cycle 81)."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np
import pytest
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from app import drum_voices
from app.drum_voices import FEATURE_COUNT, KINDS, SECOND_COUNT, drum_onsets, drum_probabilities, second_signs
from app.percussion_transcription import transcribe_percussion_audio
from app.score_pipeline import score_outdated_reason
from made_up_singer import CONSONANTS, consonant, sing
from test_frontend_score import SUMMARY, _run_node

SR = 44_100
BEAT = 0.5
BARS = 8


def _place(audio: np.ndarray, seconds: float, sound: np.ndarray) -> None:
    start = int(seconds * SR)
    part = sound[: max(0, len(audio) - start)]
    audio[start : start + len(part)] += part


def _kit(rng: np.random.Generator) -> dict[str, np.ndarray]:
    t = np.arange(int(0.35 * SR)) / SR
    noise = rng.standard_normal(len(t))
    bright = noise - np.convolve(noise, np.ones(9) / 9, "same")
    bright = np.diff(np.diff(bright, prepend=0), prepend=0) / 4
    return {
        "kick": np.sin(2 * np.pi * (52 * t + 3.5 * (1 - np.exp(-t / 0.02)))) * np.exp(-t / 0.11),
        "snare": (0.45 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.05) + 0.28 * noise * np.exp(-t / 0.07)),
        "hat": 0.16 * bright * np.exp(-t / 0.03),
    }


def _drum_part(hats: bool = True) -> tuple[np.ndarray, dict[str, list[float]]]:
    """Kick on 1 and 3, snare on 2 and 4, hi-hats in eighths."""
    rng = np.random.default_rng(5)
    kit = _kit(rng)
    audio = np.zeros(int((BARS * 4 * BEAT + 0.8) * SR))
    truth: dict[str, list[float]] = {"kick": [], "snare": [], "hat": []}
    for beat in range(BARS * 4):
        at = 0.3 + beat * BEAT
        name = "snare" if beat % 2 else "kick"
        _place(audio, at, kit[name])
        truth[name].append(at)
        for half in (0, 0.5) if hats else ():
            _place(audio, at + half * BEAT, kit["hat"] * (0.9 if half else 1.0))
            truth["hat"].append(at + half * BEAT)
    return audio, truth


def _band(length: int) -> np.ndarray:
    """A sustained chord per bar over a bass note per beat: no drums."""
    t = np.arange(length) / SR
    audio = np.zeros(length)
    for bar in range(BARS + 1):
        root = 110 * 2 ** ((0, 5, 7, 5)[bar % 4] / 12)
        for beat in range(4):
            start = 0.3 + (bar * 4 + beat) * BEAT
            on = np.clip((t - start) / 0.012, 0, 1) * np.exp(-np.clip(t - start, 0, None) / 0.4) * (t >= start)
            on = on * (t < start + BEAT)
            for ratio, level in ((0.5, 0.5), (1, 0.14), (1.26, 0.14), (1.5, 0.14), (2, 0.08), (4, 0.03)):
                audio += level * np.sin(2 * np.pi * root * ratio * t) * on
    return audio


def _transcribe(tmp_path: Path, audio: np.ndarray, source_kind: str) -> dict:
    path = tmp_path / "audio.wav"
    sf.write(path, (audio / np.abs(audio).max() * 0.8).astype(np.float32), SR, subtype="FLOAT")
    return transcribe_percussion_audio(path, source_kind=source_kind)


def _times(result: dict, kinds: set[str]) -> list[float]:
    return [event["timeSeconds"] for event in result["events"] if kinds & {hit["kind"] for hit in event["hits"]}]


def _found(heard: list[float], true: list[float]) -> tuple[float, float]:
    """Return the shares of heard hits that are true and of true hits that are heard."""
    near = lambda time, others: bool(others) and min(abs(time - other) for other in others) <= 0.04  # noqa: E731
    return (
        sum(near(time, true) for time in heard) / max(1, len(heard)),
        sum(near(time, heard) for time in true) / len(true),
    )


@pytest.mark.parametrize("source_kind", ["drums", "full_mix"])
def test_hi_hats_are_heard_together_with_kicks_and_snares(tmp_path: Path, source_kind: str) -> None:
    drums, truth = _drum_part()
    audio = drums if source_kind == "drums" else drums + 0.6 * _band(len(drums))
    result = _transcribe(tmp_path, audio, source_kind)
    for name, kinds in (("kick", {"kick"}), ("snare", {"snare"}), ("hat", {"closed_hihat", "cymbal"})):
        precision, recall = _found(_times(result, kinds), truth[name])
        assert precision >= 0.9 and recall >= 0.8, (name, precision, recall)
    together = [event for event in result["events"] if len(event["hits"]) > 1]
    assert len(together) >= BARS * 2
    assert all(event["warnings"] for event in together)


def _lively_part(kick: float, hats: float) -> tuple[np.ndarray, dict[str, list[float]]]:
    """A soft kick on 1, the and of 2, and 3, a snare on 2 and 4, and a loud hi-hat in sixteenths."""
    kit = _kit(np.random.default_rng(8))
    audio = np.zeros(int((BARS * 4 * BEAT + 0.8) * SR))
    truth: dict[str, list[float]] = {"kick": [], "snare": [], "hat": []}
    for bar in range(BARS):
        for step in range(16):
            at = 0.3 + (bar * 4 + step / 4) * BEAT
            _place(audio, at, kit["hat"] * hats * (1.0 if step % 4 == 0 else 0.7))
            truth["hat"].append(at)
            if step in (0, 6, 8):
                _place(audio, at + 0.006, kit["kick"] * kick)
                truth["kick"].append(at)
            if step in (4, 12):
                _place(audio, at, kit["snare"] * 0.8)
                truth["snare"].append(at)
    return audio, truth


@pytest.mark.parametrize("source_kind", ["drums", "full_mix"])
def test_a_lively_drummer_keeps_the_soft_kicks_and_the_loud_hi_hat(tmp_path: Path, source_kind: str) -> None:
    drums, truth = _lively_part(0.2, 2.0)
    audio = drums if source_kind == "drums" else drums + 0.6 * _band(len(drums))
    result = _transcribe(tmp_path, audio, source_kind)
    for name, kinds in (("kick", {"kick"}), ("snare", {"snare", "tom"}), ("hat", {"closed_hihat", "cymbal"})):
        precision, recall = _found(_times(result, kinds), truth[name])
        assert precision >= 0.8 and recall >= 0.8, (name, precision, recall)


def test_soft_kicks_between_the_beats_are_heard_under_a_band(tmp_path: Path) -> None:
    # Up to drum-voices-v6 every kick just before the second beat was lost: a third of them all.
    kit, truth = _kit(np.random.default_rng(8)), {"kick": [], "snare": []}
    audio = np.zeros(int((BARS * 4 * BEAT + 0.8) * SR))
    for bar in range(BARS):
        for step, name in ((0, "kick"), (3, "kick"), (4, "snare"), (10, "kick"), (12, "snare")):
            at = 0.3 + (bar * 4 + step / 4) * BEAT
            _place(audio, at, kit[name] * 0.2)
            truth[name].append(at)
    result = _transcribe(tmp_path, audio + _band(len(audio)), "full_mix")
    for name, kinds in (("kick", {"kick"}), ("snare", {"snare", "tom"})):
        precision, recall = _found(_times(result, kinds), truth[name])
        assert precision >= 0.8 and recall >= 0.95, (name, precision, recall)


def test_a_hi_hat_that_counts_in_alone_stays_one(tmp_path: Path) -> None:
    audio, truth = np.zeros(int(8.8 * SR)), [0.3 + place * BEAT / 2 for place in range(32)]
    kit = _kit(np.random.default_rng(5))
    for place, at in enumerate(truth):
        _place(audio, at, kit["hat"] * (0.7 if place % 2 else 1.0))
    precision, recall = _found(_times(_transcribe(tmp_path, audio, "drums"), {"closed_hihat", "cymbal"}), truth)
    assert precision >= 0.9 and recall >= 0.9


def test_kicks_and_snares_alone_do_not_become_hi_hats(tmp_path: Path) -> None:
    drums, truth = _drum_part(hats=False)
    result = _transcribe(tmp_path, drums, "drums")
    assert _found(_times(result, {"kick"}), truth["kick"])[1] >= 0.9
    assert len(_times(result, {"closed_hihat", "cymbal"})) <= 0.2 * len(truth["kick"] + truth["snare"])


@pytest.mark.parametrize("singer", [0, 1, 2])
def test_an_s_of_the_singer_is_not_a_hi_hat(tmp_path: Path, singer: int) -> None:
    drums, truth = _drum_part()
    tune = [(0.3 + BEAT * 0.75 * place, 0.3 + BEAT * (0.75 * place + 0.6), 64 + place * 5 % 12, 90) for place in range(40)]
    voice = sing(tune, np.random.default_rng(singer), len(drums) / SR, rate=SR, words=True)[: len(drums)]
    band = 0.6 * _band(len(drums))
    voice *= 1.3 * np.sqrt(np.mean(band**2) / np.mean(voice**2))
    precision, recall = _found(_times(_transcribe(tmp_path, drums + band + voice, "full_mix"), {"closed_hihat", "cymbal"}), truth["hat"])
    assert precision >= 0.9 and recall >= 0.9  # drum-voices-v4: 77 to 89% right
    assert _transcribe(tmp_path, band + voice, "full_mix")["events"] == []


def test_the_made_up_consonants_are_short_and_in_their_place() -> None:
    choose = np.random.default_rng(0)
    longest, loudest = max(kind[2][1] for kind in CONSONANTS.values()), max(kind[4][1] for kind in CONSONANTS.values())
    for rate in (22_050, SR):
        for _ in range(60):
            noise = consonant(choose, rate)
            assert 0 < len(noise) <= longest * rate and np.sqrt(np.mean(noise**2)) <= loudest + 1e-6
    # Songs for the tune keep the plain singer they were made with.
    tune = [(0.2, 0.8, 64, 90), (1.0, 1.6, 67, 90)]
    plain, words = (sing(tune, np.random.default_rng(1), 2, words=words) for words in (False, True))
    assert len(plain) == len(words) and not np.allclose(plain, words)


def test_a_mix_without_drums_gets_no_drum_part(tmp_path: Path) -> None:
    band = _band(int((BARS * 4 * BEAT + 0.8) * SR))
    click = np.zeros_like(band)
    _place(click, 4.0, _kit(np.random.default_rng(1))["snare"])
    result = _transcribe(tmp_path, band + click, "full_mix")
    assert result["events"] == []
    assert result["diagnostics"]["onsetsHeard"] > 0
    assert any("no steady drum part" in warning for warning in result["warnings"])


def test_long_recordings_are_described_the_same_in_blocks(monkeypatch: pytest.MonkeyPatch) -> None:
    drums, _ = _drum_part()
    whole = drum_onsets(drums, SR)
    monkeypatch.setattr(drum_voices, "_BLOCK", 137)
    parts = drum_onsets(drums, SR)
    for first, second in zip(whole, parts):
        np.testing.assert_allclose(first, second, atol=1e-4)


def test_silence_and_very_short_audio_have_no_onsets() -> None:
    for audio in (np.zeros(0), np.zeros(SR), np.full(40, 0.5)):
        times, strengths, features = drum_onsets(audio, SR)
        assert len(times) == len(strengths) == len(features)
        assert features.shape[1] == FEATURE_COUNT
        assert drum_probabilities(times, strengths, features).shape == (len(times), len(KINDS))
        assert second_signs(times, strengths, features, np.zeros((len(times), len(KINDS)))).shape == (len(times), SECOND_COUNT)
    assert len(drum_onsets(np.zeros(SR), SR)[0]) == 0


def test_the_shipped_model_is_plain_bounded_numbers() -> None:
    saved = json.loads((drum_voices._MODELS / "drum-voices-v8.json").read_text(encoding="utf-8"))
    assert saved["version"] == drum_voices.DRUM_VOICES_VERSION and set(saved["alone"]) == set(saved["together"]) == set(KINDS)
    looks = [(voice, FEATURE_COUNT) for voice in saved["alone"].values()]
    for voice, known in looks + [(voice, SECOND_COUNT) for voice in saved["together"].values()]:
        for feature, threshold, left, right, value in voice["trees"]:
            count = len(feature)
            assert count == len(threshold) == len(left) == len(right) == len(value)
            assert all(0 <= item < known for item in feature)
            # Children come after their parent, so every walk ends.
            for node, (first, second) in enumerate(zip(left, right)):
                assert first == second == -1 or (node < first < count and node < second < count)


def test_scores_from_the_older_drum_detector_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-v76",
        "score_note_count": 12,
        "percussion_event_count": 30,
        "transcription_version": "stem-notes-onset-v3",
    }
    assert score_outdated_reason(record) == "drum-voices"
    assert score_outdated_reason({**record, "percussion_event_count": 0}) != "drum-voices"
    assert score_outdated_reason({**record, "transcription_version": "stem-notes-onset-v31"}) is None
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"drum-voices"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "hi-hats, snares and kicks sounding together were told apart" in result["stale"]
