"""Going through the doubtful notes, one press each (Cycle 212)."""

from __future__ import annotations

import copy
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from app.note_model import DOUBT_WARNING
from app.score_artifacts import validate_score_artifact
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


def test_doubtful_notes_are_grey_on_the_sheet_until_someone_checks_them(song, monkeypatch) -> None:
    client, job_id, document = song
    first = document["measures"][0]["notes"][0]["id"]
    monkeypatch.setattr("app.main._is_marked", lambda note, document: note["id"] == first)
    url = f"/api/jobs/{job_id}/score/saved/download?format=musicxml"
    grey = lambda more="&doubtful=grey": client.get(url + more).text.count('<notehead color="#949494">')  # noqa: E731
    count = lambda: client.get(f"/api/jobs/{job_id}/score/saved?includeMeasures=false").json()["counts"]["doubtfulNotes"]  # noqa: E731
    assert grey() >= 1 and count() == 1
    assert "#949494" not in client.get(url).text  # downloads are black
    root = ET.fromstring(client.get(f"{url}&doubtful=grey").text)
    order = [child.tag for child in next(note for note in root.iter("note") if note.find("notehead[@color]") is not None)]
    assert order.index("voice") < order.index("notehead") < order.index("staff")  # as MusicXML wants it
    assert add(client, job_id, 0, right(first)).status_code == 200
    assert grey() == 0 and count() == 0
    assert grey("&doubtful=grey&view=original") >= 1
    assert client.get(f"{url}&doubtful=red").status_code == 422
    assert client.get(f"/api/jobs/{job_id}/score/saved/download?format=midi&doubtful=grey").status_code == 422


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
    assert "<strong>Db4</strong>" in result["panel"] and 'aria-label="Higher, raise Db4 by a semitone"' in result["panel"]
    assert result["said"] == "Db4 is now Db5."


def doubted(document: dict, *places: int) -> list[str]:
    """Mark notes by their place in the score, and return their names."""
    notes = [note for bar in document["measures"] for note in bar["notes"]]
    for place in places:
        notes[place]["sourceWarnings"] = [DOUBT_WARNING]
    return [note["id"] for note in notes]


def test_what_is_still_doubtful_is_left_out_at_once(song) -> None:
    _client, _job_id, document = song
    document = copy.deepcopy(document)
    names = doubted(document, 0, 1, 2)
    pristine = copy.deepcopy(document)
    operations = [new_operation(right(names[1])), new_operation({"op": "leave_out_doubtful"})]
    corrected, report = apply_corrections(document, operations)
    left = [note["id"] for bar in corrected["measures"] for note in bar["notes"]]
    assert left == [name for name in names if name not in (names[0], names[2])]
    assert [item["id"] for item in report["deletedNotes"]] == [names[0], names[2]] and report["applied"] == [item["id"] for item in operations]
    assert corrected["counts"]["notes"] == len(left) and document == pristine
    validate_score_artifact(corrected)
    with pytest.raises(CorrectionError):
        validate_operation({"op": "leave_out_doubtful", "target": {}})


def test_a_score_from_before_the_marks_asks_for_a_new_draft(song) -> None:
    _client, _job_id, document = song
    operation = new_operation({"op": "leave_out_doubtful"})
    assert apply_corrections(document, [operation])[1]["applied"] == [operation["id"]]  # nothing is doubtful here
    _, report = apply_corrections({**document, "schemaVersion": 26}, [operation])
    assert "draft it again" in report["notApplicable"][0]["reason"]


def test_the_panel_offers_to_leave_them_out_only_while_there_are_some() -> None:
    result = _roll(DOUBTS + """
at(null);const some=R.renderRollPanel(job,song);at("high");const chosen=R.renderRollPanel(job,song);note("high").doubtful=note("third").doubtful=false;at(null);
console.log(JSON.stringify({some,chosen,none:R.renderRollPanel(job,song)}));
""")
    assert "Leave out the doubtful notes" in result["some"] and "Leave out" not in result["chosen"] and "Leave out" not in result["none"]
