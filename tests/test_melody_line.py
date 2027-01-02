"""The melody of a full mix is the likeliest tune, not always the highest note (Cycle 103)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from app import melody_line, note_model
from app import note_tones as note_tones_module
from app.melody_line import (
    MIN_CANDIDATES,
    likeliest_line,
    likeness_signs,
    neighbour_signs,
    note_signs,
    tone_signs,
    tune_chances,
)
from app.note_model import MIX_MELODY_MIN_MIDI, melody_candidates, split_mix_lines
from app.note_tones import HARMONICS, TONE_COUNT, note_tones
from app.score_pipeline import score_outdated_reason
from app.small_trees import load_trees, probabilities
from made_up_singer import with_singer
from test_frontend_score import SUMMARY, _run_node

TUNE = (67, 69, 71, 72, 71, 69, 67, 64, 65, 67, 69, 67, 65, 64, 62, 64)


def song(bars: int = 16, down: int = 0):
    """A held, loud voice around G4 with quick, softer broken chords around and above it, and a bass."""
    notes, struck, tune = [], {}, []

    def add(start, end, midi, strength, attack):
        notes.append((round(start, 3), round(end, 3), midi, strength))
        struck[(round(start, 3), midi)] = attack

    for beat in range(bars * 2):
        start, midi = beat * 0.8, TUNE[beat % len(TUNE)] - down
        add(start, start + 0.76, midi, 0.62, 0.5)
        tune.append((round(start, 3), midi))
        add(start, start + 0.7, 43 if beat % 2 else 36, 0.55, 0.85)
        for step, tone in enumerate((60, 64, 79, 64)):
            add(start + step * 0.2, start + step * 0.2 + 0.18, tone, 0.42, 0.9)
    return notes, struck, tune


RATE = 22_050
STRING = (1.0, 0.5, 0.25, 0.12, 0.06, 0.03, 0.02, 0.01)


def played(notes, struck, singer: int = 3):
    """The notes as sound: sung where the attack is soft, plucked and fading where it is hard."""
    audio = np.zeros(int((max(note[1] for note in notes) + 0.5) * RATE), np.float32)
    for start, end, midi, strength in notes:
        if struck[(start, midi)] < 0.6:
            continue
        time = np.arange(int((end - start) * RATE)) / RATE
        base = 440 * 2 ** ((midi - 69) / 12)
        wave = sum(level * np.sin(2 * np.pi * base * (index + 1) * time) for index, level in enumerate(STRING))
        shape = np.minimum(1, time / 0.004) * np.minimum(1, (time[-1] - time) / 0.03) * np.exp(-6 * time)
        first = int(start * RATE)
        audio[first : first + len(time)] += (0.1 * strength * wave * shape).astype(np.float32)
    tune = [(start, end, midi, 90) for start, end, midi, _strength in notes if struck[(start, midi)] < 0.6]
    return with_singer(audio, tune, np.random.default_rng(singer), len(audio) / RATE)


def shares(line, tune) -> tuple[float, float]:
    right = sum((note[0], note[2]) in set(tune) for note in line)
    return right / max(1, len(line)), right / len(tune)


def test_a_voice_under_a_busy_accompaniment_is_the_melody() -> None:
    notes, struck, tune = song()
    found = np.array([
        shares(split_mix_lines(notes, struck=struck, tones=note_tones(played(notes, struck, singer), notes))["mix_melody"], tune)
        for singer in range(8)
    ])
    assert (found.mean(axis=0) >= 0.82).all() and found.min() >= 0.65  # precision and recall per singer
    highest = shares(split_mix_lines(notes)["mix_melody"], tune)
    assert highest[0] < 0.1  # the old rule wrote the accompaniment


def test_a_low_voice_is_the_melody_as_well() -> None:
    notes, struck, tune = song(down=12)  # G3 in the middle and D3 at the bottom, below the accompaniment
    assert min(midi for _start, midi in tune) == 50
    found = []
    for singer in range(8):
        lines = split_mix_lines(notes, struck=struck, tones=note_tones(played(notes, struck, singer), notes))
        found.append(shares(lines["mix_melody"], tune))
        assert not set(lines["mix_melody"]) & set(lines["mix_bass"])  # nobody plays a note for both
    assert (np.mean(found, axis=0) >= 0.8).all(), np.round(found, 2)


@pytest.mark.parametrize("down", [0, 12])
def test_no_note_is_lost_and_the_line_never_clashes(down) -> None:
    notes, struck, _tune = song(down=down)
    lines = split_mix_lines(notes, struck=struck, tones=note_tones(played(notes, struck), notes))
    assert sum(len(line) for line in lines.values()) == len(notes)
    melody = lines["mix_melody"]
    assert all(note[2] >= MIX_MELODY_MIN_MIDI for note in melody)
    assert all(later[0] >= earlier[1] - 1e-9 for earlier, later in zip(melody, melody[1:]))


def test_a_handful_of_notes_keeps_the_highest() -> None:
    notes = [(beat * 0.5, beat * 0.5 + 0.45, midi, 0.5) for beat in range(4) for midi in (60, 64, 72)]
    assert len(notes) < MIN_CANDIDATES
    assert [note[2] for note in split_mix_lines(notes, struck={}, tones=np.zeros((len(notes), TONE_COUNT)))["mix_melody"]] == [72] * 4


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
    assert whole.shape == (len(candidates), melody_line.SIGN_COUNT) and np.isfinite(whole).all()


def test_what_may_be_an_overtone_or_is_quick_is_judged_too() -> None:
    notes = [(0.0, 1.0, 64, 0.8), (0.0, 1.0, 83, 0.4), (0.0, 0.05, 70, 0.8), (0.0, 0.07, 71, 0.8), (0.0, 1.0, 50, 0.8)]
    assert melody_candidates([*notes, (0.0, 1.0, MIX_MELODY_MIN_MIDI - 1, 0.8)]) == [0, 1, 3, 4]


def test_the_line_goes_on_while_its_last_note_rings() -> None:
    # Every note seems to last through the next one, as in a hall.
    notes = [(beat * 0.5, beat * 0.5 + 0.95, midi, 0.5) for beat, midi in enumerate((67, 69, 71, 72))]
    everyone = [0, 1, 2, 3]
    assert likeliest_line(notes, everyone, np.full(4, 0.9)) == everyone
    line = split_mix_lines(notes)  # too few to judge: the old rule keeps one of two
    assert len(line["mix_melody"]) == 2
    # It costs something, so a doubtful note does not cut a held one short.
    held = [(0.0, 4.0, 72, 0.5), (1.0, 1.4, 67, 0.5)]
    assert likeliest_line(held, [0, 1], np.array([0.9, 0.3])) == [0]
    # Notes of one chord are never two notes of a tune.
    chord = [(0.0, 1.0, 64, 0.5), (0.03, 1.0, 67, 0.5), (0.05, 1.0, 72, 0.5)]
    assert likeliest_line(chord, [0, 1, 2], np.array([0.8, 0.9, 0.7])) == [1]
    assert likeliest_line([], [], np.array([])) == []


def test_the_shipped_model_is_plain_bounded_numbers() -> None:
    saved = json.loads(melody_line._MODEL_PATH.read_text(encoding="utf-8"))
    assert saved["version"] == melody_line.MELODY_LINE_VERSION
    assert melody_line._MODEL_PATH.stat().st_size < 6_500_000
    notes, struck, _tune = song()
    chances = tune_chances(notes, melody_candidates(notes), struck, note_tones(played(notes, struck), notes), MIX_MELODY_MIN_MIDI)
    assert ((chances > 0) & (chances < 1)).all()


def test_a_voice_and_a_string_sound_different_and_each_like_itself() -> None:
    notes, struck, _tune = song()
    tones = note_tones(played(notes, struck), notes)
    assert tones.shape == (len(notes), TONE_COUNT) and np.isfinite(tones).all()
    sung = np.array([struck[(note[0], note[2])] < 0.6 for note in notes])
    end = tones[:, HARMONICS + 1]
    assert np.median(end[sung]) > np.median(end[~sung]) + 0.5  # the string fades
    chances = np.where(sung, 0.9, 0.1)
    signs = likeness_signs(tones, chances)
    assert signs.shape[1] + melody_line.PLACE_COUNT == melody_line.CONTEXT_COUNT
    assert np.median(signs[sung, 0]) < np.median(signs[~sung, 0])  # nearer to the tune's colour
    assert tone_signs(tones).shape[1] + melody_line.SIGN_COUNT == melody_line.FEATURE_COUNT


def test_tones_are_measured_the_same_in_blocks(monkeypatch: pytest.MonkeyPatch) -> None:
    notes, struck, _tune = song()
    audio = played(notes, struck)
    whole = note_tones(audio, notes)
    monkeypatch.setattr(note_tones_module, "_BLOCK_FRAMES", 100)
    assert np.allclose(note_tones(audio, notes), whole, atol=1e-3)
    assert note_tones(audio, []).shape == (0, TONE_COUNT)
    # A note at the very end of the recording, and one after it.
    late = note_tones(audio, [(len(audio) / RATE - 0.02, len(audio) / RATE, 60, 0.5), (len(audio) / RATE + 1, len(audio) / RATE + 2, 60, 0.5)])
    assert np.isfinite(late).all() and not late[1].any()


def test_a_note_is_not_compared_with_itself() -> None:
    tones = np.random.default_rng(0).normal(size=(30, TONE_COUNT))
    chances = np.zeros(30)
    chances[4] = 1.0
    signs = likeness_signs(tones, chances)
    assert signs[4, 0] > 0.0 and np.isfinite(signs).all()


def test_trees_are_read_as_written() -> None:
    trees = load_trees({"base": 0.0, "trees": [[[0, 0, 0], [0.5, 0, 0], [1, -1, -1], [2, -1, -1], [0, 2.0, -2.0]]]})
    assert probabilities(trees, np.array([[0.5], [0.6]])) == pytest.approx([1 / (1 + np.exp(-2)), 1 / (1 + np.exp(2))])


def test_the_app_needs_no_training_library() -> None:
    code = "import sys, app.note_model; print(any(name.split('.')[0] in ('sklearn', 'lxml') for name in sys.modules))"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True, cwd=note_model.MODEL_PATH.parents[3])
    assert done.stdout.strip() == "False"


def test_older_scores_of_a_full_mix_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-v76", "score_note_count": 40, "percussion_event_count": 0,
        "transcription_version": "stem-notes-onset-v10", "separation_status": "not_started",
    }
    assert score_outdated_reason(record) == "mix-melody"
    assert score_outdated_reason({**record, "separation_status": "completed"}) != "mix-melody"
    assert score_outdated_reason({**record, "transcription_version": "stem-notes-onset-v31"}) is None
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"mix-melody"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "always its highest note" in result["stale"]


def test_scores_from_before_the_tone_of_a_note_counted_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-v76", "score_note_count": 40, "percussion_event_count": 0,
        "transcription_version": "stem-notes-onset-v14", "separation_status": "not_started",
    }
    assert score_outdated_reason(record) == "melody-tone"
    assert score_outdated_reason({**record, "separation_status": "completed"}) != "melody-tone"
    assert score_outdated_reason({**record, "score_note_count": 0}) is None
    assert score_outdated_reason({**record, "transcription_version": "stem-notes-onset-v31"}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"melody-tone"}}}})}}));
""")["html"]
    assert "the tone of a voice or instrument helped to find the melody" in page


def test_a_tune_that_is_silent_for_most_of_the_song_is_let_out() -> None:
    from app.melody_line import full_enough_line, likeliest_line

    tune = [(0.5 * beat, 0.5 * beat + 0.45, 72 + beat % 5, 0.5) for beat in range(40)]
    others = [(0.5 * beat, 0.5 * beat + 0.45, 55, 0.5) for beat in range(40)]
    notes = [*tune, *others]
    unsure = np.array([0.2] * 40 + [0.02] * 40)  # another instrument sounds like the tune, which is still the likelier one
    assert likeliest_line(notes, range(80), unsure, lenience=0.5) == []
    assert full_enough_line(notes, range(80), unsure, lenience=0.5) == list(range(40))
    # A song without a tune stays without one, and a tune that is heard keeps its rests.
    assert full_enough_line(notes, range(80), np.full(80, 0.02), lenience=0.5) == []
    half = np.array([0.9, 0.2] * 20 + [0.02] * 40)
    assert full_enough_line(notes, range(80), half, lenience=0.5) == list(range(0, 40, 2))
    assert full_enough_line([], [], np.zeros(0)) == []
