"""A note is corrected in the repeats too (Cycle 325)."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.same_music import MOST_REPEATS, repeats
from test_frontend_score import DETAIL, SUMMARY, _run_node
from test_harmony_api import make_settings
from test_same_music import recorded_song, song


def test_the_repeats_of_every_bar_are_found() -> None:
    found = repeats(song())
    assert found == [[other for other in range(24) if other != bar and other % 8 == bar % 8] for bar in range(24)]


def test_the_chords_that_were_heard_do_not_matter() -> None:
    document = song()
    document["measures"][10]["chordSymbol"] = "F#m"
    assert repeats(document)[2] == [10, 18]


def test_silence_a_short_bar_and_a_short_song_have_no_repeats() -> None:
    document = song()
    document["measures"][10]["notes"] = []
    document["measures"][18]["beats"] = 2
    found = repeats(document)
    assert found[10] == [] and found[18] == [] and not any(bar in {10, 18} for others in found for bar in others)
    assert repeats({**document, "measures": document["measures"][:3]}) == [[], [], []] and repeats({**document, "measures": []}) == []


def test_one_bar_all_song_long_gives_no_endless_list() -> None:
    document = song()
    first = document["measures"][0]
    document["measures"] = [
        {**first, "measureIndex": index, "notes": [{**note, "quantizedBeat": note["quantizedBeat"] + 4 * index} for note in first["notes"]]}
        for index in range(60)
    ]
    assert {len(others) for others in repeats(document)} == {MOST_REPEATS}


@pytest.fixture
def saved(tmp_path):
    settings = make_settings(tmp_path)
    job_id = recorded_song(settings)
    with TestClient(create_app(settings)) as client:
        assert client.post(f"/api/jobs/{job_id}/score/construct").status_code == 202
        base = f"/api/jobs/{job_id}/score"

        def view(name: str = "corrected") -> list[dict]:
            return client.get(f"{base}/saved?includeMeasures=true&view={name}").json()["measures"]

        def post(path: str, **body):
            revision = client.get(base + "/corrections").json()["revision"]
            return client.post(f"{base}/corrections{path}", json={"expectedRevision": revision, **body})

        yield view, post


def test_the_saved_view_names_the_repeats_whatever_was_corrected(saved) -> None:
    view, post = saved
    before = [measure["sameMusic"] for measure in view()]
    assert before[2] == [10] and before[10] == [2]
    for note in view()[2]["notes"]:
        assert post("", operation={"op": "delete_note", "target": {"noteId": note["id"]}}).status_code == 200
    assert view()[2]["notes"] == [] and [measure["sameMusic"] for measure in view()] == before
    assert [measure["sameMusic"] for measure in view("original")] == before


# ---- On the page ----


def _note(note_id: str, bar: int, **more) -> dict:
    return {"id": note_id, "midiNote": 60, "noteName": "C4", "quantizedBeat": 4.0 * bar + 1, "quantizedDurationBeats": 1.0, "sourceKind": "other", "confidence": 0.3, "doubtful": True, **more}


def _page(body: str, **review) -> dict:
    corrections = {"revision": 0, "canUndo": True, "review": {"notes": {}, "deletedNotes": [], "chords": {}, "checkedNotes": [], **review}, "urls": {"add": "/api/jobs/s/score/corrections", "together": "/api/jobs/s/score/corrections/together"}}
    bars = [
        [_note("a", 0), _note("next", 0, quantizedBeat=2.0, midiNote=64)],
        [_note("b", 1)],
        [_note("c", 2), _note("line", 2, sourceKind="bass"), _note("pitch", 2, midiNote=61), _note("place", 2, quantizedBeat=9.5)],
        [_note("elsewhere", 3)],
    ]
    same = [[1, 2], [0, 2], [0, 1], []]
    measures = [{"measureIndex": index, "startSeconds": 2.0 * index, "endSeconds": 2.0 * index + 2, "harmony": [], "notes": notes, "sameMusic": same[index]} for index, notes in enumerate(bars)]
    detail = {**DETAIL, "corrections": corrections, "timing": {"tempoBpm": 120.0, "beatsPerMeasure": 4, "meterSource": "fallback-4/4"}, "measures": measures}
    return _run_node(f"""const song={json.dumps(detail)},job={{id:'s',score:{{...{json.dumps(SUMMARY)},fullDetailsUrl:'/api/jobs/s/score/saved?includeMeasures=true'}}}};t.setDetail('s',song);t.roll.setJobs([job]);
const R=t.roll,sent=[],at=id=>R.rollOrder(song).find(item=>item.note.id===id),ids=(id,change)=>R.repeatsOf(song,at(id),change).map(item=>item.note.id);
t.setFetch(async(url,options={{}})=>{{const post=options.method==="POST";if(post){{const body=JSON.parse(options.body);sent.push([String(url).split("/corrections")[1],(body.operations||[body.operation]).map(item=>[item.op,item.target.noteId])])}}return new Response(JSON.stringify(post?{{}}:song),{{headers:{{"Content-Type":"application/json"}}}})}});
document.getElementById=()=>null;
{body}""")


def test_the_same_note_has_the_same_pitch_line_and_place() -> None:
    result = _page("""
