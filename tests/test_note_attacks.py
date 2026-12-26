"""Every note starts where its pitch is struck (Cycle 89)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from app import note_model
from app.note_model import SAMPLE_RATE, pin_to_attacks, split_mix_lines, transcribe_notes
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node
from test_note_model import write


def tones(struck: list[tuple[float, int]], seconds: float, *, length: float = 0.45, attack: float = 0.004) -> np.ndarray:
    """Plucked notes with four harmonics, each ``(start, midi)``."""
    audio = np.zeros(int(seconds * SAMPLE_RATE), dtype=np.float32)
    t = np.arange(int(length * SAMPLE_RATE)) / SAMPLE_RATE
    shape = np.minimum(1, t / attack) * np.exp(-3 * t) * np.minimum(1, (length - t) / 0.02)
    for start, midi in struck:
        tone = sum(np.sin(2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * k * t) / k for k in range(1, 5))
        at = int(start * SAMPLE_RATE)
        audio[at : at + t.size] += (0.2 * shape * tone)[: audio.size - at].astype(np.float32)
    return audio


@pytest.mark.parametrize("off", [-0.06, -0.02, 0.03, 0.08, 0.13])
@pytest.mark.parametrize("midi", [31, 43, 60, 79])
def test_a_late_or_early_start_moves_to_the_attack(off: float, midi: int) -> None:
    audio = tones([(1.0, midi)], 2.0)
    [(start, end, pitch, amplitude)] = pin_to_attacks([(1.0 + off, 1.4, midi, 0.7)], audio)
    assert start == pytest.approx(1.0, abs=0.025)
    assert (end, pitch, amplitude) == (1.4, midi, 0.7)


@pytest.mark.parametrize("off", [0.0, 0.05, 0.08])
@pytest.mark.parametrize(("softly", "swells", "full"), [(0.05, 0.05, 0.09), (0.05, 0.07, 0.12), (0.1, 0.07, 0.12), (0.3, 0.07, 0.15)])
def test_a_voice_that_swells_starts_where_it_begins_to_sound(softly: float, swells: float, full: float, off: float) -> None:
    """A voice begins softly, waits, and rises the most when it has long begun (Cycle 227)."""
    t = np.arange(int(0.8 * SAMPLE_RATE)) / SAMPLE_RATE
    level = np.interp(t, [0, 0.03, swells, full, 0.78, 0.8], [0, softly, softly, 1, 1, 0])
    audio = tones([(0.6, 50), (1.3, 55)], 2.0) + (0.003 * np.random.default_rng(3).standard_normal(2 * SAMPLE_RATE)).astype(np.float32)
    voice = 0.2 * level * sum(np.sin(2 * np.pi * 440 * 2 ** (-2 / 12) * k * t) / k for k in range(1, 5))
    audio[SAMPLE_RATE : SAMPLE_RATE + t.size] += voice.astype(np.float32)
    [(start, *_rest)] = pin_to_attacks([(1.0 + off, 1.7, 67, 0.7)], audio)
    assert start == pytest.approx(1.0, abs=0.025)


def test_a_swell_on_a_note_before_is_not_mixed_up_with_it() -> None:
    """The same pitch again starts where it is struck again, not where the first one began."""
    audio = tones([(1.0, 67), (1.4, 67)], 2.2, length=0.4, attack=0.05)
    starts = [start for start, *_rest in pin_to_attacks([(1.05, 1.4, 67, 0.7), (1.45, 1.8, 67, 0.7)], audio)]
    assert starts == pytest.approx([1.0, 1.4], abs=0.03)


def test_another_instruments_attack_does_not_move_a_note() -> None:
    held = tones([(0.5, 48)], 3.0, length=2.0)
    struck = tones([(1.1, 73)], 3.0)  # shares no low harmonic with the held note
    [(start, *_rest)] = pin_to_attacks([(0.52, 2.4, 48, 0.7)], held + struck)
    assert start == pytest.approx(0.5, abs=0.025)
    [(start, *_rest)] = pin_to_attacks([(1.05, 2.4, 48, 0.7)], held)
    assert start == 1.05  # nothing is struck there, so nothing is claimed


def test_long_recordings_are_read_in_blocks_without_a_seam(monkeypatch) -> None:
    struck = [(0.0, 45)] + [(0.4 + 0.5 * index, 40 + index % 7) for index in range(18)]
    audio = tones(struck, 10.0)
    late = [(start + 0.05, start + 0.45, midi, 0.6) for start, midi in struck]
    whole = pin_to_attacks(late, audio)
    monkeypatch.setattr(note_model, "_ATTACK_BLOCK_FRAMES", 50)
    assert pin_to_attacks(late, audio) == whole
    assert [note[0] for note in whole] == pytest.approx([start for start, _midi in struck], abs=0.025)


def test_two_starts_on_one_attack_become_one_note() -> None:
    audio = tones([(1.0, 45), (1.5, 45)], 2.5)
    heard = pin_to_attacks([(0.95, 1.1, 45, 0.4), (1.06, 1.6, 45, 0.7), (1.56, 1.9, 45, 0.6), (1.02, 1.4, 57, 0.3)], audio)
    assert [(round(start, 1), midi, amplitude) for start, _end, midi, amplitude in heard if midi == 45] == [(1.0, 45, 0.7), (1.5, 45, 0.6)]
    first, second = [note for note in heard if note[2] == 45]
    assert first[1] == second[0]  # a repeated pitch ends where it is struck again
    assert pin_to_attacks([], audio) == [] and pin_to_attacks([(0.0, 0.01, 60, 0.5)], audio[:100]) == [(0.0, 0.01, 60, 0.5)]


def test_an_overtone_struck_with_its_note_is_not_the_melody() -> None:
    melody, overtone, chord = (1.0, 1.4, 74, 0.8), (1.01, 1.4, 93, 0.5), (1.0, 1.4, 60, 0.7)
    lines = split_mix_lines([chord, melody, overtone])
    assert [note[2] for note in lines["mix_melody"]] == [74]
    assert {note[2] for note in lines["mix_chords"]} == {60, 93}  # kept as heard, only not in the line
    # As strong as its neighbour, or struck later, or on no harmonic, it is a note of its own.
    for other in ((1.01, 1.4, 93, 0.7), (1.2, 1.6, 93, 0.5), (1.01, 1.4, 90, 0.5)):
        assert other[2] in [note[2] for note in split_mix_lines([chord, melody, other])["mix_melody"]]


def test_a_bass_line_is_heard_on_time(tmp_path) -> None:
    line = [(0.5 + 0.4 * index, midi) for index, midi in enumerate([33, 33, 40, 38, 36, 36, 43, 41, 33, 31])]
    events = transcribe_notes(write(tmp_path, tones(line, 5.0, length=0.38)), source_kind="bass")["events"]
    on_time = [
        any(event["midiNote"] == midi and abs(event["startSeconds"] - start) <= 0.03 for event in events) for start, midi in line
    ]
    assert sum(on_time) >= 9


def test_older_scores_with_notes_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-v63", "score_note_count": 12, "percussion_event_count": 0,
        "transcription_version": "stem-notes-onset-v6", "separation_status": "not_started",
    }
    assert score_outdated_reason(record) == "note-attacks"
    assert score_outdated_reason({**record, "score_note_count": 0}) is None
    assert score_outdated_reason({**record, "transcription_version": "stem-notes-onset-v7"}) != "note-attacks"
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"note-attacks"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "exactly where they are struck" in result["stale"]
