"""A guitar capo for tablature (Cycle 77)."""

from __future__ import annotations

import copy
import json
import os
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from app import db
from app.score_artifacts import ScoreArtifactValidationError, load_score_artifact, validate_score_artifact
from app.score_construction import build_score_document, score_to_musicxml_text
from app.score_sources import encode_tablature_request, request_tab_instruments, validate_tablature_request
from app.tablature import TablatureError, assign_tablature, tuned_instrument
from test_frontend_score import SUMMARY, _run_node
from test_harmony_api import make_settings
from test_score_tablature import build, client_for, create_stem_job, notes_of

_XSD = os.environ.get("POPEX_MUSICXML_XSD")


def test_capo_zero_is_no_capo_and_only_guitar_takes_one() -> None:
    plain = {"bass": "bass", "guitar": None}
    assert validate_tablature_request({**plain, "capo": {"guitar": 0}}) == plain
    assert encode_tablature_request({**plain, "capo": {"guitar": 0}}) is None
    assert validate_tablature_request({**plain, "capo": {"guitar": 3}}) == {**plain, "capo": {"guitar": 3}}
    for bad in ({"bass": 2}, {"guitar": 10}, {"guitar": -1}, {"guitar": "2"}, {"guitar": True}, [2]):
        with pytest.raises(ValueError):
            validate_tablature_request({**plain, "capo": bad})
    with pytest.raises(TablatureError):
        tuned_instrument("bass", "standard", 2)


def test_a_capo_raises_the_open_strings_and_counts_frets_from_it() -> None:
    capo = tuned_instrument("guitar", "standard", 2)
    assert capo.strings == (66, 61, 57, 52, 47, 42) and capo.frets == 19 and capo.capo == 2
    assert capo.tuning_name == "Standard 6-string (E A D G B E), capo 2"
    drop = request_tab_instruments({"bass": None, "guitar": "other", "tunings": {"guitar": "drop_d"},
                                    "capo": {"guitar": 1}})["guitar"]
    assert drop.strings[-1] == 39 and drop.tuning_name == "Drop D (D A D G B E), capo 1"
    notes = [{"id": "low", "midiNote": 40, "quantizedBeat": 0.0, "confidence": 0.9},
             {"id": "d4", "midiNote": 62, "quantizedBeat": 1.0, "confidence": 0.9}]
    positions = assign_tablature(notes, capo)
    assert positions["low"]["status"] == "out_of_range"  # below the capo'd low string
    assert positions["d4"] == {"status": "assigned", "string": 2, "fret": 1}


def _capo_document() -> dict:
    notes = [
        {"id": f"g{i}", "sourceKind": "other", "startSeconds": i * 0.5, "endSeconds": i * 0.5 + 0.45,
         "midiNote": midi, "confidence": 0.9}
        for i, midi in enumerate([42, 47, 52, 57, 62, 66])
    ]
    document = build_score_document(notes, tempo_bpm=120.0)
    document["tabCapo"] = {"guitar": 2}
    guitar = tuned_instrument("guitar", "standard", 2)
    flat = [note for measure in document["measures"] for note in measure["notes"]]
    positions = assign_tablature(flat, guitar)
    for note in flat:
        note["tab"] = {"instrument": "guitar", **positions[note["id"]]}
    return document


def test_the_tab_staff_is_tuned_to_the_capo_and_says_where_it_is() -> None:
    root = ET.fromstring(score_to_musicxml_text(_capo_document()))
    details = root.find(".//staff-details")
    assert details.find("staff-tuning[@line='1']").findtext("tuning-step") == "F"  # low F# with capo 2
    assert [words.text for words in root.iter("words")] == ["Guitar: Capo 2"]  # beside other parts
    alone = ET.fromstring(score_to_musicxml_text(_capo_document(), only_part="guitar-tab"))
    assert [words.text for words in alone.iter("words")] == ["Capo 2"]
    frets = [int(fret.text) for fret in root.iter("fret")]
    assert frets == [0, 0, 0, 0, 1, 0]


