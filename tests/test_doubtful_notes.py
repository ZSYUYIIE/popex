"""The marked notes are those that may not have been played (Cycle 211)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from app import note_model
from app.faint_notes import SoftNotes
from app.note_model import DOUBT_WARNING, LINE_CHANCE, PLAYED_CHANCE, is_doubtful
from app.note_tones import TONE_COUNT
from app.score_corrections import apply_corrections, new_operation
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node
from test_score_corrections import add, build, client_for, create_drum_job, make_settings, saved, stored_document


def heard(kind: str, *notes: tuple[float, float | None]) -> list[dict]:
    """Raw events of notes with a loudness and, where it is known, a chance of being played."""
    line = [(float(index), index + 0.5, 60, loudness) for index, (loudness, _chance) in enumerate(notes)]
    played = {(float(index), 60): chance for index, (_loudness, chance) in enumerate(notes) if chance is not None}
    return note_model._events_from_notes(line, kind, 60.0, played=played)[0]


def test_a_faint_note_that_was_surely_played_is_not_doubtful() -> None:
    faint, loud, unknown, quiet = heard("mix_chords", (0.3, 0.97), (0.9, 0.6), (0.7, None), (0.3, None))
    assert [is_doubtful(event) for event in (faint, loud, unknown, quiet)] == [False, True, False, True]
    assert faint["rawFeatureSummary"] == {PLAYED_CHANCE: 0.97} and DOUBT_WARNING in loud["warnings"]
    assert "rawFeatureSummary" not in unknown


def test_the_tune_and_the_bass_of_a_mix_are_doubted_less_than_the_chords() -> None:
    # They are picked by what comes before and after too, so more of their less likely notes are right.
    for line in ("mix_melody", "mix_bass"):
        assert [is_doubtful(event) for event in heard(line, (0.8, 0.5), (0.8, 0.3))] == [False, True]
        # A repeat of a heard note has no chance of its own; how faint it is says nothing.
        assert [is_doubtful(event) for event in heard(line, (0.3, None))] == [False]
    assert [is_doubtful(event) for event in heard("mix_chords", (0.8, 0.6), (0.8, 0.85))] == [True, False]


def test_the_tune_and_the_bass_are_doubted_by_how_likely_a_note_belongs_to_them() -> None:
    line = [(float(index), index + 0.5, 60, 0.8) for index in range(4)]
    played = {(0.0, 60): 0.99, (1.0, 60): 0.2, (2.0, 60): 0.2, (3.0, 60): 0.99}
    belongs = {(0.0, 60): 0.3, (1.0, 60): 0.9, (2.0, 60): None}
    for kind in ("mix_melody", "mix_bass"):
        events = note_model._events_from_notes(line, kind, 60.0, played=played, belongs=belongs)[0]
        # Surely played, but by another instrument; surely of the line; and two where only the chance of being played is known.
        assert [is_doubtful(event) for event in events] == [True, False, True, False]
        assert events[0]["rawFeatureSummary"] == {PLAYED_CHANCE: 0.99, LINE_CHANCE: 0.3}
        assert events[2]["rawFeatureSummary"] == {PLAYED_CHANCE: 0.2}


def test_the_choice_of_a_line_says_how_likely_its_notes_belong_to_it(monkeypatch: pytest.MonkeyPatch) -> None:
    tune = [(beat * 0.5, beat * 0.5 + 0.45, 72 + beat * 5 % 7, 0.7) for beat in range(40)]
    chords = [(beat * 0.5, beat * 0.5 + 0.45, midi, 0.5) for beat in range(40) for midi in (55, 59)]
    low = [(beat * 0.5, beat * 0.5 + 0.45, 33 + beat // 8 % 3, 0.8) for beat in range(40)]
    notes = [*tune, *chords, *low]
    monkeypatch.setattr(note_model, "tune_chances_again", lambda heard, candidates, *_known: np.array(
        [0.7 if heard[index][2] >= 72 else 0.1 for index in candidates]))
    belongs: dict = {}
    lines = note_model.split_mix_lines(
        notes, struck={}, tones=np.zeros((len(notes), TONE_COUNT)), played={(note[0], note[2]): 0.9 for note in notes},
        soft=SoftNotes([], np.zeros(0), np.zeros((0, TONE_COUNT))), belongs=belongs,
    )
    assert {belongs[note[0], note[2]] for note in lines["mix_melody"]} == {0.7}
    assert lines["mix_bass"] and all(0 < belongs[note[0], note[2]] < 1 for note in lines["mix_bass"])


@pytest.fixture
def song(tmp_path: Path):
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        yield client, job_id, stored_document(settings, job_id)


def test_the_saved_score_says_which_notes_to_check(song) -> None:
    client, job_id, document = song
    notes = {note["id"]: note for bar in saved(client, job_id)["measures"] for note in bar["notes"]}
    doubted = {bar_note["id"] for bar in document["measures"] for bar_note in bar["notes"] if DOUBT_WARNING in bar_note["sourceWarnings"]}
    assert {name for name, note in notes.items() if note["doubtful"]} == doubted
    assert all("doubtful" not in note for bar in document["measures"] for note in bar["notes"])  # the file stays as it was


def test_a_note_that_was_corrected_is_not_doubtful_any_more(song) -> None:
    client, job_id, document = song
    note = document["measures"][0]["notes"][0]
    note["sourceWarnings"] = [DOUBT_WARNING]
    corrected, _ = apply_corrections(document, [new_operation({"op": "set_pitch", "target": {"noteId": note["id"]}, "midiNote": note["midiNote"] + 1})])
    changed = next(item for bar in corrected["measures"] for item in bar["notes"] if item["id"] == note["id"])
    assert changed["sourceWarnings"] == [] and note["sourceWarnings"] == [DOUBT_WARNING]


def test_scores_that_mark_all_faint_notes_say_so() -> None:
    record = {"score_version": "score-pipeline-v56", "transcription_version": "stem-notes-onset-v32", "score_note_count": 40}
    assert score_outdated_reason(record) == "doubtful-notes"
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v76", "transcription_version": "stem-notes-onset-v33"}) is None
    assert score_outdated_reason({**record, "score_note_count": 0}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"doubtful-notes"}}}})}}));
""")["html"]
    assert "marks every note that was heard faintly" in page
