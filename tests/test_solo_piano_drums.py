"""Loud piano and guitar notes do not become drums, and quiet drums are heard (Cycle 100)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import random

import numpy as np
import pytest

from app import drum_voices, percussion_transcription as percussion
from app.drum_voices import KINDS
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node

ROOT = Path(__file__).resolve().parents[1]


def hits(*, full_mix: bool, **evidence: float) -> dict[str, float]:
    """The hits heard at one onset with the given evidence per drum."""
    probabilities = np.array([[evidence.get(kind, 0.0) for kind in KINDS]])
    found = percussion._hits_per_onset(np.array([1.0]), np.array([1.0]), probabilities, full_mix=full_mix)
    return {hit["kind"]: hit["confidence"] for hit in found[0][0]} if found else {}


def test_quiet_drums_in_a_mix_need_less_evidence_than_in_a_stem() -> None:
    assert set(hits(full_mix=True, kick=0.36)) == {"kick"}
    assert "kick" not in hits(full_mix=False, kick=0.36, cymbal=0.1)
    assert hits(full_mix=True, kick=0.2) == {}


def test_a_hit_that_just_counts_is_only_a_possible_one() -> None:
    assert hits(full_mix=True, snare=0.40)["snare"] == pytest.approx(0.35, abs=0.001)
    assert hits(full_mix=True, snare=1.0)["snare"] == pytest.approx(1.0)
    weak, strong = (hits(full_mix=True, closed_hihat=value)["closed_hihat"] for value in (0.4, 0.7))
    assert 0.35 < weak < 0.5 < strong < 0.9
    assert hits(full_mix=False, kick=0.6)["kick"] == pytest.approx(0.6)


def test_a_second_drum_under_a_sure_one_needs_evidence_of_its_own() -> None:
    assert set(hits(full_mix=True, snare=0.95, kick=0.7)) == {"snare"}
    assert set(hits(full_mix=True, snare=0.95, kick=0.85)) == {"snare", "kick"}
    assert set(hits(full_mix=True, kick=0.95, tom=0.4)) == {"kick"}


def test_the_model_was_trained_on_solo_pieces_too() -> None:
    saved = json.loads((drum_voices._MODELS / "drum-voices-v8.json").read_text(encoding="utf-8"))
    assert saved["version"] == "drum-voices-v8" and saved["clips"] == 5_920


def test_solo_training_clips_hold_one_instrument_and_no_drums(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("scipy")
    spec = importlib.util.spec_from_file_location("train_drum_voices", ROOT / "scripts" / "train_drum_voices.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    played: list[list[tuple[float, bytes]]] = []

    def render(events, _soundfont):
        played.append(events)
        return np.ones(1_000)

    monkeypatch.setattr(script, "render", render)
    for index in range(24):
        audio, truth = script.solo_clip(index, "none.sf2")
        assert truth == [] and len(audio) == 1_000
    messages = [message for events in played for _time, message in events]
    assert {message[0] & 0x0F for message in messages} == {0}  # never the drum channel
    assert all(0 <= value < 128 for message in messages for value in message[1:])
    assert min(sum(message[0] == 0x90 for _time, message in events) for events in played) > 40


def test_some_training_drummers_play_no_hi_hat(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("scipy")
    spec = importlib.util.spec_from_file_location("train_drum_voices", ROOT / "scripts" / "train_drum_voices.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    monkeypatch.setattr(script, "render", lambda _events, _soundfont: np.ones(int(25 * script.RATE)))
    kinds = {index: {kind for _time, kind in script.clip(index, "none.sf2")[1]} for index in (1, 2, 3, 13)}
    assert "closed_hihat" not in kinds[1] | kinds[13] and "kick" in kinds[1] and "cymbal" not in kinds[13]
    assert "closed_hihat" in kinds[2] and kinds[3] == set()


def test_older_scores_with_drums_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-v75", "score_note_count": 40, "percussion_event_count": 20,
        "transcription_version": "stem-notes-onset-v9",
    }
    assert score_outdated_reason(record) == "struck-notes"
    assert score_outdated_reason({**record, "percussion_event_count": 0}) != "struck-notes"
    assert score_outdated_reason({**record, "transcription_version": "stem-notes-onset-v31"}) is None
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"struck-notes"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "could be heard as drums" in result["stale"]


def test_only_clear_hits_show_a_drum_part() -> None:
    def part(kick: float, tom: float) -> list[bool]:
        """Low chords of a stormy sonata: every one like a kick, every other one a little like a tom."""
        return percussion.events_in_drum_part([
            {"timeSeconds": beat * 0.5, "hits": [{"kind": "tom", "confidence": tom} if beat % 2 else {"kind": "kick", "confidence": kick}]}
            for beat in range(40)
        ])

    assert not any(part(0.95, 0.4))
    assert all(part(0.95, 0.6))
    # Within a clear part a faint hit stays.
    groove = [{"timeSeconds": beat * 0.5, "hits": [{"kind": "snare" if beat % 2 else "kick", "confidence": 0.9}]} for beat in range(40)]
    groove[10]["hits"][0]["confidence"] = 0.36
    assert all(percussion.events_in_drum_part(groove))


def test_a_lively_drummer_varies_touch_and_bars_and_keeps_the_backbeat() -> None:
    pytest.importorskip("scipy")
    spec = importlib.util.spec_from_file_location("train_drum_voices", ROOT / "scripts" / "train_drum_voices.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    kicks, snares, hats = [], [], []
    for seed in range(60):
        drummer = script.LivelyDrummer(random.Random(seed), 4)
        bars = [drummer.bar(number) for number in range(3)]
        assert len({tuple(bar) for bar in bars}) == 3  # no bar is played twice
        for bar in bars:
            assert all(0 <= at < 4 and pitch in script.KIND_OF and 1 <= velocity <= 127 for at, pitch, velocity in bar)
            loud = {at for at, pitch, velocity in bar if pitch == 38 and velocity > drummer.ghost_touch + 25}
            assert loud <= set(drummer.backbeats) | {at for at, *_rest in bar if at % 1}
        voice = lambda kind: [v for bar in bars for _at, pitch, v in bar if script.KIND_OF[pitch] == kind]  # noqa: B023, E731
        kicks.append(np.mean(voice("kick")))
        snares.append(np.mean([v for bar in bars for at, pitch, v in bar if pitch == 38 and at in drummer.backbeats]))
        hats.append(max(voice("closed_hihat") + voice("cymbal")))
    assert min(kicks) < 55 and max(kicks) > 95
    assert sum(hat > snare for hat, snare in zip(hats, snares)) > 15  # the hi-hat is often louder than the snare
