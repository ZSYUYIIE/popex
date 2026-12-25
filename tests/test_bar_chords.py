"""A bar holds the chords the musician hears, each on its beat (Cycle 208)."""

from __future__ import annotations

import copy
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from app.score_artifacts import ScoreArtifactError, validate_score_artifact
from app.score_corrections import CorrectionError, apply_corrections, new_operation, validate_operation
from test_frontend_score import DETAIL, SUMMARY, _run_node
from test_score_corrections import add, build, client_for, create_drum_job, make_settings, saved, stored_document


def written(*chords: tuple[float, str], bar: int = 0) -> dict:
    return {"op": "set_bar_chords", "target": {"measureIndex": bar}, "chords": [{"beat": beat, "symbol": symbol} for beat, symbol in chords]}


@pytest.fixture
def song(tmp_path: Path):
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        yield client, job_id, stored_document(settings, job_id)


def test_two_chords_are_saved_shown_and_downloaded(song) -> None:
    client, job_id, _document = song
    response = add(client, job_id, 0, written((0, "Bb"), (3, "F7/A")))
    assert response.status_code == 200, response.text
    detail = saved(client, job_id)
    bar = detail["measures"][0]
    assert bar["chordSymbol"] is None and bar["chordChanges"] == [{"beat": 0.0, "symbol": "Bb"}, {"beat": 3.0, "symbol": "F7/A"}]
    assert "0" in detail["corrections"]["review"]["chords"]
    assert saved(client, job_id, "original")["measures"][0].get("chordChanges") == _document["measures"][0]["chordChanges"]
    xml = client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml").content
    first = ET.fromstring(xml).find(".//measure")
    assert [item.findtext("root/root-step") for item in first.findall("harmony")] == ["B", "F"]


def test_one_chord_or_none_replaces_both(song) -> None:
    _client, _job_id, document = song
    document = copy.deepcopy(document)
    bar = document["measures"][0]
    bar["chordSymbol"], bar["chordChanges"] = None, [{"beat": 0.0, "symbol": "C"}, {"beat": 2.0, "symbol": "Am"}]
    for symbol in ("G", None):
        operation = new_operation({"op": "set_chord", "target": {"measureIndex": 0}, "symbol": symbol})
        corrected, report = apply_corrections(document, [operation])
        assert (corrected["measures"][0]["chordSymbol"], corrected["measures"][0]["chordChanges"]) == (symbol, [])
        assert report["chords"] == {"0": "C then Am"}
    # Written back to what was heard, the bar is not marked any more.
    back = [new_operation(written((0, "C"), (2, "G"))), new_operation(written((0, "C"), (2, "Am")))]
    assert apply_corrections(document, back[:1])[1]["chords"] == {"0": "C then Am"}
    assert apply_corrections(document, back)[1]["chords"] == {}


def test_a_chord_written_twice_goes_on_and_nonsense_is_refused() -> None:
    assert validate_operation(written((0, "C"), (1, "C"), (2, "G")))["chords"] == [{"beat": 0.0, "symbol": "C"}, {"beat": 2.0, "symbol": "G"}]
    for bad in (written(), written((1, "C")), written((0, "C"), (0, "G")), written((0, "<C>")), written((0, "C"), (12, "G")), {**written((0, "C")), "chords": "C"}):
        with pytest.raises(CorrectionError):
            validate_operation(bad)


def test_chords_fall_on_the_beats_of_the_bar(song) -> None:
    client, job_id, document = song
    refused = add(client, job_id, 0, written((0, "C"), (1.5, "G")))
    assert refused.status_code == 422 and "beats of this bar" in refused.json()["detail"]
    assert add(client, job_id, 0, written((0, "C"), (4, "G"))).status_code == 422
    # In 6/8 the second chord falls on the second dotted quarter.
    eighths = {**document, "timing": {**document["timing"], "compound": True, "beatsPerMeasure": 3}}
    corrected, _ = apply_corrections(eighths, [new_operation(written((0, "C"), (1.5, "G")))])
    assert [change["beat"] for change in corrected["measures"][0]["chordChanges"]] == [0.0, 1.5]
    # A score from before bars could hold two chords says what to do.
    older = {**document, "measures": [{key: value for key, value in bar.items() if key != "chordChanges"} for bar in document["measures"]]}
    _, report = apply_corrections(older, [new_operation(written((0, "C"), (2, "G")))])
    assert "draft it again" in report["notApplicable"][0]["reason"]


def test_only_written_chords_go_without_evidence(song) -> None:
    _client, _job_id, document = song
    corrected, _ = apply_corrections(document, [new_operation(written((0, "Bb"), (2, "Ebm")))])
    validate_score_artifact(corrected, typed_chords={0})
    with pytest.raises(ScoreArtifactError):
        validate_score_artifact(corrected)


def _page(body: str) -> dict:
    bars = [
        {"measureIndex": index, "startSeconds": 2.0 * index, "endSeconds": 2.0 * index + 2, "notes": [], "harmony": [], **chords}
        for index, chords in enumerate([{"chordSymbol": "C"}, {"chordSymbol": None, "chordChanges": [{"beat": 0, "symbol": "F"}, {"beat": 2, "symbol": "G"}]}, {"chordSymbol": None}])
    ]
    detail = {**DETAIL, "timing": {"tempoBpm": 120.0, "beatsPerMeasure": 4, "meterSource": "fallback-4/4"}, "measures": bars}
    return _run_node(f"const song={json.dumps(detail)},job={{id:'s',score:{json.dumps(SUMMARY)}}};t.setDetail('s',song);const R=t.roll,make=(bar,...values)=>R.chordOperation(song,bar,values.map((value,beat)=>({{beat,value}})));{body}")


def test_every_beat_has_a_field_and_an_empty_one_goes_on() -> None:
    result = _page("""
console.log(JSON.stringify({fields:R.chordFields(song,1,"k"),two:make(0," C ","","Am",""),whole:make(0,"C","C","","C"),none:make(0,"","","",""),
  before:make(2,"","","D",""),first:make(0,"","G","",""),six:R.chordFields({...song,timing:{beatsPerMeasure:6,compound:true}},0,"k"),short:R.chordFields({...song,measures:[{...song.measures[0],beats:2}]},0,"k")}));
""")
    assert result["fields"].count("<label>Beat ") == 4 and 'value="F" data-chord-input="k" data-beat="0"' in result["fields"]
    assert 'value="" data-chord-input="k" data-beat="1"' in result["fields"] and 'value="G" data-chord-input="k" data-beat="2"' in result["fields"]
    assert validate_operation(result["two"]["operation"])["chords"] == [{"beat": 0.0, "symbol": "C"}, {"beat": 2.0, "symbol": "Am"}]
    assert result["two"]["done"] == "Bar 1 now has C then Am."
    assert result["whole"]["operation"] == {"op": "set_chord", "target": {"measureIndex": 0}, "symbol": "C"}
    assert result["none"]["operation"]["symbol"] is None
    # A bar that starts without a chord goes on with the one before it.
    assert result["before"]["operation"]["chords"] == [{"beat": 0, "symbol": "G"}, {"beat": 2, "symbol": "D"}]
    assert result["first"] == {"missing": True}
    assert result["six"].count("<label>Beat ") == 4 and 'data-beat="4.5"' in result["six"]
    assert result["short"].count("<label>Beat ") == 2