console.log(JSON.stringify({all:ids("a","delete"),right:ids("a","confirm"),alone:ids("elsewhere","delete"),none:R.repeatsOf({...song,measures:song.measures.map(({sameMusic,...bar})=>bar)},at("a"))}));
""")
    assert result == {"all": ["b", "c"], "right": ["b", "c"], "alone": [], "none": []}


def test_a_doubtful_note_takes_no_sure_ones_along() -> None:
    result = _page("""
at("c").note.doubtful=false;console.log(JSON.stringify({doubtful:ids("a","delete"),sure:ids("c","delete"),right:ids("c","confirm")}));
""")
    assert result == {"doubtful": ["b"], "sure": ["a", "b"], "right": ["a", "b"]}


def test_a_changed_note_goes_on_with_those_changed_with_it() -> None:
    changed = {"noteName": "B3"}
    result = _page('for(const id of ["a","b"])at(id).note.doubtful=false;console.log(JSON.stringify([ids("a","up"),ids("c","up")]));', notes={"a": changed, "b": changed})
    assert result == [["b"], []]


def test_a_note_that_was_called_right_is_left_alone() -> None:
    assert _page('console.log(JSON.stringify(ids("a","delete")));', checkedNotes=["c"]) == ["b"]


def test_the_panel_offers_it_and_it_is_off_at_first() -> None:
    result = _page("""
const panel=id=>{R.rollChoices.set("s",id);return R.renderRollPanel(job,song)};
const off=panel("a"),alone=panel("elsewhere");R.setRepeats("s",true);
console.log(JSON.stringify({off,alone,on:panel("a")}));
""")
    assert "Do the same in bars 2 and 3" in result["off"] and "data-repeats-too" not in result["alone"]
    box = lambda html: html.split("data-repeats-too")[1].split(">")[0]  # noqa: E731
    assert "checked" not in box(result["off"]) and box(result["on"]).endswith(" checked")


def test_the_notes_that_go_along_are_outlined() -> None:
    result = _page("""
const roll=id=>{R.rollChoices.set("s",id);return t.links.renderScoreRoll(job,song)};
const off=roll("a");R.setRepeats("s",true);const on=roll("a");
console.log(JSON.stringify([off,on,roll("elsewhere")].map(html=>[...html.matchAll(/is-repeat" data-note-id="(\\w+)"/g)].map(match=>match[1]))));
""")
    assert result == [[], ["b", "c"], []]


def test_every_change_is_made_there_too_as_one_step() -> None:
    result = _page("""
const make=async change=>{R.rollChoices.set("s","a");await R.changeNote("s",change,"x");return [sent.at(-1),R.rollChoices.get("s"),t.getElement("#jobs-message").textContent]};
const alone=await make("delete");R.setRepeats("s",true);
console.log(JSON.stringify({alone,gone:await make("delete"),right:await make("confirm"),up:await make("up")}));
""")
    assert result["alone"][0] == ["", [["delete_note", "a"]]]
    assert result["gone"][0] == ["/together", [["delete_note", "a"], ["delete_note", "b"], ["delete_note", "c"]]]
    assert result["gone"][1] == "next" and result["gone"][2] == "Deleted 3 notes. Undo restores all of them."
    assert result["right"][:2] == [["/together", [["confirm_note", "a"], ["confirm_note", "b"], ["confirm_note", "c"]]], "next"] and result["right"][2].startswith("3 notes are right.")
    assert result["up"][0][0] == "/together" and len(result["up"][0][1]) == 3 and result["up"][1] == "a"


def test_the_next_question_is_not_about_a_note_just_settled() -> None:
    result = _page("""
at("next").note.doubtful=false;const after=async()=>{R.rollChoices.set("s","a");await R.changeNote("s","delete","x");return R.rollChoices.get("s")};
const alone=await after();R.setRepeats("s",true);
console.log(JSON.stringify([alone,await after()]));
""")
    # The next doubtful note is the one in bar 2. When it goes along, the one after it is asked about.
    assert result == ["b", "pitch"]


def test_the_menus_of_the_panel_go_along_and_those_of_the_table_do_not() -> None:
    result = _page("""
R.setRepeats("s",true);R.rollChoices.set("s","a");
const select=panel=>({dataset:{noteId:"a",focusKey:"x"},closest:()=>panel}),pick=async panel=>{await R.sendNoteChoice("s",select(panel),{op:"set_line",line:"bass"},()=>true,"one",count=>`${count} notes`);return sent.at(-1)};
console.log(JSON.stringify([await pick({}),await pick(null)]));
""")
    assert result[0] == ["/together", [["set_line", "a"], ["set_line", "b"], ["set_line", "c"]]] and result[1] == ["", [["set_line", "a"]]]


def test_the_key_turns_it_on_and_off() -> None:
    result = _page("""
const said=[],press=key=>{R.keyRoll({key,preventDefault(){},target:{dataset:{jobId:"s"},classList:{contains:name=>name==="roll-scroll"}}});said.push(t.getElement("#roll-voice").textContent)};
R.rollChoices.set("s","a");press("r");await R.changeNote("s","delete","x");const on=sent.at(-1)[0];R.rollChoices.set("s","a");press("r");await R.changeNote("s","delete","x");
R.rollChoices.set("s","elsewhere");press("r");
console.log(JSON.stringify({said,on,off:sent.at(-1)[0]}));
""")
    assert result == {"said": ["The same is done in bars 2 and 3.", "Only this note is changed.", "This note does not come again."], "on": "/together", "off": ""}
