"""The musician can set the key signature from any bar on (Cycle 117)."""

from __future__ import annotations

import copy
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from app.score_artifacts import ScoreArtifactValidationError, _validate_tonality
from app.score_corrections import CorrectionError, _set_key, apply_corrections, new_operation, validate_operation
from test_frontend_score import _run_node
from test_harmony_api import make_settings
from test_key_changes import keys_of, scales
from test_score_corrections import EDIT_DETAIL, EDIT_JOB, add, build, client_for, saved, stored_document
from test_score_first import card, panel
from test_score_percussion import create_drum_job

from app.tonal_context import build_tonal_context


def set_key(bar: int, fifths: int):
    return {"op": "set_key", "target": {"measureIndex": bar}, "fifths": fifths}


def written(tonality):
    first = tonality["keySignature"]
    return [(0, first and first["fifths"])] + [(item["startMeasure"], item["keySignature"]["fifths"]) for item in tonality["keyChanges"]]


@pytest.fixture
def two_keys():
    """Sixteen bars of C major, then sixteen of D flat major."""
    tonality = build_tonal_context(scales(0) + scales(1))
    assert written(tonality) == [(0, 0), (16, -5)]
    return tonality


@pytest.mark.parametrize(
    "bar,fifths,expected",
    [
        (0, 2, [(0, 2), (16, -5)]),  # another key up to the change
        (16, 0, [(0, 0)]),  # the change taken back
        (14, -5, [(0, 0), (14, -5)]),  # the change two bars earlier
        (24, 0, [(0, 0), (16, -5), (24, 0)]),  # back again for the end
        (8, 1, [(0, 0), (8, 1), (16, -5)]),
        (0, -5, [(0, -5)]),
        (0, 0, [(0, 0), (16, -5)]),  # nothing to change
        (31, 7, [(0, 0), (16, -5), (31, 7)]),
    ],
)
def test_a_key_holds_to_the_next_change(two_keys, bar: int, fifths: int, expected) -> None:
    heard = copy.deepcopy(two_keys)
    assert _set_key(two_keys, 32, bar, fifths) is True
    assert written(two_keys) == expected
    _validate_tonality(two_keys, 32, 24)
    # A signature that stays keeps the key it was heard in.
    if expected[0] == (0, 0):
        assert two_keys["keySignature"] == heard["keySignature"]
    if (16, -5) in expected:
        assert next(item for item in two_keys["keyChanges"] if item["startMeasure"] == 16) == heard["keyChanges"][0]


def test_a_score_without_a_key_gets_one_from_its_first_bar() -> None:
    tonality = {**build_tonal_context(scales(0)), "keySignature": None}
    assert _set_key(tonality, 16, 4, 1) is False
    assert _set_key(tonality, 16, 0, 1) is True and written(tonality) == [(0, 1)]


@pytest.mark.parametrize("bad", [
    {"fifths": 8}, {"fifths": -8}, {"fifths": "1"}, {"fifths": None}, {"fifths": True}, {"fifths": 1.0},
    {"target": {"measureIndex": -1}}, {"target": {}}, {"mode": "major"},
])
def test_keys_that_cannot_be_are_refused(bad) -> None:
    with pytest.raises(CorrectionError):
        validate_operation({**set_key(0, 1), **bad})


def test_the_saved_format_marks_a_chosen_key(two_keys) -> None:
    for bad in (False, "yes", None):
        with pytest.raises(ScoreArtifactValidationError):
            _validate_tonality({**two_keys, "chosenKey": bad}, 32, 24)
    with pytest.raises(ScoreArtifactValidationError):
        _validate_tonality({**two_keys, "keySignature": {"fifths": 2, "mode": "none"}, "keyChanges": []}, 32, 24)


def test_setting_and_undoing_a_key_changes_the_downloads(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        before = client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml").content
        response = add(client, job_id, 0, set_key(0, -3))
        assert response.status_code == 200 and response.json()["review"]["keys"] == [0]
        detail = saved(client, job_id)
        assert detail["tonality"]["keySignature"] == {"fifths": -3, "mode": "none"} and detail["tonality"]["chosenKey"] is True
        xml = client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml").content
        assert keys_of(ET.fromstring(xml).find("part")) == [("1", "-3")]
        original = client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml&view=original").content
        assert original == before
        assert add(client, job_id, 1, set_key(500, 1)).status_code == 422
        assert client.post(f"/api/jobs/{job_id}/score/corrections/undo", json={"expectedRevision": 1}).status_code == 200
        assert client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml").content == before
    assert "chosenKey" not in stored_document(settings, job_id)["tonality"]


def test_a_score_from_before_key_changes_says_what_to_do(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
    older = stored_document(settings, job_id)
    older["schemaVersion"] = 23
    del older["tonality"]["keyChanges"]
    _corrected, report = apply_corrections(older, [new_operation(set_key(0, 1))])
    assert "draft it again" in report["notApplicable"][0]["reason"]


def test_the_page_offers_and_shows_a_chosen_key() -> None:
    tonality = {"primaryCandidate": {"displayName": "D Dorian", "confidence": 0.8}, "keySignature": {"fifths": 0, "mode": "dorian"}, "keyChanges": []}
    result = _run_node(
        f"""
const detail={json.dumps({**EDIT_DETAIL, "tonality": tonality})};
t.setDetail({json.dumps(EDIT_JOB["id"])},detail);
const job={json.dumps(EDIT_JOB)},reading=t.renderScore(job);
await t.getListener("#jobs","click")({{target:{{dataset:{{action:"score-edit-toggle",jobId:job.id}},closest(selector){{return selector==="button[data-action]"?this:null}}}}}});
console.log(JSON.stringify({{reading,editing:t.renderScore(job)}}));
"""
    )
    assert "key-edit" not in result["reading"]
    assert "Set key signature" in result["editing"] and '<option value="0" selected>no sharps or flats (C major or A minor)</option>' in result["editing"]
    assert result["editing"].count('<option value="') >= 15 and "7 flats (Cb major or Ab minor)" in result["editing"]
    chosen = {**tonality, "keySignature": {"fifths": 2, "mode": "none"}, "chosenKey": True}
    assert "<dd>2 sharps <span>your choice</span></dd>" in panel(card(detail={"tonality": chosen}))
