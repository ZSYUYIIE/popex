"""Chords that may be wrong are marked and come with what they could be instead (Cycle 214)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from app.audio_chords import AudioChordsError, recognize_chords, validate_audio_chords_artifact
from app.doubtful_chords import DOUBT_BELOW, doubtful_chords
from app.score_artifacts import ScoreArtifactError, validate_score_artifact
from app.score_construction import score_to_musicxml_text
from app.score_corrections import apply_corrections, new_operation, validate_operation
from app.score_pipeline import score_export_document, score_outdated_reason
from app.spelling import spell_document
from test_audio_chords import sounding
from test_frontend_score import DETAIL, SUMMARY, _run_node
from test_score_corrections import add, build, client_for, create_drum_job, make_settings, saved, stored_document


def heard(symbol: str | None, start: float, end: float, confidence: float | None = 0.6, others: tuple[str, ...] = ("Am", "F")) -> dict:
    return {"segmentId": "c000001", "startBeat": start, "endBeat": end, "symbol": symbol, "confidence": confidence, "unresolved": symbol is None, "others": list(others)}


def bar(symbol: str | None, *harmony: dict, changes: tuple[tuple[float, str], ...] = ()) -> dict:
    return {"chordSymbol": symbol, "chordChanges": [{"beat": beat, "symbol": name} for beat, name in changes], "harmony": list(harmony)}


def test_only_unsure_chords_are_doubtful() -> None:
    assert doubtful_chords(bar("C", heard("C", 0, 4)), 4) == [{"beat": 0.0, "others": ["Am", "F"]}]
    assert doubtful_chords(bar("C", heard("C", 0, 4, DOUBT_BELOW)), 4) == []
    # A bass that was added to the name later changes nothing, and neither does a chord that is not written.
    assert doubtful_chords(bar("C/E", heard("G", 0, 0.5), heard("C", 0.5, 4)), 4) == [{"beat": 0.0, "others": ["Am", "F"]}]
    assert doubtful_chords(bar(None, heard("C", 0, 4)), 4) == []
    # Written by the musician, named from notes alone, or saved before: nothing is known about it.
    assert doubtful_chords(bar("Dm", heard("C", 0, 4)), 4) == []
    older = {key: value for key, value in heard("C", 0, 4).items() if key != "others"}
    assert doubtful_chords(bar("C", older), 4) == [] and doubtful_chords(bar("C", heard("C", 0, 4, others=())), 4) == []


def test_each_chord_of_a_bar_is_judged_by_itself() -> None:
    measure = bar(None, heard("C", 0, 2, 0.95), heard("G", 2, 4, 0.5, ("Em",)), changes=((0.0, "C"), (2.0, "G")))
    assert doubtful_chords(measure, 4) == [{"beat": 2.0, "others": ["Em"]}]


@pytest.fixture
def song(tmp_path: Path):
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        yield client, job_id, stored_document(settings, job_id)


def test_the_page_gets_the_doubts_until_the_bar_is_settled(song, monkeypatch) -> None:
    client, job_id, _document = song
    monkeypatch.setattr("app.main.doubtful_chords", lambda measure, beats: [{"beat": 0.0, "others": ["Am"]}])
    doubts = lambda view="corrected": [measure["doubtfulChords"] != [] for measure in saved(client, job_id, view)["measures"]]  # noqa: E731
    assert all(doubts()) and len(doubts()) >= 2
    assert add(client, job_id, 0, {"op": "confirm_chords", "target": {"measureIndex": 0}}).status_code == 200
    assert add(client, job_id, 1, {"op": "set_chord", "target": {"measureIndex": 1}, "symbol": "Bb7"}).status_code == 200
    assert doubts()[:2] == [False, False] and all(doubts("original"))
    assert client.post(f"/api/jobs/{job_id}/score/corrections/undo", json={"expectedRevision": 2}).status_code == 200
    assert doubts()[:2] == [False, True]
    assert add(client, job_id, 3, {"op": "confirm_chords", "target": {"measureIndex": 2000}}).status_code == 422


def test_doubtful_chords_are_counted_and_grey_until_the_bar_is_settled(song, monkeypatch) -> None:
    client, job_id, _document = song
    asked = []
    monkeypatch.setattr("app.main.doubtful_chords", lambda measure, beats: [{"beat": 2.0, "others": ["Am"]}] if measure["measureIndex"] == 1 else [])
    monkeypatch.setattr("app.main.score_to_musicxml_text", lambda *_given, grey_chords, **_more: asked.append(list(grey_chords)) or "<score-partwise/>")
    get = lambda more: client.get(f"/api/jobs/{job_id}/score/saved{more}")  # noqa: E731
    count = lambda view="corrected": get(f"?includeMeasures=false&view={view}").json()["counts"]["doubtfulChords"]  # noqa: E731
    for more in ("&doubtful=grey", ""):
        assert get(f"/download?format=musicxml{more}").status_code == 200
    assert asked == [[(1, 2.0)], []] and count() == 1  # downloads are black
    assert add(client, job_id, 0, {"op": "confirm_chords", "target": {"measureIndex": 1}}).status_code == 200
    get("/download?format=musicxml&doubtful=grey")
    get("/download?format=musicxml&doubtful=grey&view=original")
    assert asked[2:] == [[], [(1, 2.0)]] and (count(), count("original")) == (0, 1)


def test_only_the_doubtful_symbol_of_a_bar_is_grey(song) -> None:
    _client, _job_id, document = song
    score = copy.deepcopy(score_export_document(document))
    score["measures"][0].update(chordSymbol=None, chordChanges=[{"beat": 0.0, "symbol": "C"}, {"beat": 2.0, "symbol": "Am"}])
    colours = lambda **more: [  # noqa: E731
        (item.findtext("root/root-step"), item.get("color")) for item in ET.fromstring(score_to_musicxml_text(score, **more)).iter("harmony")
    ]
    assert colours(grey_chords=[(0, 2.0), (1, 0.0)])[:2] == [("C", None), ("A", "#707070")]
    assert colours()[:2] == [("C", None), ("A", None)]


def test_that_a_chord_is_right_changes_nothing_in_the_score(song) -> None:
    _client, _job_id, document = song
    corrected, report = apply_corrections(document, [new_operation({"op": "confirm_chords", "target": {"measureIndex": 0}})])
    assert corrected["measures"] == document["measures"] and report["checkedBars"] == [0] and report["chords"] == {}


def test_what_a_chord_could_be_is_saved_checked_and_spelled(song) -> None:
    _client, _job_id, document = song
    document = copy.deepcopy(document)
    measure = document["measures"][0]
    measure.update(chordSymbol=None, chordChanges=[], harmony=[heard("A#", 0, 4, others=("D#", "Gm", "F"))])
    document["counts"]["chordSymbols"] = sum(item["chordSymbol"] is not None for item in document["measures"])
    document["layers"]["chordSymbols"]["status"] = "included"
    validate_score_artifact(document)
    flats = {**document, "tonality": {**(document["tonality"] or {}), "keySignature": {"fifths": -2, "mode": "major", "rootPitchClass": 10}, "keyChanges": []}}
    entry = spell_document(flats)["measures"][0]["harmony"][0]
    assert (entry["symbol"], entry["others"]) == ("Bb", ["Eb", "Gm", "F"])
    for wrong in (["a", "b", "c", "d"], [3], None):
        measure["harmony"][0]["others"] = wrong
        with pytest.raises(ScoreArtifactError):
            validate_score_artifact(document)


def test_a_heard_chord_comes_with_the_next_likely_ones() -> None:
    upper, low, beats, notes = sounding([(0, (0, 4, 7), 0), (9, (0, 3, 7), 9), (5, (0, 4, 7), 5), (7, (0, 4, 7), 7)])
    segments = recognize_chords(beats, meter=4, mix=upper + low, notes=notes)["segments"]
    named = [segment for segment in segments if segment["symbol"]]
    assert [segment["symbol"] for segment in named] == ["C", "Am", "F", "G"]
    for segment in named:
        others = [other["symbol"] for other in segment["others"]]
        assert len(set(others)) == 3 and segment["symbol"] not in others
        assert segment["confidence"] > segment["others"][0]["confidence"]


def test_saved_chords_from_before_can_still_be_read() -> None:
    segment = {"id": "c000001", "startSeconds": 0.0, "endSeconds": 2.0, "beats": 4, "symbol": "Am", "confidence": 0.4, "noChord": False, "stemShare": 0.0}
    result = {
        "schemaVersion": 1, "artifactType": "popex-audio-chords", "chordsVersion": "audio-chords-v11", "jobId": "a" * 32, "createdAt": "x",
        "harmonyCreatedAt": "x", "analysisVersion": "v1", "gridVersion": None, "source": "mix", "scaleTonic": "C", "beats": 4, "segments": [segment],
    }
    assert "others" not in validate_audio_chords_artifact(result)["segments"][0]
    others = [{"symbol": "C", "confidence": 0.2}]
    assert validate_audio_chords_artifact({**result, "segments": [{**segment, "confidence": 0.3, "others": others}]})["segments"][0]["others"] == others
    for bad in ([{"symbol": "H", "confidence": 0.2}], [{"symbol": "C"}], others * 4, "C"):
        with pytest.raises(AudioChordsError):
            validate_audio_chords_artifact({**result, "segments": [{**segment, "others": bad}]})


def test_older_scores_with_chords_say_what_drafting_again_brings() -> None:
    record = {"score_version": "score-pipeline-v57", "transcription_version": "stem-notes-onset-v33", "score_note_count": 40, "score_chord_symbol_count": 8}
    assert score_outdated_reason(record) == "doubtful-chords"
    assert score_outdated_reason({**record, "score_chord_symbol_count": 0}) == "quick-notes"
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v75"}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"doubtful-chords"}}}})}}));
""")["html"]
    assert "what else they could be" in page


