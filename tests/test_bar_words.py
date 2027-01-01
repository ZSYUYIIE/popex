"""Words and dynamics a musician writes at a bar (Cycle 432)."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from xml.etree import ElementTree

import pytest

from app.bar_words import DYNAMICS, dynamic_and_words
from app.score_artifacts import ScoreArtifactError, validate_score_artifact
from app.score_construction import score_to_midi_bytes, score_to_musicxml_text
from app.score_corrections import CorrectionError, anchor_operations, apply_corrections, new_operation, validate_operation
from app.score_pipeline import score_export_document
from test_frontend_score import _run_node
from test_harmony_api import make_settings
from test_old_drafts import _draft
from test_score_corrections import EDIT_DETAIL, EDIT_JOB, add, build, client_for, saved
from test_score_percussion import create_drum_job


def words(bar: int, text: str | None) -> dict:
    return {"op": "set_bar_words", "target": {"measureIndex": bar}, "words": text}


def _with(*written: tuple[int, str | None], version: int = 27) -> dict:
    return apply_corrections(_draft(version), [new_operation(words(*item)) for item in written])[0]


def _root(document: dict) -> ElementTree.Element:
    text = score_to_musicxml_text(score_export_document(document))
    return ElementTree.fromstring(text)


def _said(root: ElementTree.Element, bar: int) -> list[tuple[list[str], list[str]]]:
    """For each part: its words and its dynamics at one bar."""
    bars = [part.findall("measure")[bar] for part in root.iter("part")]
    return [([item.text for item in one.iter("words")], [mark.tag for item in one.iter("dynamics") for mark in item]) for one in bars]


def test_a_dynamic_is_told_from_words() -> None:
    assert dynamic_and_words("mf") == ("mf", None)
    assert dynamic_and_words("mf cresc.") == ("mf", "cresc.")
    assert dynamic_and_words("pp, let ring") == ("pp", "let ring")
    assert dynamic_and_words("rit.") == (None, "rit.")
    assert dynamic_and_words("Fine") == (None, "Fine")


def test_words_stand_once_and_dynamics_under_every_part() -> None:
    plain = _said(_root(_draft(27)), 1)
    said = _said(_root(_with((1, "mf let ring"))), 1)
    assert len(said) > 1
    assert "let ring" in said[0][0] and all("let ring" not in text for text, _marks in said[1:])
    assert [marks for _text, marks in said] == [["mf"]] * len(said)
    assert [[item for item in text if item != "let ring"] for text, _marks in said] == [text for text, _marks in plain]


@pytest.mark.parametrize("mark", sorted(DYNAMICS))
def test_every_dynamic_is_written_as_one(mark: str) -> None:
    assert _said(_root(_with((0, mark))), 0)[0][1] == [mark]


def test_the_words_stand_before_the_notes_of_the_bar() -> None:
    for bar in _root(_with((0, "rit."), (1, "ff"))).iter("measure"):
        tags = [item.tag for item in bar]
        marks = [at for at, item in enumerate(bar) if item.find("direction-type/dynamics") is not None]
        assert all(at < tags.index("note") for at in marks)


def test_words_can_be_changed_and_taken_away() -> None:
    assert _with((1, "rit."), (1, "a tempo"))["measures"][1]["words"] == "a tempo"
    cleared = _with((1, "rit."), (1, None))
    assert cleared["measures"] == _with()["measures"]
    assert score_to_midi_bytes(score_export_document(_with((1, "rit.")))) == score_to_midi_bytes(score_export_document(_draft(27)))


@pytest.mark.parametrize("text", ["", "  ", " rit.", "a  b", "a\nb", "<b>", "x" * 61, 5, "a\x00b"])
def test_only_one_clean_line_is_taken(text: object) -> None:
    with pytest.raises(CorrectionError):
        validate_operation(words(0, text))


def test_a_bar_the_score_lacks_is_reported() -> None:
    operation = new_operation(words(2000, "rit."))
    _corrected, report = apply_corrections(_draft(27), [operation])
    assert report["notApplicable"][0]["id"] == operation["id"]


def test_words_follow_their_bar_when_the_bar_lines_move() -> None:
    document = _draft(27)
    operations = anchor_operations(document, [new_operation(words(1, "rit."))])
    shorter = copy.deepcopy(document)
    length = shorter["measures"][1]["startSeconds"] - shorter["measures"][0]["startSeconds"]
    for measure in shorter["measures"]:
        measure["startSeconds"] += length
        measure["endSeconds"] += length
    corrected, _report = apply_corrections(shorter, operations)
    assert corrected["measures"][0].get("words") == "rit."


@pytest.mark.parametrize("bad", ["", " rit.", "a\nb", None, 3])
def test_a_saved_bar_holds_clean_words_only(bad: object) -> None:
    document = _with((1, "rit."))
    validate_score_artifact(document)
    document["measures"][1]["words"] = bad
    with pytest.raises(ScoreArtifactError):
        validate_score_artifact(document)


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
def test_words_validate_against_musicxml_schema() -> None:
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    text = score_to_musicxml_text(score_export_document(_with(*enumerate(sorted(DYNAMICS)[:2]), (1, "mf let ring & slow"))))
    assert schema.validate(etree.fromstring(text.encode("utf-8"))), schema.error_log


def test_the_page_offers_and_shows_the_words_of_a_bar() -> None:
    detail = copy.deepcopy(EDIT_DETAIL)
    detail["measures"][0]["words"] = 'mf "let & ring"'
    result = _run_node(
        f"""
const detail={json.dumps(detail)};
t.setDetail({json.dumps(EDIT_JOB["id"])},detail);
const job={json.dumps(EDIT_JOB)},reading=t.renderScore(job);
await t.getListener("#jobs","click")({{target:{{dataset:{{action:"score-edit-toggle",jobId:job.id}},closest(selector){{return selector==="button[data-action]"?this:null}}}}}});
console.log(JSON.stringify({{reading,editing:t.renderScore(job)}}));
"""
    )
    shown = "mf &quot;let &amp; ring&quot;"
    assert result["reading"].count(shown) == 1 and "Words and dynamics" not in result["reading"]
    assert result["editing"].count(shown) == 2 and "Write at bar" in result["editing"]


def test_words_reach_the_corrected_download_and_undo_takes_them_back(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    download = f"/api/jobs/{job_id}/score/saved/download?format=musicxml"
    with client_for(settings) as client:
        build(client, job_id)
        before = client.get(download).content
        assert add(client, job_id, 0, words(0, "mf let ring")).status_code == 200
        assert saved(client, job_id)["measures"][0]["words"] == "mf let ring"
        text = client.get(download).text
        assert ">let ring</words>" in text and "<mf />" in text
        assert client.get(f"{download}&view=original").content == before
        assert add(client, job_id, 1, words(500, "rit.")).status_code == 422
        assert client.post(f"/api/jobs/{job_id}/score/corrections/undo", json={"expectedRevision": 1}).status_code == 200
        assert client.get(download).content == before
