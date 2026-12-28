"""Several files are added in one go (Cycle 296)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from test_frontend_score import _run_node

PAGE = Path(__file__).resolve().parents[1] / "app" / "templates" / "index.html"


def _add(files: list[tuple[str, int]], answers: dict | None = None, *, song: str = "", twice: bool = False) -> dict:
    """Choose these files and press the button. ``answers`` says for a file what goes wrong: a status, or 0 for no server."""
    return _run_node(f"""
const guards=new Set(),asks=[];window.addEventListener=(type,act)=>{{if(type==="beforeunload")guards.add(act)}};window.removeEventListener=(type,act)=>guards.delete(act);
const answers={json.dumps(answers or {})},sent=[],asked=[],says=[],busy=[];let number=0;
global.FormData=class{{append(name,value){{this[name]=value}}}};
global.XMLHttpRequest=class{{
  constructor(){{this.on={{}};this.up={{}};this.upload={{addEventListener:(type,act)=>{{this.up[type]=act}}}}}}
  open(){{}} addEventListener(type,act){{this.on[type]=act}}
  send(body){{const name=body.file.name;sent.push(name+(body.again?" again":""));if(body.again)delete answers[name];asks.push([...guards].some(act=>{{let held=false;act({{preventDefault(){{held=true}}}});return held}}));busy.push(document.querySelector("#media-file").disabled);this.up.progress({{lengthComputable:true,loaded:1,total:2}});says.push(message.textContent);
    if(answers[name]===0)return this.on.error();
    this.status=answers[name]||202;this.responseText=JSON.stringify(answers[name]?{{detail:answers[name]===409?`This file is already here as “${{name}}”.`:"No room."}}:{{id:String(++number).padStart(32,"0")}});this.on.load()}}
}};
t.setFetch(async(url,options={{}})=>{{if(options.method==="POST")asked.push([url.replace(/0{{20,}}/,""),JSON.parse(options.body)]);return new Response(JSON.stringify(url.endsWith("/library")?{{createdSong:number===1}}:Array.from({{length:number}},(_,at)=>({{id:String(at+1).padStart(32,"0"),status:"queued"}}))),{{headers:{{"Content-Type":"application/json"}}}})}});
const message=document.querySelector("#upload-message"),line=document.querySelector("#selected-file"),title=document.querySelector("#drop-title");
document.querySelector("#add-song").value={json.dumps(song)};
t.selectFiles({json.dumps([{"name": name, "size": size} for name, size in files])});
const chosen=t.chosen(),before=[title.textContent,line.textContent,message.textContent];
await t.uploadChosen();const first=[message.textContent,t.chosen()];if({json.dumps(twice)})await t.uploadChosen();
console.log(JSON.stringify({{asks,guarded:guards.size,first,chosen,before,sent,asked,says,busy,after:message.textContent,left:t.chosen(),line:line.textContent,open:!document.querySelector("#media-file").disabled}}));
""")


def test_each_file_becomes_a_recording_of_its_own():
    page = _add([("one.mp3", 2 * 1024**2), ("two.wav", 1024**2), ("three.flac", 1024**2), ("four.m4a", 1024**2)])
    assert page["before"] == ["4 files selected", "one.mp3, two.wav and 2 more · 5.0\u00a0MB", "4 files are ready to upload. Each becomes a recording of its own."]
    assert page["sent"] == ["one.mp3", "two.wav", "three.flac", "four.m4a"]
    assert page["asked"] == [[f"/api/jobs/{number}/draft", {"allowModelDownload": False}] for number in "1234"]
    assert page["says"][1] == "Uploading 2 of 4, two.wav: 50%" and page["busy"] == [True] * 4 and page["open"]
    assert page["after"] == "4 recordings added. PopEx drafts one after another; each step shows below."
    assert page["left"] == [] and page["line"] == "No file selected"


def test_one_file_reads_as_before():
    page = _add([("one.mp3", 1024**2)])
    assert page["before"] == ["File selected", "one.mp3 · 1.0\u00a0MB", "one.mp3 is selected and ready to upload."]
    assert page["says"] == ["Uploading one.mp3: 50%"]
    assert page["after"] == "Upload saved. PopEx is drafting the score; each step shows on the recording below."
    wrong = _add([("cover.jpg", 10)])
    assert wrong["sent"] == [] and wrong["after"].startswith("PopEx reads audio and video files")


def test_what_is_no_recording_is_left_out_and_named():
    page = _add([("one.mp3", 10), ("cover.jpg", 10), ("two.mp3", 10)])
    assert page["chosen"] == page["sent"] == ["one.mp3", "two.mp3"]
    assert page["before"][2] == (
        "2 files are ready to upload. Each becomes a recording of its own. "
        "cover.jpg is left out: PopEx reads audio and video files, such as MP3, WAV, AIFF, M4A, Opus, MP4, and MOV."
    )
    assert _add([("cover.jpg", 10), ("notes.txt", 10)])["sent"] == []


def test_a_file_that_fails_keeps_none_of_the_others_back():
    page = _add([("one.mp3", 10), ("two.mp3", 10), ("three.mp3", 10)], {"two.mp3": 507})
    assert page["sent"] == ["one.mp3", "two.mp3", "three.mp3"] and len(page["asked"]) == 2
    assert page["after"].startswith("2 recordings added.") and page["after"].endswith("two.mp3 was not added and is still chosen: No room.")
    assert page["left"] == ["two.mp3"]


def test_when_popex_is_gone_the_rest_stays_chosen():
    page = _add([("one.mp3", 10), ("two.mp3", 10), ("three.mp3", 10)], {"two.mp3": 0})
    assert page["sent"] == ["one.mp3", "two.mp3"] and page["left"] == ["two.mp3", "three.mp3"]
    assert "2 files were not added and are still chosen: the upload was cut off." in page["after"]


def test_several_versions_go_to_the_song_that_was_named():
    page = _add([("studio.mp3", 10), ("live.mp3", 10)], song="Midnight Train")
    filed = [body["title"] for url, body in page["asked"] if url.endswith("/library")]
    assert filed == ["Midnight Train", "Midnight Train"] and "“Midnight Train”" in page["after"]


def test_the_page_takes_several_files():
    page = PAGE.read_text(encoding="utf-8")
    assert re.search(r'<input id="media-file"[^>]* multiple ', page) and "Choose files or drop them here" in page


def test_a_file_that_is_here_already_is_added_again_only_when_asked_twice():
    page = _add([("one.mp3", 10)], {"one.mp3": 409}, twice=True)
    assert page["first"] == ["This file is already here as “one.mp3”. Press “Upload and prepare” again to add it a second time.", ["one.mp3"]]
    assert page["sent"] == ["one.mp3", "one.mp3 again"] and page["after"].startswith("Upload saved.") and page["left"] == []


def test_the_new_ones_among_many_are_added():
    page = _add([("one.mp3", 10), ("two.mp3", 10), ("three.mp3", 10)], {"one.mp3": 409, "three.mp3": 409}, twice=True)
    assert page["first"][0].startswith("1 recording added.") and page["first"][1] == ["one.mp3", "three.mp3"]
    assert page["first"][0].endswith("2 files are already here: one.mp3, three.mp3. Press “Upload and prepare” again to add them a second time.")
    assert page["sent"][3:] == ["one.mp3 again", "three.mp3 again"] and page["left"] == []


def test_trying_a_failed_file_again_adds_no_copies():
    page = _add([("one.mp3", 10), ("two.mp3", 10)], {"one.mp3": 409, "two.mp3": 507}, twice=True)
    assert page["first"][1] == ["two.mp3"] and "a second time" not in page["first"][0] and "already here as “one.mp3”" in page["first"][0]
    assert page["sent"] == ["one.mp3", "two.mp3", "two.mp3"]


def test_the_browser_asks_before_the_page_is_left_while_files_are_sent():
    page = _add([("one.mp3", 10), ("two.mp3", 10), ("three.mp3", 10)], {"two.mp3": 507})
    assert page["asks"] == [True, True, True] and page["guarded"] == 0  # and no more once that has ended
    assert _add([("one.mp3", 10)], {"one.mp3": 0})["guarded"] == 0