BARS = [
    {"chordSymbol": "C", "doubtfulChords": []},
    {"chordSymbol": None, "chordChanges": [{"beat": 0, "symbol": "F"}, {"beat": 2, "symbol": "G"}], "doubtfulChords": [{"beat": 2, "others": ["Em", "<b>"]}]},
    {"chordSymbol": "Am", "doubtfulChords": [{"beat": 0, "others": ["C"]}]},
]


def _page(body: str) -> dict:
    corrections = {"revision": 0, "canUndo": False, "review": {"notes": {}, "deletedNotes": [], "chords": {}}, "urls": {"add": "/api/jobs/s/score/corrections"}}
    measures = [{"measureIndex": index, "startSeconds": 2.0 * index, "endSeconds": 2.0 * index + 2, "harmony": [], "notes": [{"id": f"n{index}", "midiNote": 60, "noteName": "C4", "quantizedBeat": 4.0 * index, "quantizedDurationBeats": 1.0, "sourceKind": "other"}], **item} for index, item in enumerate(BARS)]
    detail = {**DETAIL, "corrections": corrections, "timing": {"tempoBpm": 120.0, "beatsPerMeasure": 4, "meterSource": "fallback-4/4"}, "measures": measures}
    return _run_node(f"const song={json.dumps(detail)},job={{id:'s',score:{{...{json.dumps(SUMMARY)},fullDetailsUrl:'/api/jobs/s/score/saved?includeMeasures=true'}}}};t.setDetail('s',song);t.roll.setJobs([job]);const R=t.roll,at=index=>R.rollChoices.set('s',`chord:${{index}}`);{body}")


