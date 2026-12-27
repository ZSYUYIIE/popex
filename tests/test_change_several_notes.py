"""Several notes are chosen and changed together (Cycle 314)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.score_corrections import MOST_TOGETHER, CorrectionError, note_step
from test_harmony_api import make_settings
from test_roll_corrections import _roll as _page
from test_same_music import recorded_song


def _roll(body: str):
    return _page("document.getElementById=()=>null;document.querySelector=()=>null;" + body)


def pitch(note_id: str, midi: int) -> dict:
    return {"op": "set_pitch", "target": {"noteId": note_id}, "midiNote": midi}


def test_a_step_changes_each_note_once_and_only_notes() -> None:
    made = note_step([pitch("n_1", 60), {"op": "delete_note", "target": {"noteId": "n_2"}}])
    assert len({item["step"] for item in made}) == 1 and len({item["id"] for item in made}) == 2
    for wrong, why in (
        ([], "between 1"),
        ([pitch(f"n_{index}", 60) for index in range(MOST_TOGETHER + 1)], "between 1"),
        ([pitch("n_1", 60), pitch("n_1", 62)], "once"),
        ([pitch("n_1", 60), {"op": "reset_all"}], "Only notes"),
        ([{"op": "delete_hit", "target": {"eventId": "e", "hitIndex": 0}}], "Only notes"),
    ):
        with pytest.raises(CorrectionError, match=why):
            note_step(wrong)


@pytest.fixture
def song(tmp_path):
    settings = make_settings(tmp_path)
    job_id = recorded_song(settings)
    with TestClient(create_app(settings)) as client:
        assert client.post(f"/api/jobs/{job_id}/score/construct").status_code == 202
        base = f"/api/jobs/{job_id}/score/corrections"

        def post(path: str, **body):
            return client.post(base + path, json={"expectedRevision": client.get(base).json()["revision"], **body})

        def notes(view: str = "corrected") -> dict[str, int]:
            measures = client.get(f"/api/jobs/{job_id}/score/saved?includeMeasures=true&view={view}").json()["measures"]
            return {note["id"]: note["midiNote"] for measure in measures for note in measure["notes"]}

        yield post, notes


def test_one_undo_takes_all_of_them_back(song) -> None:
    post, notes = song
    before = notes()
    first, second, third = list(before)[:3]
    changes = [pitch(first, before[first] + 12), pitch(second, before[second] + 12), {"op": "delete_note", "target": {"noteId": third}}]
    state = post("/together", operations=changes).json()
    assert (state["undoCount"], state["activeCount"]) == (1, 3)
    after = notes()
    assert (after[first], after[second]) == (before[first] + 12, before[second] + 12) and third not in after
    assert notes("original") == before
    assert post("/undo").json()["redoCount"] == 1 and notes() == before
    assert post("/redo").json()["undoCount"] == 1 and notes() == after


def test_all_of_them_or_none(song) -> None:
    post, notes = song
    before = notes()
    first = next(iter(before))
    for changes in ([pitch(first, 60), pitch("gone", 60)], [pitch(first, 60), pitch(first, 61)], [pitch(first, 200)], [], "all", [{"op": "add_note"}]):
        assert post("/together", operations=changes).status_code == 422
    assert notes() == before and post("/undo").status_code == 409
    assert post("/together", operations=[pitch(first, 60)], expectedRevision=7).status_code == 409


# ---- On the piano roll ----


def test_each_note_gets_its_own_correction() -> None:
    result = _roll("""
const items=ids=>R.rollOrder(song).filter(item=>ids.includes(item.note.id)),made=(ids,change)=>R.groupOperations(song,items(ids),change);
console.log(JSON.stringify({up:made(["low","high"],"octave-up"),first:made(["low","late"],"earlier"),later:made(["low","late"],"later"),into:made(["low","high","end"],"tune-in"),out:made(["low","high","end"],"tune-out"),
  key:made(["low","end"],"tune"),back:made(["end"],"tune"),right:made(["low","end"],"confirm"),sure:made(["low"],"confirm"),gone:made(["low","high"],"delete"),none:made([],"up")}));
""")
    assert [(item["target"]["noteId"], item["midiNote"]) for item in result["up"]["operations"]] == [("high", 76), ("low", 72)]
    assert result["up"]["said"] == "2 notes are now an octave higher. Undo takes all of them back."
    # The first note of the song has no earlier place, so the other one stays as well.
    assert result["first"] is None and [item["beat"] for item in result["later"]["operations"]] == [0.25, 0]
    # Each button takes the notes it is for; the key M brings all into the melody first.
    assert {item["line"] for item in result["into"]["operations"]} == {"mix_melody"} and len(result["into"]["operations"]) == 2
    assert result["out"]["said"] == "1 note is now in the accompaniment. Undo takes it back."
    assert [item["target"]["noteId"] for item in result["key"]["operations"]] == ["low"] and result["back"]["operations"][0]["line"] == "mix_chords"
    assert [item["op"] for item in result["right"]["operations"]] == ["confirm_note"] and result["sure"] is None
    assert result["gone"]["said"] == "Deleted 2 notes. Undo restores all of them." and result["none"] is None
    for change in ("up", "later", "into", "key", "right", "gone"):
        assert note_step(result[change]["operations"])


def test_the_panel_speaks_of_all_of_them() -> None:
    result = _roll("""
