"""Alternate guitar and bass tunings for tablature (Cycle 74)."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

from app import db
from app.score_artifacts import ScoreArtifactValidationError, load_score_artifact, validate_score_artifact
from app.score_corrections import apply_corrections
from app.score_sources import (
    current_score_fingerprint,
    encode_tablature_request,
    request_tab_instruments,
    validate_tablature_request,
)
from app.tablature import (
    TAB_TUNINGS,
    TablatureError,
    tab_position_is_consistent,
    tuned_instrument,
    assign_tablature,
    tuning_that_reaches,
)
from test_frontend_score import SUMMARY, _run_node
from test_harmony_api import make_settings
from test_score_tablature import build, client_for, create_stem_job, job_score, musicxml, notes_of


def test_standard_tuning_requests_are_unchanged() -> None:
    plain = {"bass": "bass", "guitar": None}
    assert validate_tablature_request(plain) == plain
    assert validate_tablature_request({**plain, "tunings": {"bass": "standard", "guitar": "standard"}}) == plain
    assert encode_tablature_request({**plain, "tunings": {"bass": "standard"}}) is None  # still the default


def test_only_non_standard_tunings_are_kept() -> None:
    request = validate_tablature_request(
        {"bass": "bass", "guitar": "mix_melody", "tunings": {"bass": "standard", "guitar": "drop_d"}}
    )
    assert request == {"bass": "bass", "guitar": "mix_melody", "tunings": {"guitar": "drop_d"}}
    instruments = request_tab_instruments(request)
    assert instruments["guitar"].strings == (64, 59, 55, 50, 45, 38)
    assert instruments["bass"].strings == (43, 38, 33, 28)


@pytest.mark.parametrize(
    "tunings",
    [{"bass": "seven_string"}, {"ukulele": "standard"}, {"bass": 3}, ["drop_d"]],
)
def test_unknown_tunings_are_rejected(tunings) -> None:
    with pytest.raises(ValueError):
        validate_tablature_request({"bass": "bass", "guitar": None, "tunings": tunings})


def test_every_tuning_is_low_string_last_and_named() -> None:
    for instrument, tunings in TAB_TUNINGS.items():
        assert set(tunings) >= {"standard", "drop_d", "half_step_down"}
        for tuning_id, (name, strings) in tunings.items():
            tuned = tuned_instrument(instrument, tuning_id)
            assert tuned.tuning_name == name and tuned.strings == strings
            assert list(strings) == sorted(strings, reverse=True) or tuning_id in {"dadgad", "open_g", "open_d", "open_e"}
            assert min(strings) == strings[-1]
    with pytest.raises(TablatureError):
        tuned_instrument("bass", "open_g")


def test_positions_follow_the_given_tuning() -> None:
    five = {"bass": tuned_instrument("bass", "five_string")}
    assert not tab_position_is_consistent(23, "bass", 5, 0)  # standard bass has 4 strings
    assert tab_position_is_consistent(23, "bass", 5, 0, five)
    drop = {"guitar": tuned_instrument("guitar", "drop_d")}
    assert tab_position_is_consistent(38, "guitar", 6, 0, drop)
    assert not tab_position_is_consistent(38, "guitar", 6, 0)


def test_a_five_string_bass_fingers_the_low_note_and_exports_five_lines(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_stem_job(settings)  # bass line E1 A1 B1 C1 E2 G2; C1 is below a 4-string bass
    with client_for(settings) as client:
        standard = build(client, job_id)
        low = next(note for note in notes_of(standard) if note["midiNote"] == 24)
        assert low["tab"]["status"] == "out_of_range"
        before = current_score_fingerprint(db.get_job(settings.database_path, job_id))
        response = client.put(
            f"/api/jobs/{job_id}/score/tablature",
            json={"bass": "bass", "guitar": None, "tunings": {"bass": "five_string"}},
        )
        assert response.status_code == 200, response.text
        choices = response.json()
        bass_choice = next(item for item in choices["instruments"] if item["id"] == "bass")
        assert bass_choice["tuning"] == "five_string" and bass_choice["tuningName"] == "5-string (B E A D G)"
        assert {"id": "drop_d", "name": "Drop D (D A D G)"} in bass_choice["tunings"]
        assert current_score_fingerprint(db.get_job(settings.database_path, job_id)) != before
        assert job_score(client, job_id)["stale"] is True
        details = build(client, job_id, force=True)
        root = musicxml(client, job_id)
        record = db.get_job(settings.database_path, job_id)
        saved = load_score_artifact(job_id, settings, artifact_file_name=record["score_artifact_file_name"])

    low = next(note for note in notes_of(details) if note["midiNote"] == 24)
    assert low["tab"] == {"instrument": "bass", "status": "assigned", "string": 5, "fret": 1}
    bass = next(item for item in details["tablature"]["instruments"] if item["instrument"] == "bass")
    assert bass["tuningName"] == "5-string (B E A D G)" and bass["strings"] == [43, 38, 33, 28, 23]
    assert bass["outOfRangeCount"] == 0
    assert any("bass 5-string (B E A D G)" in warning for warning in details["warnings"])
    attrs = next(
        part.find("measure/attributes")
        for part in root.findall("part")
        if part.find("measure/attributes/staff-details") is not None
    )
    assert attrs.findtext("staff-details/staff-lines") == "5"
    lowest = attrs.find("staff-details/staff-tuning[@line='1']")
    assert (lowest.findtext("tuning-step"), lowest.findtext("tuning-octave")) == ("B", "0")

    # The saved score validates in its own tuning, and not in another.
    validate_score_artifact(saved)
    tampered = copy.deepcopy(saved)
    tampered["tablature"]["request"].pop("tunings")
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(tampered)

    # A string-5 position is a valid correction on the five-string score.
    target = next(note for note in notes_of(saved) if note["midiNote"] == 28)
    corrected, report = apply_corrections(
        saved, [{"id": "op1", "op": "set_tab", "target": {"noteId": target["id"]}, "string": 5, "fret": 5}]
    )
    assert report["applied"] == ["op1"]
    validate_score_artifact(corrected)


def test_the_panel_offers_a_tuning_per_instrument() -> None:
    summary = copy.deepcopy(SUMMARY)
    summary["status"] = "completed"
    summary["tablature"] = {
        "request": {"bass": "bass", "guitar": "mix_melody", "tunings": {"guitar": "dadgad"}},
        "origin": "musician",
        "settingsUrl": "/api/jobs/job/score/tablature",
    }
    result = _run_node(
        f"""
