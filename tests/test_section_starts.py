"""A musician can say where the sections of a song start (Cycle 368)."""

from __future__ import annotations

import json
from xml.etree import ElementTree

import pytest

from app.score_artifacts import validate_score_artifact
from app.score_construction import score_to_musicxml_text
from app.score_corrections import CorrectionError, anchor_operations, apply_corrections, correction_step, new_operation, validate_operation
from app.score_pipeline import score_export_document
from app.song_sections import SECTIONS_VERSION
from test_harmony_api import make_settings
from test_old_drafts import _draft
from test_roll_corrections import _roll
from test_score_corrections import add, build, client_for, saved
from test_score_tablature import create_stem_job


def start(bar: int, name=None, label=None) -> dict:
    return {"op": "start_section", "measureIndex": bar, "name": name, "label": label}


def join(bar: int) -> dict:
    return {"op": "join_section", "target": {"startMeasure": bar}}


def _song(*bounds: tuple[int, str, list | None]) -> dict:
    """A saved draft with the sections that start at these bars."""
    draft = _draft(27)
    count = len(draft["measures"])
    ends = [bar for bar, _label, _heard in bounds[1:]] + [count]
    draft["sections"] = {
        "version": SECTIONS_VERSION, "note": None if bounds else "Sections need at least 16 bars; this score is shorter.",
        "sections": [{"startMeasure": bar, "endMeasure": end, "label": label, "boundaryStrength": 0.5 if bar else 1.0, "heard": heard}
                     for (bar, label, heard), end in zip(bounds, ends)],
    }
    return draft


def _form(document: dict) -> list[tuple]:
    return [(item["startMeasure"], item["endMeasure"], item.get("name") or item["label"]) for item in document["sections"]["sections"]]


def _apply(draft: dict, *values: dict) -> tuple[dict, dict]:
    corrected, report = apply_corrections(draft, [new_operation(value) for value in values])
    validate_score_artifact(corrected)
    return corrected, report


def test_only_whole_sections_are_taken() -> None:
    assert validate_operation(start(3, "Solo", "B")) == start(3, "Solo", "B")
    for bad in (start(-1), start(2.5), start(1, " Solo"), start(1, None, "b"), start(1, None, "AB"), start(1, None, ["A"]), join(0),
                {"op": "start_section", "measureIndex": 1}, {**join(2), "name": None}):
        with pytest.raises(CorrectionError):
            validate_operation(bad)
    with pytest.raises(CorrectionError):
        correction_step([start(1), {"op": "add_hit", "measureIndex": 0, "beat": 0, "broadVoice": "low_drum"}])
    assert len({item["step"] for item in correction_step([join(2), start(1)])}) == 1


def test_a_song_without_sections_gets_them_and_the_rehearsal_marks() -> None:
    draft = _song()
    before = json.dumps(draft)
    count = len(draft["measures"])
    corrected, report = _apply(draft, start(1, "Verse"))
    assert json.dumps(draft) == before
    assert _form(corrected) == [(0, 1, "A"), (1, count, "Verse")]
    assert corrected["sections"]["note"] is None and report["sectionStarts"] == {"added": [0, 1], "leftOut": []}
    marks = [mark.text for mark in ElementTree.fromstring(score_to_musicxml_text(score_export_document(corrected))).iter("rehearsal")]
    assert marks == ["A", "Verse"]
    assert all(item["heard"] is None for item in corrected["sections"]["sections"])


def test_a_start_is_joined_and_moved() -> None:
    draft = _song((0, "A", ["drums"]), (1, "B", ["bass"]))
    count = len(draft["measures"])
    joined, report = _apply(draft, join(1))
    assert _form(joined) == [(0, count, "A")] and report["sectionStarts"] == {"added": [], "leftOut": [1]}
    # Joined and cut again in the same place, nothing differs from what PopEx found.
    again, report = _apply(draft, join(1), start(1, None, "B"))
    assert again["sections"] == draft["sections"] and report["sectionStarts"] == {"added": [], "leftOut": []}
    _none, report = _apply(draft, join(1), join(1), start(count))
    assert [item["reason"] for item in report["notApplicable"]] == [
        "No section starts at that bar in this score.", "The bar is not in this score."]


def test_the_instruments_are_those_of_most_of_the_bars() -> None:
    from app.song_sections import settle_sections

    def item(first: int, end: int, label: str, heard: list | None) -> dict:
        return {"startMeasure": first, "endMeasure": end, "label": label, "boundaryStrength": 0.5, "heard": heard}

    predicted = {"sections": [item(0, 8, "A", ["drums"]), item(8, 16, "B", ["bass"])]}
    moved = {"sections": [item(0, 9, "A", None), item(9, 16, "B", None)]}
    settle_sections(moved, predicted)
    assert [section["heard"] for section in moved["sections"]] == [["drums"], ["bass"]]
    whole = {"sections": [item(0, 16, "A", ["drums"])]}
    settle_sections(whole, predicted)
    assert whole["sections"][0]["heard"] is None


def test_an_older_score_says_what_to_do() -> None:
    draft = _draft(3)
    _corrected, report = apply_corrections(draft, [new_operation(start(1))])
    assert "draft it again" in report["notApplicable"][0]["reason"]