R.rollChoices.set("s","low");const one=R.renderRollPanel(job,song);R.rollGroups.set("s",new Set(["low","high","end"]));const three=R.renderRollPanel(job,song),html=t.renderScore(job);
R.rollGroups.set("s",new Set(["low"]));const single=R.renderRollPanel(job,song);R.rollGroups.set("s",new Set());const none=R.renderRollPanel(job,song);console.log(JSON.stringify({one,three,html,single,none}));
""")
    assert ">Choose more notes</button>" in result["one"]
    assert "<strong>3 notes</strong> bars 1 to 2 · 2 accompaniment, 1 melody" in result["three"] and "1 doubtful" in result["three"]
    assert ">To the melody (2)</button>" in result["three"] and ">Out of the melody (1)</button>" in result["three"]
    assert ">They are right</button>" in result["three"] and ">Done</button>" in result["three"] and "Tab position" not in result["three"]
    earlier = result["three"][result["three"].index('data-change="earlier"') :]
    assert " disabled" in earlier[: earlier.index(">")]
    assert result["html"].count("is-chosen") == 3 and 'is-chosen is-cursor" data-note-id="low"' in result["html"]
    assert "<strong>C4</strong> bar 1 · accompaniment" in result["single"] and "They are right" not in result["single"]
    assert "<strong>No note</strong> chosen" in result["none"] and result["none"].count(" disabled") >= 9


PRESS = """
const roll={dataset:{jobId:"s"},querySelectorAll:()=>[],querySelector:()=>null,closest:()=>null},at=(id,more={})=>R.pressRoll({target:{dataset:id?{noteId:id}:{},closest:()=>roll},pointerType:"touch",clientX:0,clientY:0,...more}),chosen=()=>[...(R.rollGroups.get("s")||["-"])];
"""


def test_presses_add_and_take_out_until_done() -> None:
    result = _roll(PRESS + """
const seen=[];at("low");seen.push(chosen());R.startGroup("s");at("high");at("end");seen.push(chosen());at("high");seen.push(chosen());at("");seen.push(chosen());R.choose("s",null);seen.push(chosen(),R.rollChoices.size);
at("low");at("late",{shiftKey:true});seen.push(chosen());at("late",{shiftKey:true});seen.push(chosen());console.log(JSON.stringify(seen));
""")
    assert result == [["-"], ["low", "high", "end"], ["low", "end"], ["low", "end"], ["-"], 0, ["low", "late"], ["low"]]


def test_the_keyboard_walks_on_and_takes_along() -> None:
    result = _roll("""
const sent=[];t.setFetch(async(url,options={})=>{if(options.method==="POST")sent.push([url,JSON.parse(options.body)]);return{ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>options.method==="POST"?{}:song,text:async()=>""}});
song.corrections.urls.together="/api/jobs/s/score/corrections/together";R.setJobs([{...job,score:{...job.score,detailsUrl:"/api/jobs/s/score/saved"}}]);
const target={dataset:{jobId:"s"},classList:{contains:name=>name==="roll-scroll"}},press=async(key,more={})=>{R.keyRoll({key,target,preventDefault(){},...more});for(let turn=0;turn<20;turn++)await new Promise(done=>setImmediate(done))};
await press("ArrowRight");await press("x");await press("ArrowRight");await press("ArrowRight");await press("x");const taken=[...R.rollGroups.get("s")];
await press("ArrowUp",{shiftKey:true});const kept=R.rollGroups.get("s").size;await press("ArrowUp",{shiftKey:true});await press("Delete");const after=R.rollGroups.size;await press("ArrowRight");await press("x");await press("Escape");
console.log(JSON.stringify({taken,sent,kept,after,left:R.rollGroups.size}));
""")
    assert result["taken"] == ["high", "late"] and result["kept"] == 2
    url, body = result["sent"][0]
    assert url.endswith("/together") and body["expectedRevision"] == 3
    assert [(item["target"]["noteId"], item["midiNote"]) for item in body["operations"]] == [("high", 76), ("late", 74)]
    assert [item["op"] for item in result["sent"][2][1]["operations"]] == ["delete_note"] * 2
    assert result["after"] == 0 and result["left"] == 0


def test_a_box_takes_the_notes_it_touches_and_only_the_mouse_draws_one() -> None:
    result = _roll("""
const mark=(id,x,y)=>({dataset:{noteId:id},getAttribute:name=>({x,y,width:10,height:5})[name]}),svg={querySelectorAll:()=>[mark("low",0,50),mark("high",0,20),mark("late",40,40)]};
const boxed=[R.notesInBox(svg,{left:5,right:45,top:0,bottom:42}),R.notesInBox(svg,{left:11,right:39,top:0,bottom:90})];
R.rollChoices.set("s","end");R.chooseInBox("s",["low","high"],false);const alone=[...R.rollGroups.get("s")];R.chooseInBox("s",["late"],false);const more=[...R.rollGroups.get("s")];R.chooseInBox("s",[],false);const same=R.rollGroups.get("s").size;
R.rollGroups.clear();R.rollChoices.set("s","end");R.chooseInBox("s",["low"],true);console.log(JSON.stringify({boxed,alone,more,same,shift:[...R.rollGroups.get("s")]}));
""")
    assert result["boxed"] == [["high", "late"], []]
    assert result["alone"] == ["low", "high"] and result["more"] == ["low", "high", "late"] and result["same"] == 3
    assert result["shift"] == ["end", "low"]
