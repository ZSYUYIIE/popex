"""An open hi-hat is written as one, not as a crash (issue 856)."""

from __future__ import annotations

from pathlib import Path
import random
import sys

import numpy as np
import pytest
import soundfile as sf

from app import open_hihat, percussion_transcription
from app.drum_voices import KINDS
from app.open_hihat import OPEN_HIHAT_VERSION, SOUNDS, habit_signs, open_hihats, ring_signs
from app.percussion_transcription import transcribe_percussion_audio
from app.score_construction import PERCUSSION_NOTATION

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import recorded_kits  # noqa: E402
import train_open_hihat  # noqa: E402

SR = recorded_kits.RATE
#: Five bars of rock at 100 bpm by ``recorded_kits.play``: kick and snare of Virtuosity Drums (CC0 1.0) and the hi-hat of
#: the VSCO 2 / VCSL library (CC0 1.0), which no tree has heard. It opens on the last eighth of every bar.
BEAT_FILE = Path(__file__).parent / "fixtures" / "open-hihat-beat.ogg"
EIGHTHS = [0.3 + 0.3 * place for place in range(40)]
OPEN, SHUT = EIGHTHS[7::8], [time for place, time in enumerate(EIGHTHS) if place % 8 != 7]


@pytest.fixture()
def beat(tmp_path: Path) -> Path:
    audio, rate = sf.read(BEAT_FILE, dtype="float32")
    sf.write(tmp_path / "beat.wav", audio, rate, subtype="FLOAT")
    return tmp_path / "beat.wav"


def _kinds_at(result: dict, time: float) -> set[str]:
    return {hit["kind"] for event in result["events"] if abs(event["timeSeconds"] - time) < 0.05 for hit in event["hits"]}


def _hits(result: dict) -> list[tuple]:
    broad = {"open_hihat": "a hi-hat or cymbal", "closed_hihat": "a hi-hat or cymbal", "cymbal": "a hi-hat or cymbal"}
    return [(event["timeSeconds"], broad.get(hit["kind"], hit["kind"]), hit["confidence"]) for event in result["events"] for hit in event["hits"]]


@pytest.mark.parametrize("source_kind", ["mix", "drums"])
def test_the_last_eighth_of_the_bar_is_open(beat: Path, source_kind: str) -> None:
    result = transcribe_percussion_audio(beat, source_kind=source_kind)
    assert sum("open_hihat" in _kinds_at(result, time) for time in OPEN) >= 4
    assert sum("open_hihat" in _kinds_at(result, time) for time in SHUT) <= 1
    assert sum("closed_hihat" in _kinds_at(result, time) for time in SHUT) >= 28
    assert result["diagnostics"]["openHihats"] == OPEN_HIHAT_VERSION