@pytest.mark.skipif(not _XSD, reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
def test_capo_export_validates_against_musicxml_schema() -> None:
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(_XSD))
    assert schema.validate(etree.fromstring(score_to_musicxml_text(_capo_document()).encode("utf-8"))), schema.error_log


def test_choosing_a_capo_rebuilds_guitar_tab_from_the_capo(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_stem_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        response = client.put(
            f"/api/jobs/{job_id}/score/tablature",
            json={"bass": "bass", "guitar": "full_mix", "capo": {"guitar": 3}},
        )
        assert response.status_code == 200, response.text
        guitar_choice = next(item for item in response.json()["instruments"] if item["id"] == "guitar")
        assert guitar_choice["capo"] == 3 and guitar_choice["maxCapo"] == 9
        bass_choice = next(item for item in response.json()["instruments"] if item["id"] == "bass")
        assert bass_choice["maxCapo"] == 0
        assert client.put(
            f"/api/jobs/{job_id}/score/tablature", json={"bass": "bass", "guitar": None, "capo": {"bass": 1}}
        ).status_code == 422
        details = build(client, job_id, force=True)
        record = db.get_job(settings.database_path, job_id)
        saved = load_score_artifact(job_id, settings, artifact_file_name=record["score_artifact_file_name"])
    guitar = next(item for item in details["tablature"]["instruments"] if item["instrument"] == "guitar")
    assert guitar["tuningName"].endswith(", capo 3") and guitar["frets"] == 18
    assert guitar["strings"] == [67, 62, 58, 53, 48, 43]
    for note in notes_of(details):
        tab = note["tab"]
        if tab and tab["instrument"] == "guitar" and tab["status"] == "assigned":
            assert guitar["strings"][tab["string"] - 1] + tab["fret"] == note["midiNote"]
    assert any("guitar Standard 6-string (E A D G B E), capo 3" in warning for warning in details["warnings"])
    validate_score_artifact(saved)
    tampered = copy.deepcopy(saved)
    tampered["tablature"]["request"]["capo"] = {"guitar": 2}
    tampered["sources"]["tablature"] = tampered["tablature"]["request"]
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(tampered)


def test_the_panel_offers_a_capo_for_guitar_only() -> None:
    summary = copy.deepcopy(SUMMARY)
    summary["status"] = "completed"
    summary["tablature"] = {
        "request": {"bass": "bass", "guitar": "mix_melody", "capo": {"guitar": 4}},
        "origin": "musician",
        "settingsUrl": "/api/jobs/job/score/tablature",
    }
    html = _run_node(
        f"""
const html=t.renderScore({{id:"job",score:{json.dumps(summary)}}});
console.log(JSON.stringify({{html}}));
"""
    )["html"]
    assert '<label for="capo-guitar-job">Guitar capo</label>' in html
    assert '<option value="4" selected>Capo on fret 4</option>' in html
    assert '<option value="0">No capo</option>' in html
    assert "capo-bass" not in html


def test_changing_the_capo_sends_it_with_the_lines() -> None:
    result = _run_node(
        """
const requested=[];
t.setFetch(async (url, options={}) => {requested.push({body:options.body||null});
  return {ok:true,status:200,json:async()=>[]};});
const url="/api/jobs/job/score/tablature";
const guitar={dataset:{action:"tablature",instrument:"guitar",jobId:"job",settingsUrl:url},value:"mix_melody",disabled:false};
const bass={dataset:{action:"tablature",instrument:"bass",jobId:"job",settingsUrl:url},value:"bass",disabled:false};
const capo={dataset:{action:"tablature",capo:"guitar",jobId:"job",settingsUrl:url},value:"2",disabled:false};
const fieldset={querySelectorAll:()=>[bass,guitar,capo]};
capo.closest=(selector)=>selector==="fieldset"?fieldset:capo;
await t.getListener("#jobs","change")({target:capo});
console.log(JSON.stringify({requested}));
"""
    )
    assert json.loads(result["requested"][0]["body"]) == {"bass": "bass", "guitar": "mix_melody", "capo": {"guitar": 2}}
