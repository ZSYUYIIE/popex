"""A held note with vibrato stays one note; a repeated one stays repeated (Cycle 90)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from app import note_model
from app.note_model import MIDI_OFFSET, SAMPLE_RATE, join_held_notes, struck_strengths, transcribe_mix_lines, transcribe_notes
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node
from test_note_model import write


def test_a_note_continues_unless_it_is_struck_again() -> None:
    broken = [(1.0, 1.4, 76, 0.6), (1.42, 1.8, 76, 0.8), (1.8, 2.4, 76, 0.5), (2.0, 2.2, 79, 0.4)]
    faint = {(start, midi): 0.5 for start, _end, midi, _strength in broken}
    assert join_held_notes(broken, faint, 0.65) == [(1.0, 2.4, 76, 0.8), (2.0, 2.2, 79, 0.4)]
    assert join_held_notes(broken, {**faint, (1.42, 76): 0.9}, 0.65) == [(1.0, 1.4, 76, 0.6), (1.42, 2.4, 76, 0.8), (2.0, 2.2, 79, 0.4)]
    assert join_held_notes(broken, faint, 0.5) == broken  # each line has its own limit
    assert join_held_notes(broken, {}, 0.65) == broken  # nothing is joined without evidence
    apart = [(1.0, 1.4, 76, 0.6), (1.6, 1.9, 76, 0.6)]
    assert join_held_notes(apart, {(1.6, 76): 0.1}, 0.65) == apart


def test_the_attack_is_read_near_the_start_on_the_notes_own_pitch() -> None:
    onsets = np.zeros((200, 88), dtype=np.float32)
    frame = int(np.searchsorted(note_model._frame_times(200), 1.0))
    onsets[frame + 3, 60 - MIDI_OFFSET] = 0.8
    onsets[frame, 64 - MIDI_OFFSET] = 0.9
    notes = [(1.0, 1.5, 60, 0.6), (1.5, 1.9, 60, 0.6), (30.0, 31.0, 60, 0.6)]
    struck = struck_strengths(notes, {"onset": onsets})
    assert struck == {(1.0, 60): pytest.approx(0.8), (1.5, 60): 0.0, (30.0, 60): 0.0}


def _voice(moments: list[tuple[float, float, int, bool]], seconds: float) -> np.ndarray:
    """Soft tones, each ``(start, length, midi, wavering)``."""
    audio = np.zeros(int(seconds * SAMPLE_RATE), dtype=np.float32)
    for start, length, midi, wavering in moments:
        t = np.arange(int(length * SAMPLE_RATE)) / SAMPLE_RATE
        bend, dip, swell = (0.035, 0.45, 0.08) if wavering else (0.0, 0.0, 0.02)
        phase = 2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * (t - bend / (2 * np.pi * 5.5) * np.cos(2 * np.pi * 5.5 * t))
        shape = np.minimum(1, t / swell) * np.minimum(1, (length - t) / 0.05) * (1 - dip * np.sin(np.pi * 5.5 * t) ** 2)
        at = int(start * SAMPLE_RATE)
        audio[at : at + t.size] += (0.2 * shape * sum(np.sin(k * phase) / k for k in range(1, 5))).astype(np.float32)
    return audio


SONG = [(0.5, 2.4, 74, True), (3.2, 0.45, 69, False), (3.7, 0.45, 69, False), (4.2, 0.45, 69, False)]


@pytest.mark.parametrize("source", ["vocals", "mix"])
def test_a_wavering_note_is_whole_and_repeats_survive(tmp_path, source: str) -> None:
    path = write(tmp_path, _voice(SONG, 5.0))
    if source == "vocals":
        events = transcribe_notes(path, source_kind="vocals")["events"]
    else:
        events = transcribe_mix_lines(path)[0]["events"]
    held = [event for event in events if event["midiNote"] == 74]
    assert len(held) == 1 and held[0]["endSeconds"] - held[0]["startSeconds"] > 2.0
    assert [round(event["startSeconds"], 1) for event in events if event["midiNote"] == 69] == [3.2, 3.7, 4.2]


def test_the_wavering_note_would_be_broken_without_joining(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(note_model, "join_held_notes", lambda notes, _struck, _surely: list(notes))
    events = transcribe_notes(write(tmp_path, _voice(SONG, 5.0)), source_kind="vocals")["events"]
    assert sum(event["midiNote"] == 74 for event in events) >= 3


def test_older_scores_with_notes_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-v53", "score_note_count": 12, "percussion_event_count": 0,
        "transcription_version": "stem-notes-onset-v7",
    }
    assert score_outdated_reason(record) == "held-notes"
    assert score_outdated_reason({**record, "score_note_count": 0}) is None
    assert score_outdated_reason({**record, "transcription_version": "stem-notes-onset-v8"}) != "held-notes"
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"held-notes"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "a held note with vibrato" in result["stale"]