def test_the_panel_offers_what_a_chord_could_be() -> None:
    result = _page("""
const none=R.renderRollPanel(job,song);at(0);const sure=R.renderRollPanel(job,song);at(1);const second=R.renderRollPanel(job,song);at(2);const last=R.renderRollPanel(job,song);
console.log(JSON.stringify({none,sure,second,last,html:t.renderScore(job)}));
""")
    assert "Check the doubtful chords (2)" in result["none"] and "doubtful" not in result["sure"]
    assert "Beat 3, perhaps" in result["second"] and 'data-beat="2" data-symbol="Em"' in result["second"] and "<b>" not in result["second"]
    assert ">Perhaps<" in result["last"] and "It is right" in result["last"] and "Next (1)" in result["last"]
    assert ">G?</text>" in result["html"] and ">F</text>" in result["html"] and ">Am?</text>" in result["html"]
    assert 'class="roll-chord low is-chosen" data-chord="chord:2"' in result["html"]


def test_one_press_settles_a_chord_and_goes_to_the_next() -> None:
    result = _page("""
const sent=[];t.setFetch(async(url,options={})=>{if(options.method==="POST")sent.push(JSON.parse(options.body).operation);return new Response(JSON.stringify(options.method==="POST"?{}:song),{headers:{"Content-Type":"application/json"}})});
const next=[R.nextDoubtfulBar("s")];at(1);next.push(R.nextDoubtfulBar("s"));at(2);next.push(R.nextDoubtfulBar("s"));
at(1);await R.settleChord("s",{beat:2,symbol:"Em"});const after=R.rollChoices.get("s");await R.settleChord("s");
console.log(JSON.stringify({next,sent,after,then:R.rollChoices.get("s")}));
""")
    assert result["next"] == [1, 2, 1]  # and from the last one on from the start
    assert [validate_operation(operation) for operation in result["sent"]] == [
        {"op": "set_bar_chords", "target": {"measureIndex": 1}, "chords": [{"beat": 0.0, "symbol": "F"}, {"beat": 2.0, "symbol": "Em"}]},
        {"op": "confirm_chords", "target": {"measureIndex": 2}},
    ]
    assert result["after"] == "chord:2" and result["then"] == "chord:1"


def test_a_bar_with_two_doubtful_chords_counts_as_two() -> None:
    result = _page("""
const others=["Em"];song.measures[1].doubtfulChords=[{beat:0,others},{beat:2,others}];
const sent=[];t.setFetch(async(url,options={})=>{if(options.method==="POST")sent.push(JSON.parse(options.body).operation);return new Response(JSON.stringify(options.method==="POST"?{}:song),{headers:{"Content-Type":"application/json"}})});
const none=R.renderRollPanel(job,song);at(1);const two=R.renderRollPanel(job,song);at(2);const one=R.renderRollPanel(job,song);
console.log(JSON.stringify({none,two,one}));
""")
    assert "Check the doubtful chords (3)" in result["none"]  # as many as the notation page draws in grey
    assert "They are right" in result["two"] and "Next (1)" in result["two"]
    assert "It is right" in result["one"] and "Next (2)" in result["one"]