def test_nothing_else_changes_and_a_failure_leaves_the_broad_voices(beat: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    heard = transcribe_percussion_audio(beat, source_kind="mix")

    def broken(*_: object) -> np.ndarray:
        raise OSError("no model")

    monkeypatch.setattr(percussion_transcription, "open_hihats", broken)
    broad = transcribe_percussion_audio(beat, source_kind="mix")
    assert "openHihats" not in broad["diagnostics"]
    assert not any(hit["kind"] == "open_hihat" for event in broad["events"] for hit in event["hits"])
    assert _hits(heard) == _hits(broad)
    assert broad["events"]


def test_a_cymbal_needs_less_evidence_than_a_closed_hihat() -> None:
    found = {
        index: ([{"kind": "kick", "confidence": 0.9}, {"kind": kind, "confidence": 0.7}], [])
        for index, kind in enumerate(["cymbal", "cymbal", "closed_hihat", "closed_hihat"])
    }
    among, closed = percussion_transcription._OPEN_AMONG_CYMBALS, percussion_transcription._OPEN_AMONG_CLOSED
    assert among < closed
    named = percussion_transcription._with_open_hihats(found, np.array([among, among - 0.01, closed, closed - 0.01]))
    assert [hits[1]["kind"] for hits, _ in named.values()] == ["open_hihat", "cymbal", "open_hihat", "closed_hihat"]
    assert all(hits[0]["kind"] == "kick" and hits[1]["confidence"] == 0.7 for hits, _ in named.values())
    assert found[0][0][1]["kind"] == "cymbal"  # what was given is left alone


def test_an_open_hihat_has_its_own_place_in_the_score() -> None:
    assert "open_high_frequency" in PERCUSSION_NOTATION
    assert PERCUSSION_NOTATION["open_high_frequency"] != PERCUSSION_NOTATION["cymbal_like"]


def test_with_few_hihats_there_is_nothing_to_compare() -> None:
    chances = np.zeros((8, len(KINDS)))
    chances[:, KINDS.index("cymbal")] = 0.9
    noise = np.random.default_rng(1).standard_normal(SR * 5)
    assert not open_hihats(noise, SR, np.arange(8) / 2 + 0.5, np.ones(8), chances).any()
    assert open_hihats(noise, SR, np.zeros(0), np.zeros(0), np.zeros((0, len(KINDS)))).shape == (0,)


def test_the_model_belongs_to_this_version(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    trees = open_hihat._model()
    assert set(trees) == {*SOUNDS, "together"}
    other = tmp_path / "other.json"
    other.write_text('{"version": "open-hihat-v0"}', encoding="utf-8")
    monkeypatch.setattr(open_hihat, "_MODEL", other)
    with pytest.raises(RuntimeError, match="does not match"):
        open_hihat._model.__wrapped__()


def test_the_signs_are_finite_also_at_the_edges() -> None:
    times = np.array([0.0, 0.05, 0.3, 0.6, 0.9, 1.2, 1.5, 1.8, 1.99])
    chances = np.zeros((len(times), len(KINDS)))
    chances[1:, KINDS.index("closed_hihat")] = 0.8
    signs, places = ring_signs(np.zeros((2, 12, 200)), times, np.ones(len(times)), chances)
    assert np.isfinite(signs).all() and places.tolist() == list(range(1, 9))
    assert np.isfinite(habit_signs(times[places], np.full((8, 4), 0.25))).all()


def test_what_sounds_at_an_onset_is_its_longest_cymbal() -> None:
    struck, pitches = np.array([1.0, 1.01, 2.0, 3.0, 3.0]), np.array([42, 46, 36, 51, 49])
    answers = train_open_hihat.sounds_at(np.array([1.0, 2.0, 3.01, 4.0]), struck, pitches)
    assert [SOUNDS[answer] if answer >= 0 else None for answer in answers] == ["open", None, "crash", None]


def _bars(drummer: type, seed: int) -> list[set[int]]:
    player = drummer(random.Random(seed), 4)
    return [{pitch for _at, pitch, _velocity in player.bar(number)} for number in range(16)]


def test_made_up_drummers_use_the_foot_or_not() -> None:
    share = np.mean([any(46 in bar for bar in _bars(train_open_hihat.FootDrummer, seed)) for seed in range(60)])
    assert 0.4 < share < 0.95


def test_some_made_up_drummers_keep_time_on_two_things() -> None:
    both = [
        any(42 in bar and 51 not in bar for bar in bars) and any(51 in bar and 42 not in bar for bar in bars)
        for bars in (_bars(train_open_hihat.SwitchingDrummer, seed) for seed in range(60))
    ]
    assert np.mean(both) > 0.2


def test_a_bent_cymbal_fades_at_another_speed() -> None:
    t = np.arange(SR) / SR
    ring = np.sin(2 * np.pi * 5_000 * t) * np.exp(-t * 4)
    kit = {pitch: [[ring]] for pitch in (36, 42, 46, 49, 51)}

    def late(seed: int, bend: float, pitch: int) -> float:
        audio = np.zeros(2 * SR)
        recorded_kits.play(kit, audio, [(0.1, pitch, 100)], np.random.default_rng(seed), bend=bend)
        return float(np.abs(audio[int(0.5 * SR) : int(0.6 * SR)]).max() / np.abs(audio[: int(0.2 * SR)]).max())

    assert np.std([late(seed, 0.9, 46) for seed in range(12)]) > 1.5 * np.std([late(seed, 0.0, 46) for seed in range(12)])