def test_a_start_stays_with_its_moment_when_the_bars_are_counted_anew() -> None:
    draft = _song()
    step = anchor_operations(draft, correction_step([start(2, "Chorus")]))
    later = json.loads(json.dumps(draft))
    for measure in later["measures"]:  # the same place in the song is one bar earlier now
        length = measure["endSeconds"] - measure["startSeconds"]
        measure["startSeconds"] += length
        measure["endSeconds"] += length
    corrected, _report = apply_corrections(later, step)
    assert [item["startMeasure"] for item in corrected["sections"]["sections"]] == [0, 1]


def test_the_saved_score_has_the_sections_and_undo_takes_them_back(tmp_path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_stem_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        base = f"/api/jobs/{job_id}/score/corrections"
        response = add(client, job_id, 0, start(0, "Intro"))
        assert response.status_code == 200, response.text
        score = saved(client, job_id)
        assert [item["name"] for item in score["sections"]["sections"]] == ["Intro"]
        assert score["corrections"]["review"]["sectionStarts"]["added"] == [0]
        assert client.post(f"{base}/undo", json={"expectedRevision": 1}).status_code == 200
        assert saved(client, job_id)["sections"]["sections"] == []
        assert add(client, job_id, 2, start(2000)).status_code == 422


def test_the_page_turns_the_list_into_one_step() -> None:
    result = _roll("""
const s=[{startMeasure:0,label:"A"},{startMeasure:8,label:"B",name:"Verse"},{startMeasure:16,label:"A"}],names=entries=>new Map(entries),none=new Map();
console.log(JSON.stringify({
  still:R.sectionOperations(s,none,none,true,24),
  named:R.sectionOperations(s,names([[0,"Riff"]]),none,true,24),
  moved:R.sectionOperations(s,names([[8,"Verse"],[16,"Solo"]]),new Map([[8,9],[16,15]]),false,24),
  crossed:R.sectionOperations(s,none,new Map([[8,16]]),false,24),
  past:R.sectionOperations(s,none,new Map([[16,24]]),false,24)}));
""")
    assert result["still"] == []
    assert [(item["target"]["startMeasure"], item["name"]) for item in result["named"]] == [(0, "Riff"), (16, "Riff")]
    assert result["moved"] == [join(8), join(16), start(9, "Verse", "B"), start(15, "Solo", "A")]
    assert correction_step(result["moved"])
    assert result["crossed"] == result["past"] == "Each section has to start after the one before it."


def test_the_page_offers_the_first_cut() -> None:
    song = {"measures": [{}] * 6, "sections": {"version": SECTIONS_VERSION, "sections": [], "note": "Too short."},
            "corrections": {"revision": 0, "urls": {"add": "/a", "together": "/t"}}}
    result = _roll(f"const d={json.dumps(song)};" + """
t.setDetail("s",d);const empty=t.renderSectionStrip({id:"s"});d.sections={...d.sections,note:null,sections:[{label:"A",startMeasure:0,endMeasure:2},{label:"B",startMeasure:2,endMeasure:6,name:"<i>"}]};
d.corrections.review={sectionStarts:{added:[2],leftOut:[]}};console.log(JSON.stringify({empty,cut:t.renderSectionStrip({id:"s"})}));
""")
    assert "Mark the sections yourself" in result["empty"] and 'data-action="start-section"' in result["empty"] and "save-section" not in result["empty"]
    assert "Name and move the sections" in result["cut"] and result["cut"].count('name="section-start"') == 1
    assert "keeps the letter of the bars it was cut from" in result["cut"]
    assert "start set by you" in result["cut"] and "<i>" not in result["cut"]
    assert 'aria-label="First bar of &lt;i&gt;, now 3"' in result["cut"]


def test_the_sections_are_saved_while_the_review_is_closed() -> None:
    # Until the review is opened, the page has the number of bars but not the bars.
    song = {"counts": {"measures": 24}, "sections": {"version": SECTIONS_VERSION, "note": None, "sections": [
        {"label": "A", "startMeasure": 0, "endMeasure": 8}, {"label": "B", "startMeasure": 8, "endMeasure": 24}]},
        "corrections": {"revision": 0, "urls": {"add": "/a", "together": "/t"}}}
    result = _roll(f"const g={json.dumps(song)};" + """
document.getElementById=()=>null;document.querySelector=()=>null;t.setDetail("s",g);R.setJobs([job]);const sent=[];
t.setFetch(async(url,options={})=>{if(options.method==="POST")sent.push([url,JSON.parse(options.body)]);return{ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>options.method==="POST"?{}:g,text:async()=>""}});
const field=(start,value)=>({dataset:{start:String(start)},value,reportValidity:()=>true});
const group={querySelectorAll:asked=>asked.includes("section-name")?[field(0,"Verse"),field(8,"Chorus")]:[field(8,"10")],querySelector:()=>null};
await R.saveSectionNames({disabled:false,dataset:{jobId:"s"},closest:()=>group});
console.log(JSON.stringify({sent,shown:t.renderSectionStrip({id:"s"})}));
""")
    assert 'data-action="start-section"' in result["shown"] and 'max="24"' in result["shown"]
    url, body = result["sent"][0]
    assert url == "/t" and body["operations"] == [join(8), start(9, "Chorus", "B"), {
        "op": "set_section_name", "target": {"startMeasure": 0}, "name": "Verse"}]
