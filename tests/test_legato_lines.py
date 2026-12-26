"""A stem's line keeps the next note when the one before it still rings (Cycle 87)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from app.note_model import SAMPLE_RATE, one_line, transcribe_notes
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node
from test_note_model import write


def test_every_note_of_a_ringing_line_is_kept_and_ends_where_the_next_begins() -> None:
    sung = [(0.0, 0.8, 60, 0.6), (0.5, 1.3, 62, 0.8), (1.0, 1.8, 64, 0.65), (1.5, 2.2, 65, 0.8)]
    assert one_line(sung) == [(0.0, 0.5, 60, 0.6), (0.5, 1.0, 62, 0.8), (1.0, 1.5, 64, 0.65), (1.5, 2.2, 65, 0.8)]


@pytest.mark.parametrize(
    ("rivals", "kept"),
    [
        ([(0.0, 1.0, 60, 0.9), (0.02, 1.2, 67, 0.4)], 60),  # a harmony that starts together
        ([(0.0, 2.0, 60, 0.9), (0.4, 1.2, 72, 0.4)], 60),  # an overtone inside a longer note
        ([(0.0, 2.0, 60, 0.4), (0.4, 1.2, 72, 0.9)], 72),
        ([(0.0, 2.0, 36, 0.8), (0.4, 2.4, 48, 0.4)], 36),  # the faint overtone of a long bass note outlasts it
        ([(0.0, 1.0, 60, 0.9), (0.4, 1.02, 72, 0.4)], 60),  # ends together with it
        ([(0.0, 2.0, 60, 0.5), (0.4, 1.9, 72, 0.6)], 72),  # stronger, but too early to be the next note
    ],
)
def test_notes_that_sound_at_once_still_compete(rivals, kept: int) -> None:
    assert [note[2] for note in one_line(rivals)] == [kept]


def test_a_stronger_note_well_into_a_ringing_one_is_the_next_note() -> None:
    assert [note[2] for note in one_line([(0.0, 2.0, 60, 0.5), (0.9, 1.8, 62, 0.6)])] == [60, 62]


def test_a_line_never_overlaps_itself() -> None:
    pick = np.random.default_rng(3)
    for _ in range(50):
        starts = np.sort(pick.uniform(0, 20, 40))
        notes = [
            (float(start), float(start + length), int(midi), float(strength))
            for start, length, midi, strength in zip(
                starts, pick.uniform(0.1, 1.5, 40), pick.integers(40, 80, 40), pick.uniform(0.3, 1, 40)
            )
        ]
        line = one_line(notes)
        assert all(first[1] <= second[0] + 0.03 for first, second in zip(line, line[1:]))
        assert all(end > start for start, end, _midi, _strength in line)
        assert {(note[0], note[2]) for note in line} <= {(note[0], note[2]) for note in notes}


def test_a_melody_with_long_releases_is_heard_whole(tmp_path) -> None:
    melody = [67, 69, 71, 72, 74, 72, 71, 69]
    step = 0.4
    audio = np.zeros(int(SAMPLE_RATE * (len(melody) * step + 1.0)), dtype="float32")
    for index, midi in enumerate(melody):
        t = np.arange(int(SAMPLE_RATE * 0.9)) / SAMPLE_RATE
        # Each note rings half a second into the next ones, as with reverb.
        shape = np.minimum(1, t / 0.01) * np.exp(-np.clip(t - step, 0, None) / 0.15)
        tone = sum(np.sin(2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * k * t) / k for k in (1, 2, 3))
        start = int(index * step * SAMPLE_RATE)
        audio[start : start + len(t)] += (0.2 * shape * tone).astype("float32")
    events = transcribe_notes(write(tmp_path, audio), source_kind="vocals")["events"]
    heard = {(round(event["startSeconds"] / step), event["midiNote"]) for event in events}
    # The model itself mistakes one of these eight; before, only five were left.
    assert len(set(enumerate(melody)) & heard) >= 7


def test_only_older_scores_from_stems_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-v62", "score_note_count": 12, "percussion_event_count": 0,
        "transcription_version": "stem-notes-onset-v5", "separation_status": "completed",
    }
    assert score_outdated_reason(record) == "legato-lines"
    assert score_outdated_reason({**record, "separation_status": "not_started"}) != "legato-lines"
    assert score_outdated_reason({**record, "transcription_version": "stem-notes-onset-v6"}) != "legato-lines"
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"legato-lines"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "the one before it still rang" in result["stale"]
