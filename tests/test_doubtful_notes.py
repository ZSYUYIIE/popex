"""The marked notes are those that may not have been played (Cycle 211)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app import note_model
from app.note_model import DOUBT_WARNING, PLAYED_CHANCE, is_doubtful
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
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v74", "transcription_version": "stem-notes-onset-v33"}) is None
    assert score_outdated_reason({**record, "score_note_count": 0}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"doubtful-notes"}}}})}}));
""")["html"]
    assert "marks every note that was heard faintly" in page
