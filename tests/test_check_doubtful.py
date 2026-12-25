"""Going through the doubtful notes, one press each (Cycle 212)."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from app.note_model import DOUBT_WARNING
from app.score_corrections import CorrectionError, apply_corrections, new_operation, validate_operation
from test_roll_corrections import _roll
from test_score_corrections import add, build, client_for, create_drum_job, make_settings, saved, stored_document

DOUBTS = """
note("high").doubtful=true;note("third").doubtful=true;note("end").doubtful=false;
const at=id=>{id?R.rollChoices.set("s",id):R.rollChoices.delete("s");return R.nextDoubtful("s")?.note.id??null};
"""


@pytest.fixture
def song(tmp_path: Path):
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        yield client, job_id, stored_document(settings, job_id)


def right(note_id: str) -> dict:
    return {"op": "confirm_note", "target": {"noteId": note_id}}


def test_a_note_that_is_right_loses_its_mark_and_nothing_else(song) -> None:
    _client, _job_id, document = song
    document = copy.deepcopy(document)
    note = document["measures"][0]["notes"][0]
    note["sourceWarnings"] = ["Heard softly.", DOUBT_WARNING]
    corrected, report = apply_corrections(document, [new_operation(right(note["id"]))])
    changed = next(item for bar in corrected["measures"] for item in bar["notes"] if item["id"] == note["id"])
    assert changed == {**note, "sourceWarnings": ["Heard softly."]}
    assert report["checkedNotes"] == [note["id"]] and report["notes"] == {}  # not called edited
    with pytest.raises(CorrectionError):
        validate_operation({**right("n1"), "midiNote": 60})


def test_the_mark_goes_on_the_page_too_and_undo_brings_it_back(song, monkeypatch) -> None:
    client, job_id, _document = song
    monkeypatch.setattr("app.main._is_marked", lambda note, document: True)
    first = saved(client, job_id)["measures"][0]["notes"][0]["id"]
    doubtful = lambda view="corrected": next(note["doubtful"] for note in saved(client, job_id, view)["measures"][0]["notes"] if note["id"] == first)  # noqa: E731
    assert doubtful() is True
    assert add(client, job_id, 0, right(first)).status_code == 200
    assert doubtful() is False and doubtful("original") is True
    assert client.post(f"/api/jobs/{job_id}/score/corrections/undo", json={"expectedRevision": 1}).status_code == 200
    assert doubtful() is True
    assert add(client, job_id, 2, right("gone")).status_code == 422


def test_the_next_doubtful_note_is_found_from_anywhere() -> None:
    result = _roll(DOUBTS + """
console.log(JSON.stringify({start:at(null),low:at("low"),last:at("end"),self:at("high"),hit:(song.measures[1].notes[0].doubtful=false,at("high"))}));
""")
    # In the order of the music, and from the end on from the start again.
    assert result == {"start": "high", "low": "third", "last": "high", "self": "third", "hit": "high"}


def test_the_panel_asks_about_a_doubtful_note_first() -> None:
    result = _roll(DOUBTS + """
at(null);const none=R.renderRollPanel(job,song);at("low");const sure=R.renderRollPanel(job,song);at("high");const asked=R.renderRollPanel(job,song);
const made=change=>R.rollOperation(song,note(change),"confirm");note("third").doubtful=false;const last=R.renderRollPanel(job,song);
note("high").doubtful=false;const clear=R.renderRollPanel(job,song);console.log(JSON.stringify({none,sure,asked,last,clear,confirm:(note("high").doubtful=true,made("high")),nothing:made("low")}));
""")
    assert "Check the doubtful notes (2)" in result["none"] and "Next doubtful note (2)" in result["sure"]
    asked = result["asked"]
    assert asked.index("It is right") < asked.index(">Delete<") < asked.index("Next (1)") < asked.index(">Lower<") and asked.count(">Delete<") == 1
    assert "It is right" not in result["sure"] and "It is right" in result["last"] and "Next (" not in result["last"]
    assert "doubtful" not in result["clear"]
    assert validate_operation(result["confirm"]["operation"]) == {"op": "confirm_note", "target": {"noteId": "high"}}
    assert result["confirm"]["said"].endswith("is right. No doubtful notes are left.") and result["nothing"] is None


def test_notes_are_called_what_the_score_calls_them() -> None:
    result = _roll("""
song.tonality={keySignature:{fifths:-2}};note("low").noteName="Db4";note("low").midiNote=61;R.rollChoices.set("s","low");
console.log(JSON.stringify({panel:R.renderRollPanel(job,song),said:R.rollOperation(song,note("low"),"octave-up").said}));
""")
    assert "<strong>Db4</strong>" in result["panel"] and 'aria-label="Raise Db4 by a semitone"' in result["panel"]
    assert result["said"] == "Db4 is now Db5."