const html=t.renderScore({{id:"job",score:{json.dumps(summary)}}});
console.log(JSON.stringify({{html}}));
"""
    )
    html = result["html"]
    assert "<legend>Tablature</legend>" in html
    assert '<label for="tuning-bass-job">Bass tuning</label>' in html
    assert '<option value="standard" selected>Standard 4-string (E A D G)</option>' in html
    assert '<option value="five_string">5-string (B E A D G)</option>' in html
    assert '<option value="dadgad" selected>DADGAD (D A D G A D)</option>' in html


def test_changing_a_tuning_sends_lines_and_tunings() -> None:
    result = _run_node(
        """
const requested=[];
t.setFetch(async (url, options={}) => {requested.push({url,method:options.method||"GET",body:options.body||null});
  return {ok:true,status:200,json:async()=>[]};});
const url="/api/jobs/job/score/tablature";
const bass={dataset:{action:"tablature",instrument:"bass",jobId:"job",settingsUrl:url},value:"bass",disabled:false};
const guitar={dataset:{action:"tablature",instrument:"guitar",jobId:"job",settingsUrl:url},value:"",disabled:false};
const bassTuning={dataset:{action:"tablature",tuning:"bass",jobId:"job",settingsUrl:url},value:"drop_d",disabled:false};
const guitarTuning={dataset:{action:"tablature",tuning:"guitar",jobId:"job",settingsUrl:url},value:"bogus",disabled:false};
const fieldset={querySelectorAll:()=>[bass,bassTuning,guitar,guitarTuning]};
bassTuning.closest=(selector)=>selector==="fieldset"?fieldset:bassTuning;
await t.getListener("#jobs","change")({target:bassTuning});
console.log(JSON.stringify({requested}));
"""
    )
    body = json.loads(result["requested"][0]["body"])
    assert body == {"bass": "bass", "guitar": None, "tunings": {"bass": "drop_d", "guitar": "standard"}}


# ---------------------------------------------------------------------------
# MusicXML schema (runs when POPEX_MUSICXML_XSD points at the 3.1 XSD)

import os  # noqa: E402

from app.score_construction import build_score_document, score_to_musicxml_text  # noqa: E402
from app.tablature import assign_tablature  # noqa: E402

_XSD = os.environ.get("POPEX_MUSICXML_XSD")


def _tuned_document() -> dict:
    notes = [
        {"id": f"g{i}", "sourceKind": "other", "startSeconds": i * 0.5, "endSeconds": i * 0.5 + 0.45,
         "midiNote": midi, "confidence": 0.9}
        for i, midi in enumerate([38, 45, 50, 55, 62, 64])  # low D needs Drop D
    ]
    notes += [
        {"id": f"b{i}", "sourceKind": "bass", "startSeconds": i * 0.5, "endSeconds": i * 0.5 + 0.45,
         "midiNote": midi, "confidence": 0.9}
        for i, midi in enumerate([23, 26, 28, 33, 35, 40])  # low B needs a five-string
    ]
    document = build_score_document(notes, tempo_bpm=120.0)
    document["tabTunings"] = {"bass": "five_string", "guitar": "drop_d"}
    flat = [note for measure in document["measures"] for note in measure["notes"]]
    for instrument, source, tuning in (("guitar", "other", "drop_d"), ("bass", "bass", "five_string")):
        selected = [note for note in flat if note["sourceKind"] == source]
        positions = assign_tablature(selected, tuned_instrument(instrument, tuning))
        for note in selected:
            note["tab"] = {"instrument": instrument, **positions[note["id"]]}
    return document


def test_tuned_tab_staves_carry_their_tuning() -> None:
    import xml.etree.ElementTree as ET

    document = _tuned_document()
    assert all(
        note["tab"]["status"] == "assigned" for measure in document["measures"] for note in measure["notes"]
    )
    root = ET.fromstring(score_to_musicxml_text(document))
    details = [part.find("measure/attributes/staff-details") for part in root.findall("part")]
    lines = sorted(int(item.findtext("staff-lines")) for item in details if item is not None)
    assert lines == [5, 6]
    guitar = next(item for item in details if item is not None and item.findtext("staff-lines") == "6")
    assert guitar.find("staff-tuning[@line='1']").findtext("tuning-step") == "D"
    without = dict(document)
    without.pop("tabTunings")
    with pytest.raises(Exception, match="does not sound"):
        score_to_musicxml_text(without)


@pytest.mark.skipif(not _XSD, reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
def test_tuned_tab_export_validates_against_musicxml_schema() -> None:
    from lxml import etree  # required whenever the schema path is configured

    schema = etree.XMLSchema(etree.parse(_XSD))
    tree = etree.fromstring(score_to_musicxml_text(_tuned_document()).encode("utf-8"))
    assert schema.validate(tree), schema.error_log


def test_the_page_offers_every_tuning_by_the_same_name() -> None:
    script = (Path(__file__).parents[1] / "app/static/app.js").read_text(encoding="utf-8")
    listed = script.split("const TAB_TUNING_OPTIONS=", 1)[1].split(";", 1)[0]
    options = json.loads(listed.replace("{bass:", '{"bass":').replace(",guitar:", ',"guitar":'))
    assert options == {
        # The page writes them with signs (Cycle 323).
        instrument: [[tuning_id, re.sub(r"\b([A-G])b\b", r"\1♭", name.replace("#", "♯"))] for tuning_id, (name, _strings) in tunings.items()]
        for instrument, tunings in TAB_TUNINGS.items()
    }


@pytest.mark.parametrize(
    ("lowest", "tuning"),
    [(27, "Half step down"), (26, "Drop D"), (25, "Drop C#"), (24, "Drop C ("), (23, "5-string")],
)
def test_the_nearest_tuning_that_reaches_the_notes_is_named(lowest: int, tuning: str) -> None:
    name, reached = tuning_that_reaches([lowest, lowest, lowest, 33, 40], tuned_instrument("bass"))
    assert name.startswith(tuning) and reached == 5


@pytest.mark.parametrize(
    ("notes", "tuning"),
    [
        ([35] * 3, "7-string (B"),
        ([33] * 3, "7-string, drop A"),
        ([36] * 9 + [35, 35], "Drop C ("),  # two stray notes are no seventh string
        ([36] * 9 + [85, 85, 85, 85], "Drop C ("),  # high notes do not need one either
        ([36] * 9 + [35] * 3, "7-string (B"),
        ([30] * 6 + [40], "8-string (F#"),
        ([28] * 6 + [40], "8-string, drop E"),
        ([36] * 9 + [35] * 3 + [30], "7-string (B"),  # one stray note is no eighth string
    ],
)
def test_a_guitar_with_another_string_is_named_for_low_notes_only(notes: list[int], tuning: str) -> None:
    name, _reached = tuning_that_reaches([*notes, 50, 60], tuned_instrument("guitar"))
    assert name.startswith(tuning)


def test_high_bass_notes_name_no_six_string_bass() -> None:
    assert tuning_that_reaches([65, 65, 65, 65, 33], tuned_instrument("bass")) is None


def test_a_seventh_string_takes_the_low_notes_and_leaves_the_rest() -> None:
    notes = [
        {"id": f"n{index}", "midiNote": midi, "quantizedBeat": float(index), "confidence": 0.9}
        for index, midi in enumerate((35, 36, 40, 45, 52, 64))
    ]
    seven = assign_tablature(notes, tuned_instrument("guitar", "seven_string"))
    assert [(seven[f"n{index}"]["string"], seven[f"n{index}"]["fret"]) for index in range(3)] == [(7, 0), (7, 1), (6, 0)]
    drop = assign_tablature([{**notes[0], "midiNote": 33}], tuned_instrument("guitar", "seven_string_drop_a"))
    assert drop["n0"] == {"status": "assigned", "string": 7, "fret": 0}
    eight = assign_tablature([{**notes[0], "midiNote": 30}], tuned_instrument("guitar", "eight_string"))
    assert eight["n0"] == {"status": "assigned", "string": 8, "fret": 0}
    six = tuned_instrument("bass", "six_string")
    assert six.strings == (48, 43, 38, 33, 28, 23)


def test_no_other_tuning_is_named_without_a_gain() -> None:
    assert tuning_that_reaches([28, 33, 40], tuned_instrument("bass")) is None
    assert tuning_that_reaches([12, 33], tuned_instrument("bass")) is None  # too low for all of them


@pytest.mark.parametrize(
    ("notes", "capo", "said"),
    [
        ([38, 38, 38, 45, 50], 0, " In Drop D (D A D G B E) all of them would have one; choose it under Tablature if your guitar is tuned that way."),
        ([38, 38, 38, 20, 50], 0, " In Drop D (D A D G B E) only 1 would have none; choose it under Tablature if your guitar is tuned that way."),
        ([40, 40, 41, 50], 2, " In Standard 6-string (E A D G B E) and no capo all of them would have one; choose it under Tablature if your guitar is tuned that way."),
        ([35, 35, 35, 45, 50], 0, " In 7-string (B E A D G B E) all of them would have one; choose it under Tablature if your guitar has these strings."),
        ([38, 38, 45, 50], 0, ""),  # two notes can be misheard
        ([38, 38, 38, 20, 20, 20, 20], 0, ""),  # most would still have none
    ],
)
def test_the_note_about_notes_out_of_range_says_which_tuning_helps(notes, capo, said) -> None:
    from app.score_pipeline import _other_tuning_note

    instrument = tuned_instrument("guitar", "standard", capo)
    measures = [{"notes": [{"midiNote": midi, "tab": {"instrument": "guitar"}} for midi in notes] + [{"midiNote": 20, "tab": None}]}]
    item = {"instrument": "guitar", "label": "Guitar", "outOfRangeCount": sum(midi < instrument.lowest for midi in notes)}
    assert _other_tuning_note(measures, item, instrument) == said


def test_the_score_says_which_tunings_a_tab_has_and_what_they_leave_out() -> None:
    from app.main import _tab_tunings

    def tunings(notes: list[int], request: dict) -> list[dict]:
        strung = tuned_instrument("bass", request.get("tunings", {}).get("bass", "standard"))
        item = {"instrument": "bass", "label": "Bass", "noteCount": len(notes), "outOfRangeCount": sum(midi < strung.lowest for midi in notes)}
        measures = [{"notes": [{"midiNote": midi, "tab": {"instrument": "bass"}} for midi in notes]}]
        return _tab_tunings({"measures": measures, "tablature": {"request": request, "instruments": [item]}})

    low = [26, 26, 26, 33, 40]
    [found] = tunings(low, {"bass": "bass", "guitar": None})
    assert (found["part"], found["tuning"], found["withoutPlace"]) == ("bass-tab", "standard", 3)
    assert found["better"] == {"id": "drop_d", "name": "Drop D (D A D G)", "withoutPlace": 0}
    assert {item["id"]: item["name"] for item in found["tunings"]} == {key: name for key, (name, _strings) in TAB_TUNINGS["bass"].items()}
    [tuned] = tunings(low, {"bass": "bass", "guitar": None, "tunings": {"bass": "drop_d"}})
    assert (tuned["tuning"], tuned["withoutPlace"], tuned["better"]) == ("drop_d", 0, None)
    [stray] = tunings([26, 33, 40], {"bass": "bass", "guitar": None})
    assert (stray["withoutPlace"], stray["better"]) == (1, None)  # one low note can be misheard
    assert tunings([], {"bass": "bass", "guitar": None}) == [] and _tab_tunings({"measures": []}) == []


@pytest.mark.parametrize(("tuning", "string", "fret"), [("seven_string", 7, 5), ("eight_string", 8, 10)])
def test_every_string_of_a_guitar_can_be_chosen_and_copied(tmp_path: Path, tuning: str, string: int, fret: int) -> None:
    settings = make_settings(tmp_path)
    job_id = create_stem_job(settings)
    with client_for(settings) as client:
        request = {"bass": None, "guitar": "bass", "tunings": {"guitar": tuning}}  # the low line, on a guitar
        assert client.put(f"/api/jobs/{job_id}/score/tablature", json=request).status_code == 200
        details = build(client, job_id)
        target = next(note for note in notes_of(details) if note["midiNote"] == 40)
        url = f"/api/jobs/{job_id}/score/corrections"
        chosen = {"op": "set_tab", "target": {"noteId": target["id"]}, "string": string, "fret": fret}
        answer = client.post(url, json={"expectedRevision": 0, "operation": chosen})
        assert answer.status_code == 200, answer.text
        copied = {"op": "set_bar_notes", "target": {"measureIndex": 0 if target["quantizedBeat"] >= 4 else 1}, "line": "bass",
                  "notes": [{"beat": 0, "durationBeats": 1, "midiNote": 40, "string": string, "fret": fret}]}
        answer = client.post(f"{url}/together", json={"expectedRevision": 1, "operations": [copied]})
        assert answer.status_code == 200, answer.text
        positions = [(note.findtext(".//string"), note.findtext(".//fret")) for note in musicxml(client, job_id).iter("note")]
    assert positions.count((str(string), str(fret))) == 2
