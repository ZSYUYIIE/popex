"""A repeated bass note of a full mix is written as often as it is struck (Cycle 134)."""

from __future__ import annotations

import json

import numpy as np
import pytest
import soundfile as sf

from app import bass_strikes, note_model
from app.bass_strikes import FIRST_COUNT, SECOND_COUNT, first_signs, held_notes, second_signs, struck_line
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node

RATE = 22_050
SECONDS = 16.0


def string(midi: int, length: float, fade: float) -> np.ndarray:
    """A plucked bass string: bright at first, its high harmonics fading sooner."""
    time = np.arange(int(length * RATE)) / RATE
    base = 440 * 2 ** ((midi - 69) / 12)
    wave = sum(np.sin(2 * np.pi * base * k * time) * np.exp(-time * (fade + 0.8 * k)) / k**0.8 for k in range(1, 13))
    return wave * np.minimum(1, time / 0.004) * np.minimum(1, (time[-1] - time) / 0.02)


def kick(length: float = 0.18) -> np.ndarray:
    time = np.arange(int(length * RATE)) / RATE
    return np.sin(2 * np.pi * (48 * time + 6 * (1 - np.exp(-time * 40)))) * np.exp(-time * 18)


def mix(step: float) -> tuple[np.ndarray, list[tuple[float, int]]]:
    """Two-second bars: a bass struck every ``step`` seconds, a kick on every half second, a chord and a hi-hat."""
    audio, bass = np.zeros(int((SECONDS + 1) * RATE)), []
    noise = np.random.default_rng(3)

    def add(sound: np.ndarray, at: float, level: float) -> None:
        first = int(at * RATE)
        audio[first : first + len(sound)] += level * sound

    for bar in range(int(SECONDS / 2)):
        root = (40, 36, 43, 38)[bar % 4]
        for index in range(int(round(2 / step))):
            at = bar * 2 + index * step
            add(string(root, step * 0.96, 0.25), at, 0.2)
            bass.append((at, root))
        for beat in range(4):
            add(kick(), bar * 2 + beat / 2, 0.35)
        for eighth in range(8):
            add(noise.normal(0, 1, 900) * np.exp(-np.arange(900) / 180), bar * 2 + eighth / 4, 0.02)
        for tone in (root + 24, root + 31, root + 36):
            add(string(tone, 1.9, 0.6), bar * 2, 0.07)
    return (audio / np.abs(audio).max() * 0.7).astype(np.float32), bass


def lowest_line(tmp_path, step: float):
    audio, bass = mix(step)
    path = tmp_path / "mix.wav"
    sf.write(path, audio, RATE, subtype="PCM_16")
    events = next(item for item in note_model.transcribe_mix_lines(path) if item["sourceKind"] == "mix_bass")["events"]
    return [(event["startSeconds"], event["midiNote"]) for event in events], bass


def test_a_repeated_bass_note_is_written_again(tmp_path) -> None:
    line, bass = lowest_line(tmp_path, 0.5)
    found = sum(any(abs(at - start) < 0.08 and midi == pitch for start, pitch in line) for at, midi in bass)
    assert found >= 0.85 * len(bass) and len(line) <= 1.15 * len(bass)


def test_a_kick_does_not_break_a_held_bass_note(tmp_path) -> None:
    line, bass = lowest_line(tmp_path, 2.0)
    assert len(bass) == 8 and len(line) <= 10


def test_pieces_of_one_note_are_held_together_until_they_are_weighed() -> None:
    line = [(0.0, 0.5, 40, 0.5), (0.55, 1.0, 40, 0.7), (1.5, 2.0, 40, 0.5), (2.0, 2.5, 43, 0.5)]
    assert held_notes(line) == [(0.0, 1.0, 40, 0.7, [0.55]), (1.5, 2.0, 40, 0.5, []), (2.0, 2.5, 43, 0.5, [])]


