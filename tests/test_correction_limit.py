"""A long list of corrections never leads into a dead end (Cycle 289)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app import score_corrections
from app.score_corrections import MAX_OPERATIONS, new_operation, with_room
from test_harmony_api import make_settings
from test_score_corrections import add, build, client_for, notes_of, saved
from test_score_percussion import create_drum_job


def pitch(midi: int) -> dict:
    return {"op": "set_pitch", "target": {"noteId": "p_c"}, "midiNote": midi}


def test_what_came_before_a_reset_makes_room_only_when_it_is_needed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(score_corrections, "MAX_OPERATIONS", 3)
    one, two, three, four = (new_operation(pitch(60 + step)) for step in range(1, 5))
    reset = new_operation({"op": "reset_all"})
    assert with_room([one, two, three]) == [one, two, three]
    assert with_room([one, two, three, four]) is None
    assert with_room([one, two, three, reset]) == [one, two, three, reset]
    assert with_room([one, two, three, reset, four]) == [four]
    assert with_room([one, reset, two]) == [one, reset, two]


def test_a_full_list_says_what_to_do_and_can_be_undone_or_reset(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    monkeypatch.setattr(score_corrections, "MAX_OPERATIONS", 3)

    def heard() -> int:
        return next(note["midiNote"] for note in notes_of(saved(client, job_id)) if note["id"] == "p_c")

    def press(what: str, revision: int) -> int:
        response = client.post(f"/api/jobs/{job_id}/score/corrections/{what}", json={"expectedRevision": revision})
        assert response.status_code == 200, response.text
        return response.json()["revision"]

    with client_for(settings) as client:
        build(client, job_id)
        for step in range(3):
            assert add(client, job_id, step, pitch(62 + step)).status_code == 200
        full = add(client, job_id, 3, pitch(66))
        assert full.status_code == 409
        assert "Undo" in full.json()["detail"] and "Take out my corrections" in full.json()["detail"]
        assert heard() == 64  # nothing is lost

        revision = press("reset", 3)
        assert heard() == 60
        revision = press("undo", revision)
        assert heard() == 64  # a reset at the limit can be undone like any other
        for _ in range(3):
            revision = press("undo", revision)
        assert heard() == 60
        for _ in range(4):
            revision = press("redo", revision)
        assert heard() == 60

        after = add(client, job_id, revision, pitch(67))
        assert after.status_code == 200, after.text
        assert after.json()["activeCount"] == 1 and heard() == 67


def test_a_whole_song_can_be_gone_through_note_by_note() -> None:
    assert MAX_OPERATIONS == 10_000
