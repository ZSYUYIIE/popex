"""The melody of a full mix is the likeliest tune, not always the highest note (Cycle 103)."""

from __future__ import annotations

import json
import subprocess
import sys

import numpy as np
import pytest

from app import melody_line, note_model
from app.melody_line import MIN_CANDIDATES, likeliest_line, neighbour_signs, note_signs, tune_chances
from app.note_model import MIX_MELODY_MIN_MIDI, melody_candidates, split_mix_lines
from app.score_pipeline import score_outdated_reason
from app.small_trees import load_trees, probabilities
from test_frontend_score import SUMMARY, _run_node

TUNE = (67, 69, 71, 72, 71, 69, 67, 64, 65, 67, 69, 67, 65, 64, 62, 64)


def song(bars: int = 16):
    """A held, loud voice around G4 with quick, softer broken chords around and above it, and a bass."""
    notes, struck, tune = [], {}, []

    def add(start, end, midi, strength, attack):
        notes.append((round(start, 3), round(end, 3), midi, strength))
        struck[(round(start, 3), midi)] = attack

    for beat in range(bars * 2):
        start, midi = beat * 0.8, TUNE[beat % len(TUNE)]
        add(start, start + 0.76, midi, 0.62, 0.5)
        tune.append((round(start, 3), midi))
        add(start, start + 0.7, 43 if beat % 2 else 36, 0.55, 0.85)
        for step, tone in enumerate((60, 64, 79, 64)):
            add(start + step * 0.2, start + step * 0.2 + 0.18, tone, 0.42, 0.9)
    return notes, struck, tune


def shares(line, tune) -> tuple[float, float]:
    right = sum((note[0], note[2]) in set(tune) for note in line)
    return right / max(1, len(line)), right / len(tune)


def test_a_voice_under_a_busy_accompaniment_is_the_melody() -> None:
    notes, struck, tune = song()
    precision, recall = shares(split_mix_lines(notes, struck=struck)["mix_melody"], tune)
    assert precision >= 0.8 and recall >= 0.9
    highest = shares(split_mix_lines(notes)["mix_melody"], tune)
    assert highest[0] < 0.1  # the old rule wrote the accompaniment


def test_no_note_is_lost_and_the_line_never_clashes() -> None:
    notes, struck, _tune = song()
    lines = split_mix_lines(notes, struck=struck)
    assert sum(len(line) for line in lines.values()) == len(notes)
    melody = lines["mix_melody"]
    assert all(note[2] >= MIX_MELODY_MIN_MIDI for note in melody)
    assert all(later[0] >= earlier[1] - 1e-9 for earlier, later in zip(melody, melody[1:]))


def test_a_handful_of_notes_keeps_the_highest() -> None:
    notes = [(beat * 0.5, beat * 0.5 + 0.45, midi, 0.5) for beat in range(4) for midi in (60, 64, 72)]
    assert len(notes) < MIN_CANDIDATES
    assert [note[2] for note in split_mix_lines(notes, struck={})["mix_melody"]] == [72] * 4


def test_the_likeliest_set_of_notes_wins_over_one_likely_note() -> None:
    notes = [(0.0, 2.0, 80, 0.5), (0.0, 0.9, 60, 0.5), (1.0, 1.9, 62, 0.5), (2.0, 3.0, 64, 0.5)]
    chances = np.array([0.75, 0.7, 0.7, 0.05])
    assert likeliest_line(notes, [0, 1, 2, 3], chances) == [1, 2]
    assert likeliest_line(notes, [0, 3], chances[[0, 3]]) == [0]
    assert likeliest_line(notes, [3], np.array([0.05])) == []


def test_long_songs_are_described_the_same_in_blocks(monkeypatch: pytest.MonkeyPatch) -> None:
    notes, struck, _tune = song()
    candidates = melody_candidates(notes)
    whole = note_signs(notes, candidates, struck, MIX_MELODY_MIN_MIDI)
    around = neighbour_signs(notes, candidates, np.linspace(0, 1, len(candidates)))
    monkeypatch.setattr(melody_line, "_BLOCK", 7)
    assert np.allclose(note_signs(notes, candidates, struck, MIX_MELODY_MIN_MIDI), whole)
    assert np.allclose(neighbour_signs(notes, candidates, np.linspace(0, 1, len(candidates))), around)
    assert whole.shape == (len(candidates), melody_line.FEATURE_COUNT) and np.isfinite(whole).all()


def test_overtones_and_short_notes_are_no_candidates() -> None:
    notes = [(0.0, 1.0, 64, 0.8), (0.0, 1.0, 83, 0.4), (0.0, 0.05, 70, 0.8), (0.0, 1.0, 50, 0.8)]
    assert melody_candidates(notes) == [0]


def test_the_shipped_model_is_plain_bounded_numbers() -> None:
    saved = json.loads(melody_line._MODEL_PATH.read_text(encoding="utf-8"))
    assert saved["version"] == melody_line.MELODY_LINE_VERSION
    assert melody_line._MODEL_PATH.stat().st_size < 1_000_000
    notes, struck, _tune = song()
    chances = tune_chances(notes, melody_candidates(notes), struck, MIX_MELODY_MIN_MIDI)
    assert ((chances > 0) & (chances < 1)).all()


def test_trees_are_read_as_written() -> None:
    trees = load_trees({"base": 0.0, "trees": [[[0, 0, 0], [0.5, 0, 0], [1, -1, -1], [2, -1, -1], [0, 2.0, -2.0]]]})
    assert probabilities(trees, np.array([[0.5], [0.6]])) == pytest.approx([1 / (1 + np.exp(-2)), 1 / (1 + np.exp(2))])


def test_the_app_needs_no_training_library() -> None:
    code = "import sys, app.note_model; print(any(name.split('.')[0] in ('sklearn', 'lxml') for name in sys.modules))"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True, cwd=note_model.MODEL_PATH.parents[3])
    assert done.stdout.strip() == "False"


def test_older_scores_of_a_full_mix_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-v40", "score_note_count": 40, "percussion_event_count": 0,
        "transcription_version": "stem-notes-onset-v10", "separation_status": "not_started",
    }
    assert score_outdated_reason(record) == "mix-melody"
    assert score_outdated_reason({**record, "separation_status": "completed"}) != "mix-melody"
    assert score_outdated_reason({**record, "transcription_version": "stem-notes-onset-v13"}) is None
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"mix-melody"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "always its highest note" in result["stale"]