def heard():
    audio, _bass = mix(0.5)
    activations, notes, _struck = note_model.hear_chords(audio)
    held = held_notes(note_model.split_mix_lines(notes)["mix_bass"])
    return audio, activations, notes, held, note_model._frame_times(len(activations["onset"]))


def test_the_signs_have_the_shape_the_model_expects(monkeypatch: pytest.MonkeyPatch) -> None:
    audio, activations, notes, held, times = heard()
    moments, first = first_signs(held, notes, activations, times, audio)
    second = second_signs(held, moments, np.full(len(moments), 0.5))
    assert first.shape == (len(moments), FIRST_COUNT) and second.shape == (len(moments), SECOND_COUNT - FIRST_COUNT)
    assert np.isfinite(first).all() and np.isfinite(second).all()
    for number, time in moments:
        assert held[number][0] < time < held[number][1]
    # No strike is likely enough: every run of one pitch stays one note.
    monkeypatch.setattr(bass_strikes, "LEAST_CHANCE", 1.1)
    monkeypatch.setattr(bass_strikes, "_LEAST_REPEATED", 1.1)
    line = note_model.split_mix_lines(notes)["mix_bass"]
    assert [note[:2] for note in struck_line(line, notes, activations, times, audio)] == [note[:2] for note in held]


def test_a_repeat_in_the_line_stays_unless_it_is_unlikely(monkeypatch: pytest.MonkeyPatch) -> None:
    line = [(0.0, 0.5, 40, 0.7), (0.5, 1.0, 40, 0.7), (1.0, 2.0, 40, 0.7)]
    monkeypatch.setattr(bass_strikes, "first_signs", lambda *_heard: ([(0, 0.51), (0, 1.0), (0, 1.5)], np.zeros((3, 1))))
    monkeypatch.setattr(bass_strikes, "second_signs", lambda *_heard: np.zeros((3, 1)))
    for chances, starts in (((0.3, 0.3, 0.3), [0.0, 0.5, 1.0]), ((0.05, 0.3, 0.9), [0.0, 1.0, 1.5]), ((0.9, 0.9, 0.1), [0.0, 0.5, 1.0])):
        monkeypatch.setattr(bass_strikes, "probabilities", lambda _trees, _rows, chances=chances: np.array(chances))
        assert [note[0] for note in struck_line(line, line, {}, np.zeros(1), np.zeros(1))] == starts


def test_nothing_to_weigh_changes_nothing() -> None:
    audio = np.zeros(RATE, np.float32)
    frames = {"onset": np.zeros((90, 88), np.float32), "note": np.zeros((90, 88), np.float32)}
    times = note_model._frame_times(90)
    assert struck_line([], [], frames, times, audio) == []
    assert struck_line([(0.1, 0.8, 40, 0.5)], [(0.1, 0.8, 40, 0.5)], frames, times, audio) == [(0.1, 0.8, 40, 0.5)]


def test_the_shipped_model_is_plain_bounded_numbers() -> None:
    saved = json.loads(bass_strikes._MODEL_PATH.read_text(encoding="utf-8"))
    assert saved["version"] == bass_strikes.BASS_STRIKES_VERSION and saved["features"] == [FIRST_COUNT, SECOND_COUNT]
    assert bass_strikes._MODEL_PATH.stat().st_size < 1_000_000


def test_older_scores_of_a_full_mix_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-v54", "score_note_count": 40, "percussion_event_count": 0,
        "transcription_version": "stem-notes-onset-" + "v15", "separation_status": "not_started",
    }
    assert score_outdated_reason(record) == "bass-strikes"
    assert score_outdated_reason({**record, "separation_status": "completed"}) != "bass-strikes"
    assert score_outdated_reason({**record, "transcription_version": "stem-notes-onset-v31"}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"bass-strikes"}}}})}}));
""")["html"]
    assert "a repeated bass note of a full mix was often written as one long note" in page
