"""Local score notation reuses saved MusicXML without changing predictions."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

import pytest

from test_frontend_score import SUMMARY, _run_node
from test_harmony_api import make_settings
from test_score_corrections import add, build, client_for, saved, score_file_digest
from test_score_percussion import create_drum_job

ROOT = Path(__file__).resolve().parents[1]


def test_saved_score_has_local_notation_page(tmp_path):
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        page = client.get(f"/jobs/{job_id}/notation")
    assert page.status_code == 200
    assert "Show bars" in page.text and "/static/styles.css?v=" in page.text and "/static/theme.js?v=" in page.text
    assert "score-notation.js" in page.text
    assert page.headers["cache-control"] == "no-store"
    assert page.headers["referrer-policy"] == "no-referrer"
    policy = page.headers["content-security-policy"]
    assert "script-src 'self'" in policy and "connect-src 'self'" in policy
    assert "frame-ancestors 'none'" in policy and "base-uri 'none'" in policy
    assert "unsafe-eval" not in policy
    assert not re.search(r"<script(?![^>]*src=)", page.text)
    assert not re.search(r"(?:src|href)=\"https?://", page.text)
    assert "/static/score-notation.js?v=" in page.text
    assert 'id="notation-paper" aria-hidden="true"' in page.text


@pytest.mark.parametrize("job_id", ["no-such-job", "0" * 32, "http:example.com"])
def test_notation_page_rejects_unknown_or_invalid_recordings(tmp_path, job_id):
    with client_for(make_settings(tmp_path)) as client:
        assert client.get(f"/jobs/{job_id}/notation").status_code == 404


def test_a_dead_address_shows_a_page_to_people_and_json_to_programs(tmp_path):
    browser = {"Accept": "text/html,application/xhtml+xml,*/*;q=0.8"}
    gone = "0" * 32
    with client_for(make_settings(tmp_path)) as client:
        for address in (f"/jobs/{gone}/notation", "/library", "/jobs/%3Cscript%3Ealert(1)%3C/script%3E"):
            page = client.get(address, headers=browser)
            assert page.status_code == 404 and page.headers["content-type"] == "text/html; charset=utf-8"
            assert "There is nothing at this address" in page.text and 'href="/#recordings"' in page.text and 'href="/#add"' in page.text
            assert "alert(1)" not in page.text and gone not in page.text  # the address is not repeated
            assert "script-src 'self'" in page.headers["content-security-policy"] and "/static/styles.css?v=" in page.text
        # Programs keep the answer they had, the API whoever asks.
        assert client.get(f"/jobs/{gone}/notation").json() == {"detail": "Job not found"}
        for address in (f"/api/jobs/{gone}", "/api/nothing", "/static/nothing.js"):
            assert client.get(address, headers=browser).headers["content-type"] != "text/html; charset=utf-8"
        assert client.get("/", headers=browser).status_code == 200


def test_pinned_renderer_and_complete_notices_are_served_locally(tmp_path):
    vendor = ROOT / "app/static/vendor/osmd-2.2.1"
    manifest = json.loads((vendor / "manifest.json").read_text())
    asset = (vendor / manifest["file"]).read_bytes()
    assert len(asset) == manifest["bytes"] == 1420444
    assert hashlib.sha256(asset).hexdigest() == manifest["sha256"] == "224ee5bee61d31ff3d07ade025f931a6cecd394cb54d2e39b1e7af2f0c7f1f5d"
    assert b"sourceMappingURL" not in asset
    notices = (vendor / manifest["notices"]).read_text(encoding="utf-8")
    for value in ("PhonicScore", "Mohit Muthanna", "Tim Perry", "Tomasz Ciborski", "Basarat Ali Syed",
                  "Stuart Knightley", "Calvin Metcalf", "Barnesandnoble", "Vitaly Puzrin",
                  "Jean-loup Gailly", "Mark Adler", "Simon Tatham", "zlib notice", "MIT option selected"):
        assert value in notices
    with client_for(make_settings(tmp_path)) as client:
        response = client.get("/static/vendor/osmd-2.2.1/opensheetmusicdisplay.min.js")
        assert response.status_code == 200 and response.content == asset
        license_response = client.get("/static/vendor/osmd-2.2.1/opensheetmusicdisplay.min.js.LICENSE.txt")
        assert license_response.status_code == 200 and "PhonicScore" in license_response.text
    assert "-text" in (ROOT / ".gitattributes").read_text()
    assert "recursive-include app/static *" in (ROOT / "MANIFEST.in").read_text()
    assert "recursive-include app/templates *" in (ROOT / "MANIFEST.in").read_text()


def test_saved_export_headers_describe_actual_snapshot_and_reads_preserve_files(tmp_path):
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        digest = score_file_digest(settings, job_id)
        assert add(client, job_id, 0, {"op": "set_pitch", "target": {"noteId": "p_c"}, "midiNote": 62}).status_code == 200
        for view in ("corrected", "original"):
            detail = saved(client, job_id, view)
            for format in ("musicxml", "midi", "json"):
                response = client.get(f"/api/jobs/{job_id}/score/saved/download?format={format}&view={view}")
                assert response.status_code == 200
                assert response.headers["x-popex-score-created-at"] == detail["createdAt"]
                assert response.headers["x-popex-correction-revision"] == "1"
                assert response.headers["x-popex-score-view"] == view
                assert response.headers["cache-control"] == "no-store"
        assert score_file_digest(settings, job_id) == digest


def test_main_score_action_links_only_saved_scores_to_local_notation():
    result = _run_node(f'''
const ready=t.renderJob({{id:"done",draft:{{}},score:{json.dumps(SUMMARY)}}});
const waiting=t.renderJob({{id:"waiting",draft:{{}},score:{{...{json.dumps(SUMMARY)},available:false}}}});
console.log(JSON.stringify({{ready,waiting}}));
''')
    assert 'href="/jobs/done/notation">Open notation</a>' in result["ready"]
    assert "Open notation" not in result["waiting"]


def notation_node(body, audio_setup=""):
    """Unit-test the view controller, not a substitute for real OSMD browser QA."""
    script = r'''
const fs=require("fs");
const nodes=new Map();
class Element {
  constructor(tag="div"){this.tag=tag;this.value="";this.children=[];this.options=[];this.dataset={};this.listeners={};this.textContent="";this.disabled=false;this.hidden=false;this.className="";this.isConnected=true;this.focused=false;}
  addEventListener(kind,handler){this.listeners[kind]=handler;}
  setAttribute(name,value){this[name]=value;}
  reportValidity(){return true;}
  contains(item){return (this.elements||[]).includes(item);}
  focus(){global.document.activeElement=this;this.focused=true;}
  replaceChildren(...items){for(const old of this.children)old.parent=null;this.children=[];this.options=[];for(const item of items)this.append(item);}
  append(...items){for(const item of items){item.parent=this;this.children.push(item);if(this.tag==="select")this.options.push(item);}}
  add(item){this.append(item);}
  remove(){if(this.parent)this.parent.children=this.parent.children.filter(item=>item!==this);}
  querySelector(selector){return this.children.find(item=>item.tag===selector)||null;}
  querySelectorAll(selector){const found=[];const walk=node=>{for(const item of node.children){if(item.tag===selector)found.push(item);walk(item);}};walk(this);return found;}
  get selectedIndex(){return this.options.findIndex(option=>option.value===this.value);}
}
function element(id){if(!nodes.has(id))nodes.set(id,new Element(["notation-part","notation-view","notation-instrument","notation-tuning","notation-capo"].includes(id)?"select":"div"));return nodes.get(id);}
global.document={getElementById:element,createElement:tag=>new Element(tag)};
global.Option=class extends Element{constructor(label,value){super("option");this.textContent=label;this.value=value;}};
global.location={pathname:"/jobs/"+"a".repeat(32)+"/notation"};
element("notation-view").value="corrected";
element("notation-from").value="1";element("notation-through").value="2";element("notation-zoom").value="1";
element("notation-controls").elements=["notation-view","notation-part","notation-tuning","notation-capo","notation-from","notation-through","notation-zoom","notation-render"].map(element);
element("notation-paper-size").value="a4";
let failRender=false,forceRevision=null,xml="<?xml version='1.0'?><score-partwise/>",rendererCalls=0,parts=[{id:"drums",name:"Drums"}];
const requested=[];
let details=()=>({available:true,createdAt:"2026-10-16T00:00:00Z",counts:{measures:2},corrections:{revision:3},exportParts:parts,warnings:["Review drums."]});
global.fetch=async url=>{
  requested.push(url);
  if(url.includes("/download?"))return new Response(xml,{headers:{"X-PopEx-Score-Created-At":details().createdAt,"X-PopEx-Correction-Revision":String(forceRevision??3),"X-PopEx-Score-View":new URL(url,"http://local").searchParams.get("view")}});
  return new Response(JSON.stringify(url.includes("/score/saved")?details():{title:"<img src=x onerror=evil>",version:{label:"Live",kind:global.kindOfVersion||"live"}}));
};
global.DOMParser=class {parseFromString(){return {documentElement:{localName:"score-partwise"},querySelector:()=>null,querySelectorAll:()=>[]};}};
const renderers=[];
// Like the real renderer, loading a document resets the zoom to 1.
global.opensheetmusicdisplay={OpenSheetMusicDisplay:class{constructor(stage,options){this.stage=stage;this.options=options;this.Zoom=1;this.EngravingRules={MetronomeMarkXShift:-6};rendererCalls++;renderers.push(this);}async load(){this.Zoom=1;}render(){if(failRender)throw new Error("simulated renderer failure");this.renderedZoom=this.Zoom;this.stage.append(new Element("svg"));}}};
global.XMLSerializer=class{serializeToString(){return "<score-partwise/>";}};
let printed=0;global.print=()=>{printed++;};
__AUDIO_SETUP__
const file=__FILE__;
let source=fs.readFileSync(file,"utf8").replace("if (match) open();","globalThis.t={open,reload,render,show,boundedXml,endpoint,element,printScore,printEveryPart,printSize,greyChords,nameGhosts,drawGhosts}; if (match) reload();");
eval(source);
(async()=>{for(let i=0;i<8;i++)await new Promise(resolve=>setImmediate(resolve)); __BODY__})().catch(error=>{console.error(error);process.exit(1);});
'''.replace("__FILE__", json.dumps(str(ROOT / "app/static/score-notation.js"))).replace("__BODY__", body).replace("__AUDIO_SETUP__", audio_setup)
    result = subprocess.run(["node", "-"], input=script, cwd=ROOT, check=True, capture_output=True, text=True, encoding="utf-8")
    return json.loads(result.stdout)


def test_notation_controller_part_view_local_fetch_and_failure_preservation():
    result = notation_node('''
t.element("notation-part").value="drums";
await t.render({preventDefault(){}});
const first=t.element("notation-paper").children[0];
failRender=true;await t.render({preventDefault(){}});
console.log(JSON.stringify({requested,title:t.element("recording-title").textContent,partName:t.element("notation-part").options[1].textContent,preserved:first===t.element("notation-paper").children[0],message:t.element("notation-status").textContent,rendererCalls}));
''')
    assert all(url.startswith("/api/jobs/" + "a" * 32) for url in result["requested"])
    assert any("part=drums" in url and "view=corrected" in url for url in result["requested"])
    assert result["title"].startswith("<img")  # assigned as textContent, never interpreted
    assert result["partName"] == "Drums"
    assert result["preserved"] and result["rendererCalls"] == 2
    assert "previous render remains shown" in result["message"]


@pytest.mark.parametrize("setup,expected", [
    ("forceRevision=4;", "score changed while loading"),
    ("xml='<!DOCTYPE score-partwise><score-partwise/>';", "unsupported declarations"),
    ("t.element('notation-through').value='401';", "1 to 400 bars"),
    ("t.element('notation-part').value='drums';parts=[];", "part no longer exists"),
])
def test_notation_controller_refuses_stale_unsafe_or_invalid_selection(setup, expected):
    result = notation_node(setup + '''await t.render({preventDefault(){}});console.log(JSON.stringify({message:t.element("notation-status").textContent,rendererCalls}));''')
    assert expected.lower() in result["message"].lower()
    assert result["rendererCalls"] == 0


def test_a_long_song_opens_whole_and_can_be_heard_whole():
    # Both scripts have the same limit, so no song is shown without its sound.
    page = (ROOT / "app/static/score-notation.js").read_text(encoding="utf-8")
    sound = (ROOT / "app/static/score-notation-audio.js").read_text(encoding="utf-8")
    help_text = (ROOT / "app/templates/score-notation.html").read_text(encoding="utf-8")
    assert "const MOST_BARS = 400;" in page and "end - start >= 400" in sound and "Up to 400 bars" in help_text
    assert "128" not in page and "127" not in page
    result = notation_node('''
await t.open();
console.log(JSON.stringify({to:t.element("notation-through").value,caption:t.element("notation-rendered").textContent}));
''', "let long=162;const plain=global.fetch;global.fetch=async url=>{const answer=await plain(url);if(!url.includes('/score/saved?'))return answer;"
         "const body=await answer.json();body.counts.measures=long;return new Response(JSON.stringify(body));};")
    assert result == {"to": "162", "caption": "Full score, bars 1 to 162 of 162"}


TUNINGS = """const send=[];let refuse=null,failed=null,chosen="standard",stamp=0;
let request={bass:"bass",guitar:"other",capo:{guitar:2}};
const tab=()=>({part:"bass-tab",instrument:"bass",label:"Bass",tuning:chosen,withoutPlace:chosen==="standard"?40:0,
  tunings:[{id:"standard",name:"Standard 4-string (E A D G)"},{id:"half_step_down",name:"Half step down (Eb Ab Db Gb)"}],
  better:chosen==="standard"?{id:"half_step_down",name:"Half step down (Eb Ab Db Gb)",withoutPlace:0}:null});
parts=[{id:"melody",name:"Melody"},{id:"bass-tab",name:"Bass with TAB"}];
details=()=>({available:true,createdAt:`2026-10-16T00:00:0${stamp}Z`,counts:{measures:2},corrections:{revision:3},exportParts:parts,warnings:[],tabTunings:[tab()]});
const plain=global.fetch;global.setTimeout=(work)=>{setImmediate(work);return 0;};
global.fetch=async(url,options)=>{
  if(options?.method==="PUT"||options?.method==="POST"){send.push([options.method,url.replace("a".repeat(32),"ID"),options.body?JSON.parse(options.body):null]);
    if(refuse&&options.method==="POST")return new Response(JSON.stringify({detail:refuse}),{status:409});
    if(options.method==="POST"&&!failed){chosen="half_step_down";stamp++;}return new Response("{}");}
  if(url.endsWith("a".repeat(32)))return new Response(JSON.stringify({title:"Song",score:{status:failed?"failed":"completed",error:failed,createdAt:details().createdAt,
    tablature:{request}}}));
  return plain(url);};"""


def test_capo_follows_the_music_that_can_show_guitar_shapes() -> None:
    result = notation_node('''
parts=[{id:"melody",name:"Melody",instruments:true},{id:"bass-tab",name:"Bass"},{id:"drums",name:"Drums"}];
const before=details;
let hasShapeChords=false;
details=()=>({...before(),hasShapeChords,instruments:[{id:"trumpet",name:"Trumpet"}]});
const seen=async(id,written="")=>{
  t.element("notation-part").value=id;t.element("notation-instrument").value=written;await t.show();
  return !t.element("notation-capo-choice").hidden;
};
await t.open();
const plain=await seen("");
hasShapeChords=true;
const chords=[await seen(""),await seen("melody"),await seen("melody","trumpet"),await seen("bass-tab"),await seen("drums")];
parts.push({id:"guitar-tab",name:"Guitar"});
details=()=>({...before(),hasShapeChords,tabTunings:[{part:"guitar-tab",instrument:"guitar",tuning:"standard"}]});
const separate=[await seen(""),await seen("melody"),await seen("bass-tab")];
hasShapeChords=false;
console.log(JSON.stringify({plain,chords,separate,guitar:await seen("guitar-tab"),fret:t.element("notation-capo").value}));
''')
    assert result == {"plain": False, "chords": [True, True, False, True, False],
                      "separate": [True, False, False], "guitar": True, "fret": "0"}


CAPO = TUNINGS + """
const previous=details;
details=()=>({...previous(),hasShapeChords:true,tablature:{request:{capo:{guitar:stamp ? 0 : 3}}}});
request={bass:"bass",guitar:null,tunings:{bass:"drop_d",guitar:"dadgad"},capo:{guitar:2}};"""


def test_removing_a_capo_keeps_the_latest_choices_and_the_shown_bars() -> None:
    result = notation_node('''
await t.open();
t.element("notation-part").value="melody";t.element("notation-from").value="2";await t.show();
const capo=t.element("notation-capo"),before=capo.value;
capo.focus();capo.value="0";const writing=capo.listeners.change();
const locked=capo.disabled&&t.element("notation-tuning").disabled;
await writing;
console.log(JSON.stringify({before,locked,after:capo.value,enabled:!capo.disabled,options:capo.options.map(item=>item.value),
  send,caption:t.element("notation-rendered").textContent}));
''', CAPO)
    assert result["before"] == "3" and result["after"] == "0"
    assert result["locked"] and result["enabled"]
    assert result["options"] == [str(fret) for fret in range(10)]
    assert result["send"] == [
        ["PUT", "/api/jobs/ID/score/tablature", {"bass": "bass", "guitar": None,
         "tunings": {"bass": "drop_d", "guitar": "dadgad"}, "capo": {"guitar": 0}}],
        ["POST", "/api/jobs/ID/score/construct?force=true", None],
    ]
    assert result["caption"] == "Melody, bar 2 of 2"


@pytest.mark.parametrize("trouble", ["refuse", "failed"])
def test_a_failed_capo_change_keeps_the_fret_on_the_page(trouble) -> None:
    result = notation_node('''
await t.open();
TROUBLE="Try again later.";
const capo=t.element("notation-capo");
capo.value="9";await capo.listeners.change();
console.log(JSON.stringify({sent:send[0][2].capo,fret:capo.value,status:t.element("notation-status").textContent,disabled:capo.disabled}));
'''.replace("TROUBLE", trouble), CAPO)
    assert result == {"sent": {"guitar": 9}, "fret": "3", "disabled": False,
                      "status": "Try again later. The score on this page is unchanged."}


def test_the_strings_are_chosen_beside_the_tab() -> None:
    result = notation_node('''
const said=()=>({choice:!t.element("notation-tuning-choice").hidden,line:t.element("notation-strings").hidden?"":t.element("notation-strings-text").textContent,use:!t.element("notation-strings-use").hidden});
const rest=async()=>{for(let i=0;i<60;i++)await new Promise(resolve=>setImmediate(resolve));};
await t.open();const full=said();
t.element("notation-part").value="bass-tab";await t.show();const before=said();
const options=t.element("notation-tuning").options.map(option=>option.textContent);
t.element("notation-strings-use").listeners.click();await rest();
console.log(JSON.stringify({full,before,options,after:said(),tuning:t.element("notation-tuning").value,send,status:t.element("notation-status").textContent}));
''', TUNINGS)
    assert result["full"]["choice"] is False and result["full"]["line"] == ""  # the full score has no strings of its own
    assert result["before"] == {
        "choice": True, "use": True,
        "line": "40 notes have no place on these strings, so the TAB has no number for them. In Half step down (E♭ A♭ D♭ G♭) all of them have one.",
    }
    assert result["options"] == ["Standard 4-string (E A D G)", "Half step down (E♭ A♭ D♭ G♭)"]
    assert result["send"] == [  # the other choices stay as they are
        ["PUT", "/api/jobs/ID/score/tablature", {"bass": "bass", "guitar": "other", "tunings": {"bass": "half_step_down"}, "capo": {"guitar": 2}}],
        ["POST", "/api/jobs/ID/score/construct?force=true", None],
    ]
    assert result["after"]["line"] == "" and result["tuning"] == "half_step_down"
    assert result["status"].startswith("Showing Bass with TAB")


@pytest.mark.parametrize("trouble", ["refuse", "failed"])
def test_a_tuning_that_cannot_be_written_leaves_the_page_as_it_is(trouble) -> None:
    result = notation_node('''
t.element("notation-part").value="bass-tab";await t.open();t.element("notation-part").value="bass-tab";await t.show();
TROUBLE="Something else is running.";
t.element("notation-tuning").value="half_step_down";t.element("notation-tuning").listeners.change();
for(let i=0;i<60;i++)await new Promise(resolve=>setImmediate(resolve));
console.log(JSON.stringify({status:t.element("notation-status").textContent,tuning:t.element("notation-tuning").value,line:t.element("notation-strings").hidden}));
'''.replace("TROUBLE", trouble), TUNINGS)
    assert result == {"status": "Something else is running. The score on this page is unchanged.", "tuning": "standard", "line": False}


def test_the_notation_asks_to_check_the_count_before_the_music_is_read() -> None:
    result = notation_node('''
const line=t.element("notation-count"),asks=async()=>{await t.open();return !line.hidden;};
const first=await asks(),link=t.element("notation-count-wrong").href;
extra={checkCountFirst:false};const steady=await asks();
extra={stale:true};const old=await asks();
extra={corrections:{revision:3,activeCount:1}};const corrected=await asks();
extra={corrections:{revision:3,activeCount:0,review:{checkedBars:[2]}}};const checked=await asks();
extra={};await asks();t.element("notation-count-right").listeners.click();
const right=[line.hidden,t.element("notation-scroll").focused,stored],later=await asks();
extra={createdAt:"2026-10-17T00:00:00Z"};
console.log(JSON.stringify({first,link,steady,old,corrected,checked,right,later,next:await asks()}));
''', "const stored={};global.localStorage={getItem:key=>stored[key]??null,setItem:(key,value)=>{stored[key]=value;}};"
         "let extra={};const usual=details;details=()=>({...usual(),checkCountFirst:true,stale:false,...extra});")
    assert result["first"] is True and result["link"] == f"/jobs/{'a' * 32}#bar-lines-{'a' * 32}"
    assert [result[key] for key in ("steady", "old", "corrected", "checked")] == [False] * 4
    # The start page reads the same answer.
    assert result["right"] == [True, True, {f"popex-count-right-{'a' * 32}": "2026-10-16T00:00:00Z"}]
    assert result["later"] is False and result["next"] is True


MOVED_BARS = """const send=[];let stamp=0,polls=0,refuse=false;
details=()=>({available:true,createdAt:`2026-10-16T00:00:0${stamp}Z`,counts:{measures:2},corrections:{revision:3},exportParts:parts,warnings:[],checkCountFirst:stamp===0});
const plain=global.fetch;global.setTimeout=work=>{setImmediate(work);return 0;};
let moves=[1,2,3],eighthsPerBeat=2;
global.fetch=async(url,options)=>{
  if(options?.method){send.push([options.method,url.replace("a".repeat(32),"ID"),options.body?JSON.parse(options.body):null]);
    if(refuse&&options.method==="POST")return new Response(JSON.stringify({detail:"Something else is running."}),{status:409});
    polls=3;return new Response("{}");}
  if(url.endsWith("a".repeat(32))){const running=polls>0;if(running&&--polls===0)stamp++;
    return new Response(JSON.stringify({title:"Song",score:{status:"completed",createdAt:details().createdAt,barLineChoice:{moves,eighthsPerBeat}},
      draft:{running,progress:running?{step:"harmonize",steps:[{key:"harmonize",label:"Listening for chords"}]}:null}}));}
  return plain(url);};
const said=[],line=()=>t.element("notation-count"),beats=()=>t.element("notation-count-beats"),rest=async()=>{for(let i=0;i<80;i++){await new Promise(resolve=>setImmediate(resolve));const now=t.element("notation-count-text").textContent;if(said.at(-1)!==now)said.push(now);}};
"""


def test_the_bar_lines_are_moved_where_the_count_is_heard() -> None:
    result = notation_node('''
await t.open();const before=[line().hidden,beats().hidden,t.element("notation-count-right").hidden];
t.element("notation-count-hear").listeners.click();
const asked=[line().dataset.asked,beats().hidden,t.element("notation-count-right").hidden,beats().children.map(button=>button.textContent)];
beats().children[2].listeners.click();await rest();
const after={hidden:line().hidden,status:t.element("notation-status").textContent,focus:t.element("notation-count-hear").focused};
beats().children[0].listeners.click();
console.log(JSON.stringify({before,asked,said,send,after,gone:line().hidden,asks:line().dataset.asked}));
''', MOVED_BARS)
    assert result["before"] == [False, True, False]
    assert result["asked"] == ["true", False, True, ["1", "2", "3", "4"]]
    # The higher click is on what is counted as 3, so the next 1 is two beats later.
    assert result["send"] == [["PUT", "/api/jobs/ID/score/bar-lines", {"moveBeats": 2}], ["POST", "/api/jobs/ID/draft", {}]]
    assert "Moving the bar lines, so that they start on 1 instead of 3… Listening for chords." in result["said"]
    assert result["said"][-1] == "The bar lines are moved. What do you count at the higher click now?"
    assert result["after"] == {"hidden": False, "status": "The bar lines are moved. Hear the count again to be sure.", "focus": True}
    assert result["gone"] is True


def test_the_question_about_the_count_in_12_8_and_when_it_cannot_be_answered() -> None:
    result = notation_node('''
eighthsPerBeat=3;await t.open();t.element("notation-count-hear").listeners.click();
const places=beats().children.map(button=>button.textContent);
refuse=true;beats().children[1].listeners.click();await rest();
const refused=[said.at(-1),line().hidden,send[0][2]];
moves=[];await t.reload();
console.log(JSON.stringify({places,refused,none:[beats().hidden,t.element("notation-count-right").hidden,t.element("notation-count-wrong").hidden]}));
''', MOVED_BARS)
    assert result["places"] == ["1", "4", "7", "10"]
    assert result["refused"] == ["Something else is running. The score on this page is unchanged.", False, {"moveBeats": 3}]
    assert result["none"] == [True, False, False]  # nothing to move: right, or something else


STALE = """const send=[];let stamp=0,polls=0,old=true,canStart=true,reason="evidence";
details=()=>({available:true,createdAt:`2026-10-16T00:00:0${stamp}Z`,counts:{measures:2},corrections:{revision:3},exportParts:parts,warnings:[],stale:old});
const plain=global.fetch;global.setTimeout=work=>{setImmediate(work);return 0;};
global.fetch=async(url,options)=>{
  if(options?.method){send.push([options.method,url.replace("a".repeat(32),"ID"),options.body?JSON.parse(options.body):null]);polls=2;return new Response("{}");}
  if(url.endsWith("a".repeat(32))){const running=polls>0;if(running&&--polls===0){stamp++;old=false;}
    return new Response(JSON.stringify({title:"Song",score:{status:"completed",createdAt:details().createdAt,staleReason:old?reason:null},draft:{running,canStart,progress:null}}));}
  return plain(url);};
const line=()=>t.element("notation-stale");
"""


def test_a_score_that_is_out_of_date_is_drafted_again_where_it_is_read() -> None:
    result = notation_node('''
await t.open();const before=[line().hidden,t.element("notation-draft").hidden,t.element("notation-stale-text").textContent,t.element("notation-warnings").hidden];
await t.element("notation-draft").listeners.click();
console.log(JSON.stringify({before,send,after:[line().hidden,t.element("notation-status").textContent]}));
''', STALE)
    assert result["before"] == [
        False, False, "Something this score is made from has changed since it was written. It can still be read and played.", True,
    ]  # fmt: skip
    assert result["send"] == [["POST", "/api/jobs/ID/draft", {}]]
    assert result["after"] == [True, "The score is up to date. Corrections were kept where the note is still there."]


LONG = STALE + """let total=2,missed=0,saidAll=[];
const near=global.fetch,base=details;details=()=>({...base(),counts:{measures:stamp?total:2}});
global.fetch=async(url,options)=>{const answer=await near(url,options);if(options?.method)polls=1500;
  if(!options?.method&&url.endsWith("a".repeat(32))&&missed>0){missed--;throw new Error("no answer");}
  saidAll.push(t.element("notation-status").textContent);return answer;};
const until=async done=>{for(let i=0;i<20000&&!done();i++)await new Promise(resolve=>setImmediate(resolve));};
"""


@pytest.mark.parametrize("bars", [1, 3])
def test_a_long_draft_is_waited_for_and_all_its_bars_are_shown(bars) -> None:
    result = notation_node('''
await t.open();const pressed=t.element("notation-draft").listeners.click();
for(let i=0;i<40;i++)await new Promise(resolve=>setImmediate(resolve));
missed=5;const waits=[t.element("notation-draft")["aria-disabled"],t.element("notation-stale-text").textContent,t.element("notation-from").disabled];
t.element("notation-draft").listeners.click();await t.show();const turned=saidAll.length;
await pressed;
console.log(JSON.stringify({waits,send,turned,through:t.element("notation-through").value,status:t.element("notation-status").textContent,
  drawn:t.element("notation-rendered").textContent,after:t.element("notation-draft")["aria-disabled"]}));
''', LONG + f"total={bars};")
    # The page can be read meanwhile, and a second press asks for nothing.
    assert result["waits"] == ["true", "Drafting the song again…", False]
    assert result["send"] == [["POST", "/api/jobs/ID/draft", {}]]
    assert result["status"].startswith("The score is up to date.")
    assert result["through"] == str(bars)
    assert result["drawn"].startswith(f"Full score, {'bar 1' if bars == 1 else f'bars 1 to {bars}'} of {bars}")
    assert result["after"] == "false"


def test_a_draft_that_runs_already_is_followed_when_the_page_opens() -> None:
    result = notation_node('''
polls=40;await t.open();await until(()=>stamp===1&&/up to date/.test(t.element("notation-status").textContent));
console.log(JSON.stringify({send,said:saidAll.includes("This song is being drafted again."),status:t.element("notation-status").textContent,stale:line().hidden}));
''', LONG)
    assert result == {"send": [], "said": True, "status": "The score was drafted again and is up to date.", "stale": True}


def test_the_page_says_when_popex_no_longer_answers() -> None:
    result = notation_node('''
await t.open();missed=0;const near2=global.fetch;global.fetch=async(url,options)=>{const a=await near2(url,options);if(options?.method)missed=1e6;return a;};
await t.element("notation-draft").listeners.click();
console.log(JSON.stringify([t.element("notation-status").textContent,t.element("notation-draft")["aria-disabled"]]));
''', LONG)
    assert result == ["PopEx does not answer. Check that it is still running, then reload this page. The score on this page is unchanged.", "false"]


def test_an_older_score_that_cannot_be_drafted_now_is_only_said_to_be_old() -> None:
    result = notation_node('''
canStart=false;reason="beat-grid";await t.open();
console.log(JSON.stringify([line().hidden,t.element("notation-draft").hidden,t.element("notation-stale-text").textContent]));
''', STALE)
    assert result == [False, True, "This score was written by an older PopEx. It can still be read and played."]


def test_doubtful_notes_are_grey_unless_the_musician_turns_it_off():
    result = notation_node('''
const head=(color,tie)=>({getAttribute:()=>color,parentNode:{children:tie?[{localName:"tie",getAttribute:()=>tie}]:[]}});
global.DOMParser=class{parseFromString(){return {documentElement:{localName:"score-partwise"},querySelector:()=>null,querySelectorAll:()=>[],
  getElementsByTagName:name=>name==="notehead"?[...Array(doubtful?3:0).fill(head("#949494")),...(doubtful?[head("#949494","start"),head("#949494","stop"),head(null)]:[])]:name==="harmony"?[...Array(chords).fill(head("#707070")),head(null)]:[]};}};
const box=t.element("notation-grey"),choice=t.element("notation-grey-choice"),marks=()=>requested.filter(url=>url.includes("doubtful=grey")).length;
box.checked=true;await t.open();
const first={marked:marks(),hidden:choice.hidden,words:t.element("notation-grey-text").textContent};
const downloads=t.element("notation-musicxml").href;
chords=1;await t.open();first.both=t.element("notation-grey-text").textContent;doubtful=0;chords=2;await t.open();first.chordsOnly=[choice.hidden,t.element("notation-grey-text").textContent];
const before=marks();chords=0;doubtful=124;
box.checked=false;box.listeners.change();for(let i=0;i<20;i++)await new Promise(resolve=>setImmediate(resolve));
const off=marks()-before;doubtful=0;box.checked=true;await t.open();
console.log(JSON.stringify({first,downloads,off,none:marks()-before,gone:choice.hidden,stored}));
''', "let doubtful=124,chords=0;const stored={};global.localStorage={getItem:key=>stored[key]??null,setItem:(key,value)=>{stored[key]=value;}};"
         "const plain=global.fetch;global.fetch=async url=>{const answer=await plain(url);if(!url.includes('/score/saved?'))return answer;"
         "const body=await answer.json();body.counts.doubtfulNotes=doubtful;body.counts.doubtfulChords=chords;return new Response(JSON.stringify(body));};")
    assert result["first"] == {
        "marked": 1, "hidden": False, "words": "Doubtful in grey: 4 notes",  # of the part and the bars shown; a tied note counts once
        "both": "Doubtful in grey: 4 notes, 1 chord", "chordsOnly": [False, "Doubtful in grey: 2 chords"],
    }
    assert "doubtful" not in result["downloads"]
    assert result["off"] == 0 and result["stored"] == {"popex-notation-grey": "off"}
    assert result["none"] == 0 and result["gone"] is True


def test_notation_controller_caps_chunked_xml_without_content_length():
    result = notation_node('''
let refused=false;
try{await t.boundedXml(new Response(new Uint8Array(24*1024*1024+1)));}catch(error){refused=error.message.includes("too large");}
console.log(JSON.stringify({refused}));
''')
    assert result["refused"]


def test_only_the_notes_of_the_shown_bars_count_against_the_page():
    # A long song holds more notes than the page can draw at once; its first bars are shown all the same.
    song = """
global.DOMParser=class {parseFromString(){
  const bar=number=>({localName:"measure",children:[],getAttribute:()=>String(number),getElementsByTagName:()=>[],remove(){bars=bars.filter(item=>item!==this);}});
  let bars=[bar(1),bar(2),bar(3)];const part={get children(){return bars;}};
  return {documentElement:{localName:"score-partwise"},querySelector:()=>null,querySelectorAll:tag=>tag==="note"?Array(bars.length*NOTES):[],getElementsByTagName:tag=>tag==="part"?[part]:[]};}};
await t.render({preventDefault(){}});
console.log(JSON.stringify({message:t.element("notation-status").textContent,rendererCalls}));
"""
    assert notation_node(song.replace("NOTES", "9000"))["rendererCalls"] == 1
    refused = notation_node(song.replace("NOTES", "11000"))
    assert refused["rendererCalls"] == 0 and "Choose fewer bars or one part" in refused["message"]


def test_local_notation_script_syntax():
    subprocess.run(["node", "--check", str(ROOT / "app/static/score-notation.js")], check=True, capture_output=True)


def test_notation_render_restores_keyboard_focus_after_busy_state():
    result = notation_node('''
document.activeElement=t.element("notation-render");
await t.render({preventDefault(){}});
console.log(JSON.stringify({focused:t.element("notation-render").focused,disabled:t.element("notation-render").disabled}));
''')
    assert result == {"focused": True, "disabled": False}


def test_notation_size_is_applied_after_the_document_loads():
    # The renderer resets its zoom on load; a size set before load was ignored.
    result = notation_node('''
t.element("notation-zoom").value="1.5";
await t.render({preventDefault(){}});
console.log(JSON.stringify({zoom:renderers[0].renderedZoom}));
''')
    assert result["zoom"] == 1.5


def test_a_full_score_starts_small_and_a_chosen_size_stays():
    storage = """
const kept={};global.localStorage={getItem:key=>kept[key]??null,setItem:(key,value)=>{kept[key]=value;}};
parts=[{id:"bass",name:"Bass"},{id:"drums",name:"Drums"}];
"""
    result = notation_node(
        """
const drawn=()=>renderers[renderers.length-1].renderedZoom,seen=[];
const change=id=>t.element(id).listeners.change();
const choose=async value=>{t.element("notation-part").value=value;await change("notation-part");seen.push(drawn());};
const size=async value=>{t.element("notation-zoom").value=value;await change("notation-zoom");seen.push(drawn());};
await t.open();seen.push(drawn());
await choose("bass");await size("1.5");await choose("");await choose("drums");
await choose("");await size("2");await choose("bass");await choose("");
kept["popex-notation-size-full"]="nonsense";await choose("bass");await choose("");
console.log(JSON.stringify({seen,kept}));
""",
        storage,
    )
    assert result["seen"] == [0.7, 1, 1.5, 0.7, 1.5, 0.7, 2, 1.5, 2, 1.5, 0.7]
    assert result["kept"]["popex-notation-size"] == "1.5"


def test_a_score_of_one_part_starts_in_the_normal_size():
    result = notation_node('await t.open();console.log(JSON.stringify({zoom:renderers[0].renderedZoom}));')
    assert result == {"zoom": 1}


def test_print_lays_out_the_shown_bars_on_pages_and_opens_the_print_dialog():
    result = notation_node('''
const before={disabled:t.element("notation-print").disabled};
await t.printScore();
const beforeRender={printed,renderers:renderers.length};
await t.render({preventDefault(){}});
const afterRender=t.element("notation-print").disabled;
t.element("notation-paper-size").value="a4";
await t.printScore();
const a4=renderers[1];
t.element("notation-paper-size").value="letter";
await t.printScore();
const letter=renderers[2];
failRender=true;
await t.printScore();
console.log(JSON.stringify({beforeRender,afterRender,printed,a4:{format:a4.options.pageFormat,zoom:a4.renderedZoom,title:a4.options.drawTitle},
  letter:letter.options.pageFormat,message:t.element("notation-status").textContent,
  pagesLeft:t.element("notation-print-pages").children.length}));
''')
    assert result["beforeRender"] == {"printed": 0, "renderers": 0}  # nothing to print yet
    assert result["afterRender"] is False
    assert result["a4"] == {"format": "190x274", "zoom": 0.6, "title": False}  # the paper within its margins
    assert result["letter"] == "196x256"
    assert result["printed"] == 2  # the failed layout does not open the dialog
    assert "could not be laid out on pages" in result["message"]
    assert result["pagesLeft"] == 0


@pytest.mark.parametrize(("vendor", "a4", "letter"), [
    ("Apple Computer, Inc.", "190x264", "196x247"), ("Google Inc.", "190x274", "196x256"), ("", "190x274", "196x256"),
])
def test_pages_are_lower_where_the_browser_scales_them_to_the_width(vendor, a4, letter):
    result = notation_node('''
await t.render({preventDefault(){}});
const formats=[];
for(const size of ["a4","letter"]){t.element("notation-paper-size").value=size;await t.printScore();formats.push(renderers.at(-1).options.pageFormat);}
console.log(JSON.stringify(formats));
''', 'Object.defineProperty(globalThis,"navigator",{value:{vendor:%s,language:"en-GB"},configurable:true});' % json.dumps(vendor))
    assert result == [a4, letter]
    # WebKit grows a sheet to the width that a printer's margins of 6.35 mm leave, and those leave less height too.
    if vendor.startswith("Apple"):
        for (width, height), paper in (((210, 297), a4), ((215.9, 279.4), letter)):
            sheet_width, sheet_height = map(int, paper.split("x"))
            assert sheet_height * (width - 12.7) / sheet_width < height - 6.35 - 14.2


def test_every_part_is_printed_on_sheets_of_its_own():
    result = notation_node('''
parts=[{id:"bass",name:"Bass with TAB"},{id:"drums",name:"Drum kit"}];
await t.reload();
await t.printEveryPart();const early={printed,sheets:t.element("notation-print-pages").children.length};
await t.render({preventDefault(){}});
t.element("notation-paper-size").value="a4";
const button=t.element("notation-print-parts"),before=requested.length;
button.focus();
await t.printEveryPart();
const sheets=t.element("notation-print-pages").children.map(sheet=>({name:sheet.className,title:sheet.children[0].textContent,line:sheet.children[1].textContent}));
const good={sheets,printed,asked:requested.slice(before).map(url=>new URL(url,"http://local").searchParams.get("part")),names:renderers.slice(-2).map(item=>item.options.drawPartNames),
  message:t.element("notation-status").textContent,ready:!button.disabled&&!t.element("notation-print").disabled,focused:document.activeElement===button,hidden:button.hidden};
t.element("notation-from").value="2";await t.render({preventDefault(){}});await t.printEveryPart();
const range=t.element("notation-print-pages").children[0].children[1].textContent;
forceRevision=9;await t.printEveryPart();
const changed={printed,sheets:t.element("notation-print-pages").children.length,message:t.element("notation-status").textContent,ready:!button.disabled};
forceRevision=null;parts=[{id:"drums",name:"Drum kit"}];await t.reload();
console.log(JSON.stringify({early,good,range,changed,one:button.hidden}));
''')
    assert result["early"] == {"printed": 0, "sheets": 0}  # nothing to print yet
    good = result["good"]
    assert [sheet["line"] for sheet in good["sheets"]] == ["Bass with TAB (draft)", "Drum kit (draft)"]
    assert {sheet["name"] for sheet in good["sheets"]} == {"notation-print-part"}
    assert all(sheet["title"].startswith("<img") for sheet in good["sheets"])  # as text, under the title of the song
    assert good["asked"] == ["bass", "drums"] and good["names"] == [False, False] and good["printed"] == 1
    assert good["message"].startswith("2 parts on 2 printable pages ready.")
    assert good["ready"] and good["focused"] and not good["hidden"]
    assert result["range"] == "Bass with TAB (draft), bar 2 of 2"
    # A score that changed in between is not printed half old, half new.
    assert result["changed"]["printed"] == 2 and result["changed"]["sheets"] == 0 and result["changed"]["ready"]
    assert "could not be laid out" in result["changed"]["message"]
    assert result["one"] is True  # a single part needs no second button


def test_a_sheet_for_each_player_starts_on_a_page_of_its_own():
    css = (ROOT / "app/static/score-notation.css").read_text(encoding="utf-8")
    paper = css[css.index("@media print") :]
    assert ".notation-print-part + .notation-print-part { break-before: page; }" in paper
    # Every sheet has a heading of its own, and no control of the screen is printed.
    assert "body.print-pages .notation-title, body.print-pages .notation-caption, #notation-grey-choice, #notation-strings, #notation-count, #notation-stale { display: none; }" in paper


def test_the_browser_prints_the_same_pages_as_the_button():
    result = notation_node('''
const page=t.element("notation-print-pages"),classes=new Set();document.body={classList:{add:name=>classes.add(name),remove:name=>classes.delete(name)}};
const tell=kind=>(heard[kind]||[]).forEach(handler=>handler({type:kind}));
const lines=()=>({sheets:page.children.map(sheet=>sheet.children[1].textContent),laid:rendererCalls,pages:classes.has("print-pages"),size:t.element("notation-page-size").textContent});
const ctrlP=()=>{tell("keydown");tell("beforeprint");return lines();};
parts=[{id:"bass",name:"Bass with TAB"},{id:"drums",name:"Drum kit"}];await t.reload();tell("beforeprint");const early=page.children.length;
await t.render({preventDefault(){}});
t.element("notation-paper-size").value="a4";const first=ctrlP(),again=ctrlP();
t.element("notation-paper-size").value="letter";const letter=ctrlP();
t.element("notation-part").value="drums";await t.render({preventDefault(){}});const after=lines(),part=ctrlP();
await t.printEveryPart();tell("beforeprint");tell("beforeprint");const every=lines(),then=ctrlP();
t.element("notation-paper-size").value="a4";failRender=true;const failed=ctrlP();
console.log(JSON.stringify({early,first,again,letter,after,part,every,then,failed,printed}));
''', "const heard={};global.addEventListener=(kind,handler)=>{(heard[kind]||=[]).push(handler);};")
    assert result["early"] == 0  # nothing to print yet
    assert result["first"]["sheets"] == ["Full score (draft)"] and result["first"]["pages"]
    assert result["first"]["size"].startswith("@page { size: A4 ")
    assert result["again"] == result["first"]  # the same music on the same paper is not laid out twice
    assert result["letter"]["size"].startswith("@page { size: letter ") and result["letter"]["laid"] == result["first"]["laid"] + 1
    assert result["after"]["sheets"] == [] and not result["after"]["pages"]  # another part is shown: those pages are gone
    assert result["part"]["sheets"] == ["Drum kit (draft)"]
    # The browser may ask again while its dialog is open; what the button laid out stays until the musician does something else.
    assert result["every"]["sheets"] == ["Bass with TAB (draft)", "Drum kit (draft)"]
    assert result["then"]["sheets"] == ["Drum kit (draft)"]
    assert result["failed"]["sheets"] == [] and not result["failed"]["pages"]  # then the music is printed as shown
    assert result["printed"] == 1


def test_the_sheet_says_what_the_downloads_say():
    result = notation_node('''
const plain=details,seen=()=>({heading:t.element("recording-title").textContent,tab:document.title,facts:t.element("recording-identity").textContent.split(" · ")});
const old=seen();
const as=async name=>{details=()=>({...plain(),name});await t.reload();await t.render({preventDefault(){}});await t.printScore();
  const sheet=t.element("notation-print-pages").children[0];return {...seen(),title:sheet.children[0].textContent,line:sheet.children[1].textContent};};
const filed=await as({title:"Midnight Train (Live)",by:"Night Owls"}),own=await as({title:"Quiet Harbour",by:null}),long=await as({title:"X",by:"y".repeat(150)});
global.kindOfVersion="radio_edit";const radio=await as({title:"X",by:null});
console.log(JSON.stringify({old,filed,own,long,radio}));
''')
    assert result["old"]["heading"].startswith("<img") and result["old"]["facts"][0] == "Live"  # a server that sends no name
    filed = result["filed"]
    assert filed["heading"] == filed["title"] == "Midnight Train (Live)" and filed["tab"].startswith("Midnight Train (Live) · ")
    assert filed["facts"][0] == "Night Owls" and "live" not in map(str.lower, filed["facts"])  # the label stands in the name
    assert result["radio"]["facts"][:2] == ["Live", "radio edit"]
    assert filed["line"] == "Night Owls · Full score (draft)"
    assert result["own"]["line"] == "Full score (draft)" and result["own"]["facts"][0] == "Live"
    assert result["long"]["line"] == "y" * 79 + "… · Full score (draft)"


def test_chord_symbols_have_flats_and_sharps_of_printed_music():
    result = notation_node('''
const texts=["Bb7#5","(F#m)","Ebadd9","C7b9","Ab/Gb","Dadd99","N.C.","Swing","Capo 2, chord shapes in brackets","Guitar: Capo 3","(Bbm7b5)"];
const words=texts.map(textContent=>({textContent}));
global.DOMParser=class {parseFromString(){return {documentElement:{localName:"score-partwise"},querySelector:()=>null,querySelectorAll:selector=>selector==="words"?words:[]};}};
await t.render({preventDefault(){}});
console.log(JSON.stringify({words:words.map(item=>item.textContent),rules:renderers.at(-1).EngravingRules.told}));
''', """
const Plain=global.opensheetmusicdisplay.OpenSheetMusicDisplay;
global.opensheetmusicdisplay={ChordSymbolEnum:{majorsixth:11},OpenSheetMusicDisplay:class extends Plain{constructor(...all){super(...all);const told=[];
  Object.assign(this.EngravingRules,{told,ChordAccidentalTexts:"texts",ChordSymbolLabelTexts:"labels",resetChordAccidentalTexts:(...a)=>told.push(["signs",...a]),resetChordSymbolLabelTexts:(...a)=>told.push(["labels",...a]),setChordSymbolLabelText:(...a)=>told.push(["label",...a])});}}};
""")
    assert result["words"] == [
        "B♭7♯5", "(F♯m)", "E♭add9", "C7♭9", "A♭/G♭", "Dadd99", "N.C.", "Swing", "Capo 2, chord shapes in brackets",
        "Guitar: Capo 3", "(B♭m7♭5)",
    ]
    # The names of the kinds are made from the signs, so they come second; the renderer calls a sixth maj6.
    assert result["rules"] == [["signs", "texts", True], ["labels", "labels"], ["label", 11, "6"]]


def test_a_song_in_a_mode_keeps_its_key_signature():
    """The renderer draws none for Dorian, Mixolydian and the like, and the sheet then has wrong notes (Cycle 320)."""
    result = notation_node('''
const kept=[];
for(const name of ["dorian","mixolydian","none","major","minor"]){const mode={textContent:name,removed:false,remove(){this.removed=true;}};
  global.DOMParser=class {parseFromString(){return {documentElement:{localName:"score-partwise"},querySelector:()=>null,querySelectorAll:selector=>selector==="key > mode"?[mode]:[]};}};
  await t.render({preventDefault(){}});kept.push([name,!mode.removed]);}
console.log(JSON.stringify(kept));
''')
    assert result == [["dorian", False], ["mixolydian", False], ["none", False], ["major", True], ["minor", True]]
    renderer = (ROOT / "app/static/vendor/osmd-2.2.1/opensheetmusicdisplay.min.js").read_text(encoding="utf-8")
    drawn = renderer[renderer.index("static keySignature("):][:260]
    assert "KeyEnum.none:e=" in drawn and 'default:e="C"' in drawn  # a new version of the renderer: look at this again


def test_music_printed_as_shown_fits_the_paper():
    css = (ROOT / "app/static/score-notation.css").read_text(encoding="utf-8")
    paper = css[css.index("@media print") :]
    assert "#notation-paper svg { max-width: 100%; height: auto; padding-top: 18mm; }" in paper
    assert "body:not(.print-pages) :is(.notation-title, .notation-caption) { position: absolute;" in paper


def test_print_is_smaller_only_where_that_saves_pages():
    result = notation_node('''
const sizes=table=>{const asked=[];const best=t.printSize(zoom=>{asked.push(zoom);return table[zoom];});return {...best,asked:asked.length};};
console.log(JSON.stringify({
  one:sizes({0.6:1,0.56:1,0.52:1,0.48:1}),oneLineTooMany:sizes({0.6:2,0.56:1,0.52:1,0.48:1}),
  long:sizes({0.6:12,0.56:12,0.52:11,0.48:10}),half:sizes({0.6:5,0.56:5,0.52:4,0.48:3}),worse:sizes({0.6:3,0.56:0,0.52:3,0.48:3})}));
''')
    assert result["one"] == {"zoom": 0.6, "pages": 1, "asked": 1}
    assert result["oneLineTooMany"] == {"zoom": 0.56, "pages": 1, "asked": 2}
    assert result["long"]["zoom"] == 0.6 and result["long"]["pages"] == 12  # a page of twelve is not worth a fifth of the size
    assert result["half"]["zoom"] == 0.48 and result["half"]["pages"] == 3
    assert result["worse"]["zoom"] == 0.6 and result["worse"]["pages"] == 3


def test_every_page_of_a_sheet_is_numbered():
    result = notation_node('''
await t.render({preventDefault(){}});
const Plain=global.opensheetmusicdisplay.OpenSheetMusicDisplay;let pages=3;
global.opensheetmusicdisplay.OpenSheetMusicDisplay=class extends Plain{render(){super.render();const svgs=[];for(let i=0;i<pages;i++){const svg=new Element("svg"),box=new Element("div");box.append(svg);svg.parentElement=box;svgs.push(box);}this.stage.replaceChildren(...svgs);}};
const feet=()=>{const found=[];const walk=node=>{for(const item of node.children){if(item.className==="notation-print-foot")found.push(item.textContent);walk(item);}};walk(t.element("notation-print-pages"));return found;};
t.element("recording-title").textContent="Song";
await t.printScore();const three=feet(),message=t.element("notation-status").textContent;
pages=1;await t.printScore();
console.log(JSON.stringify({three,message,one:feet(),rules:renderers.at(-1).EngravingRules}));
''')
    assert result["three"] == [f"Song, Full score, page {number} of 3" for number in (1, 2, 3)] and result["message"].startswith("3 printable pages")
    assert result["one"] == []
    # Room for the heading on the first page: 18 mm in the units of the renderer.
    assert result["rules"]["RenderTitle"] is True and round(result["rules"]["TitleTopDistance"], 1) == 11.3


def test_printed_drums_keep_their_heads():
    result = notation_node('''
let heads=[];
const head=(shape,color)=>({shape,getAttribute:name=>name==="color"?color:null,remove(){heads=heads.filter(item=>item!==this);}});
global.DOMParser=class {parseFromString(){return {documentElement:{localName:"score-partwise"},querySelector:()=>null,querySelectorAll:()=>[],
  getElementsByTagName:tag=>tag==="notehead"?heads:[]};}};
heads=[head("normal","#8a8a8a"),head("x",null),head("triangle",null)];
await t.render({preventDefault(){}});
console.log(JSON.stringify({left:heads.map(item=>item.shape)}));
''')
    assert result["left"] == ["x", "triangle"]  # grey is for the screen, the shape is the instrument


def test_printing_is_found_above_the_music():
    page = (ROOT / "app/templates/score-notation.html").read_text(encoding="utf-8")
    assert page.index('href="#notation-keep-title"') < page.index('id="notation-scroll"') < page.index('id="notation-keep-title"')


def test_the_tempo_mark_moves_beside_a_section_mark_on_the_first_bar():
    # The renderer draws both marks at the same spot unless the tempo mark is shifted.
    result = notation_node('''
const marks=new Set(["rehearsal","metronome"]);
const measure={getElementsByTagName:tag=>marks.has(tag)?[{}]:[]};
global.DOMParser=class {parseFromString(){return {documentElement:{localName:"score-partwise"},querySelector:()=>null,querySelectorAll:()=>[],
  getElementsByTagName:tag=>tag==="measure"?[measure]:[]};}};
await t.render({preventDefault(){}});
await t.printScore();
marks.delete("rehearsal");
await t.render({preventDefault(){}});
console.log(JSON.stringify({both:renderers[0].EngravingRules.MetronomeMarkXShift,printed:renderers[1].EngravingRules.MetronomeMarkXShift,
  tempoOnly:renderers[2].EngravingRules.MetronomeMarkXShift}));
''')
    assert result == {"both": 3, "printed": 3, "tempoOnly": -6}


def test_doubtful_chords_get_their_grey_and_a_question_mark():
    result = notation_node('''
const xml=colours=>({getElementsByTagName:()=>colours.map(colour=>({getAttribute:()=>colour}))});
const drawn=names=>{const chords=names.map(name=>({GraphicalLabel:{Label:{text:name,colorDefault:"#000000"},measured:0,setLabelPositionAndShapeBorders(){this.measured++}}}));
  return {chords,GraphicSheet:{MeasureList:[[{staffEntries:[{graphicalChordContainers:chords.slice(0,1)},{}]},undefined],[{staffEntries:[{graphicalChordContainers:chords.slice(1)}]}]]}}};
const seen=page=>page.chords.map(({GraphicalLabel:l})=>[l.Label.text,l.Label.colorDefault,l.measured]);
const two=drawn(["C","Am"]);t.greyChords(two,xml([null,"#707070"]));
const other=drawn(["C","Am"]);t.greyChords(other,xml(["#707070"]));
t.greyChords({},xml([null]));
console.log(JSON.stringify({two:seen(two),other:seen(other)}));
''')
    assert result["two"] == [["C", "#000000", 0], ["Am?", "#707070", 1]]
    # Where the renderer left a chord out, none is marked rather than a wrong one.
    assert result["other"] == [["C", "#000000", 0], ["Am", "#000000", 0]]


def test_ghost_notes_get_parentheses_in_the_drawing():
    result = notation_node('''
const head=written=>({written,getAttribute(name){return this.written[name]??null},setAttribute(name,value){this.written[name]=value}});
const heads=[head({parentheses:"yes"}),head({color:"#707070"}),head({})];t.nameGhosts({getElementsByTagName:()=>heads});
const drawn=[],made=()=>({set:{},setAttribute(name,value){this.set[name]=value}});
const path={getBBox:()=>({x:10,y:20,width:12,height:10}),ownerDocument:{createElementNS:made},parentNode:{append:item=>drawn.push(item.set)}};
let asked="";t.drawGhosts({querySelectorAll:selector=>{asked=selector;return[path]}});
console.log(JSON.stringify({heads:heads.map(item=>item.written.color??null),asked,drawn}));
''')
    assert result["heads"] == ["#000001", "#707070", None] and "#000001" in result["asked"]
    # One arc before the head and one after it.
    assert result["drawn"][0]["d"] == "M8.5 18.5Q4.5 25 8.5 31.5M23.5 18.5Q27.5 25 23.5 31.5"


def test_notation_page_offers_printing_with_a_paper_size():
    html = (ROOT / "app/templates/score-notation.html").read_text(encoding="utf-8")
    assert '<button id="notation-print" type="button" disabled>Print or save as PDF</button>' in html
    assert '<option value="a4">A4</option><option value="letter">US Letter</option>' in html
    css = (ROOT / "app/static/score-notation.css").read_text(encoding="utf-8")
    assert "body.print-pages #notation-scroll { display: none; }" in css
    assert ".notation-print-stage > div { position: relative; break-after: page; break-inside: avoid; }" in css


def test_printing_sets_the_page_size_to_the_chosen_paper():
    result = notation_node('''
await t.render({preventDefault(){}});
t.element("notation-paper-size").value="letter";
await t.printScore();
const letter=t.element("notation-page-size").textContent;
t.element("notation-paper-size").value="a4";
await t.printScore();
console.log(JSON.stringify({letter,a4:t.element("notation-page-size").textContent,printed}));
''')
    assert result["letter"] == "@page { size: letter portrait; margin: 10mm; }"
    assert result["a4"] == "@page { size: A4 portrait; margin: 10mm; }"
    assert result["printed"] == 2


def test_the_page_opens_with_the_music_and_acts_at_once():
    result = notation_node('''
await t.open();
const first={calls:rendererCalls,caption:t.element("notation-rendered").textContent,done:t.element("notation-status").dataset.done,
  names:renderers[0].options.drawPartNames,note:t.element("recording-identity").textContent,heading:t.element("recording-title").textContent};
t.element("notation-part").value="drums";
await t.element("notation-part").listeners.change();
const part={calls:rendererCalls,caption:t.element("notation-rendered").textContent,names:renderers[1].options.drawPartNames};
t.element("notation-zoom").value="1.5";await t.element("notation-zoom").listeners.change();
t.element("notation-view").value="original";await t.element("notation-view").listeners.change();
console.log(JSON.stringify({first,part,zoom:renderers[2].renderedZoom,view:requested[requested.length-1],calls:rendererCalls,caption:t.element("notation-rendered").textContent}));
''')
    assert result["first"]["calls"] == 1 and result["first"]["caption"] == "Full score, bars 1 to 2 of 2"
    assert result["first"]["done"] == "true" and result["first"]["names"] is True
    assert result["first"]["heading"].startswith("<img") and "aaaa" not in result["first"]["note"]  # no identifiers
    assert result["part"] == {"calls": 2, "caption": "Drums, bars 1 to 2 of 2", "names": False}
    assert result["zoom"] == 1.5 and "view=original" in result["view"] and result["calls"] == 4
    assert result["caption"].endswith("without corrections")


def test_the_page_says_what_the_score_is_in_a_musicians_words():
    result = notation_node('''
const base=details;
const saved={...base(),timing:{tempoBpm:120,beatsPerMeasure:3,compound:true},tonality:{primaryCandidate:{displayName:"Eb Dorian"}},
  sections:{explanation:"Letters.",sections:[{label:"A",startMeasure:0,endMeasure:1},{label:"B",startMeasure:1,endMeasure:2,name:"Chorus"}]}};
const inner=global.fetch;
global.fetch=async url=>url.includes("/score/saved?")?new Response(JSON.stringify(saved)):inner(url);
await t.open();
const chips=t.element("notation-section-list").children.map(item=>item.children[0]);
const labels=chips.map(chip=>chip.textContent),pressed=chips.map(chip=>chip["aria-pressed"]);
await chips[2].listeners.click();
for(let i=0;i<8;i++)await new Promise(resolve=>setImmediate(resolve));
const after=t.element("notation-section-list").children.map(item=>item.children[0]["aria-pressed"]);
console.log(JSON.stringify({facts:t.element("recording-identity").textContent,labels,pressed,after,caption:t.element("notation-rendered").textContent}));
''')
    assert "E♭ Dorian · 80 BPM · 6/8 · 2 bars · drafted" in result["facts"] and "T00:00" not in result["facts"]
    assert result["labels"] == ["All", "A · bar 1", "Chorus (B) · bar 2"]
    assert result["pressed"] == ["true", "false", "false"] and result["after"] == ["false", "false", "true"]
    assert result["caption"] == "Full score, bar 2 of 2"


def test_an_unclear_home_note_shows_the_signature_and_a_change_its_bar():
    result = notation_node('''
const saved={...details(),tonality:{primaryCandidate:{displayName:"D# Phrygian",confidence:.44},keySignature:{fifths:5,mode:"none"},
  keyChanges:[{startMeasure:1,keySignature:{fifths:0,mode:"none"},displayName:null}]}};
const inner=global.fetch;
global.fetch=async url=>url.includes("/score/saved?")?new Response(JSON.stringify(saved)):inner(url);
await t.open();
console.log(JSON.stringify({facts:t.element("recording-identity").textContent}));
''')
    assert "5 sharps, new key in bar 2 · " in result["facts"] and "Phrygian" not in result["facts"]


def test_a_score_that_cannot_be_reached_is_said_plainly():
    result = notation_node('''
await t.open();
global.fetch=async()=>{throw new TypeError("Failed to fetch");};
await t.show();
console.log(JSON.stringify({message:t.element("notation-status").textContent,done:t.element("notation-status").dataset.done,error:t.element("notation-status").dataset.error,kept:!!t.element("notation-paper").children[0].querySelector("svg")}));
''')
    assert "PopEx did not answer" in result["message"] and "Failed to fetch" not in result["message"]
    assert (result["done"], result["error"], result["kept"]) == ("false", "true", True)


def test_the_notation_page_shares_the_apps_look_and_keeps_playback_in_reach():
    html = (ROOT / "app/templates/score-notation.html").read_text(encoding="utf-8")
    css = (ROOT / "app/static/score-notation.css").read_text(encoding="utf-8")
    assert html.index("/static/theme.js") < html.index("/static/styles.css") < html.index("/static/score-notation.css")
    assert html.index('id="notation-paper"') < html.index('class="notation-player"') < html.index('id="notation-print"')
    player = css[css.index(".notation-player {") :]
    assert "position: sticky; bottom: 0" in player[: player.index("}")]
    assert "prefers-color-scheme" not in css  # colours come from the shared theme


def test_the_page_follows_the_bar_that_plays_until_the_musician_scrolls():
    result = notation_node('''
const bar=(top,height=300)=>({getBoundingClientRect:()=>({top,height,bottom:top+height})});
const tell=async item=>{follower(item);await new Promise(resolve=>setTimeout(resolve,90));};
await t.open();
await tell(bar(200));const inView=scrolls.length;
await tell(bar(700));const below=scrolls[0];
await tell(bar(-120));const above=scrolls[1];
await tell(bar(20,2000));const tall=scrolls.length;
globalThis.calm=true;await tell(bar(700));const calm=scrolls[2];
const audio=t.element("notation-audio"),follow=t.element("notation-follow");
audio.paused=false;windowListeners.keydown({type:"keydown",key:"a"});const typing=follow.checked;
windowListeners.wheel({type:"wheel"});const scrolled=follow.checked;
await tell(bar(900));const quiet=scrolls.length;
audio.listeners.play();const nextPlay=follow.checked;
follow.checked=false;follow.listeners.change();audio.listeners.play();
const off=follow.checked;follow.offsetParent=null;audio.listeners.play();
console.log(JSON.stringify({inView,below,above,tall,calm,typing,scrolled,quiet,nextPlay,off,phone:follow.checked,stored}));
''', '''
const scrolls=[],windowListeners={},stored={};let follower=null;
global.scrollBy=options=>scrolls.push(options);
global.addEventListener=(kind,handler)=>{windowListeners[kind]=handler;};
global.matchMedia=query=>({matches:query.includes("reduced-motion")&&globalThis.calm===true});
global.localStorage={getItem:key=>stored[key]??null,setItem:(key,value)=>{stored[key]=value;}};
global.document.querySelector=selector=>selector===".notation-player"?{getBoundingClientRect:()=>({top:800})}:null;
global.PopexNotationAudio={Review:class{setScore(){}stop(){}},measureCue:(renderer,offset,shown)=>{follower=shown;return()=>{};}};
''')
    assert result["inView"] == 0 and result["below"] == {"top": 680, "behavior": "smooth"}
    assert result["above"] == {"top": -140, "behavior": "smooth"}
    assert result["tall"] == 2  # a line taller than the window already starts at its top
    assert result["calm"] == {"top": 680, "behavior": "instant"}  # less motion was asked for
    assert result["typing"] is True and result["scrolled"] is False and result["quiet"] == 3
    assert result["nextPlay"] is True and result["off"] is False
    assert result["phone"] is True  # where the choice is not offered, the page always follows
    assert result["stored"] == {"popex-notation-follow": "off"}


def test_a_phone_offers_repeat_on_two_lines_of_controls():
    css = (ROOT / "app/static/score-notation.css").read_text(encoding="utf-8")
    phone = css[css.index("@media (max-width: 760px) {") : css.index("@media (forced-colors")]
    hidden = next(line for line in phone.splitlines() if "#notation-play-from" in line and "display: none" in line)
    assert ".notation-follow" in hidden and ".notation-repeat" not in hidden
    assert ".notation-player fieldset::before" in phone  # the second line starts at the same place on every phone
    assert ".on-the-stand #notation-audio-position { display: none; }" in phone  # leaving full screen takes its place


def test_a_tablet_folds_the_choices_and_unfolds_them_when_it_is_turned():
    result = notation_node(
        """
const seen=[element("notation-choices").open];narrow.matches=false;narrow.turned();seen.push(element("notation-choices").open);
narrow.matches=true;narrow.turned();seen.push(element("notation-choices").open);
console.log(JSON.stringify({seen,zoom:element("notation-zoom").value}));
""",
        """
const narrow={matches:true,addEventListener(kind,handler){if(kind==="change")this.turned=handler;}};
global.matchMedia=query=>query.includes("1179px")?narrow:{matches:false};
""",
    )
    assert result["seen"] == [False, True, False]
    assert result["zoom"] == "1"  # only a phone starts with small notes
    # The script and the styles agree on where the choices fold, or nothing would open them.
    css = (ROOT / "app/static/score-notation.css").read_text(encoding="utf-8")
    folded = css[css.index("@media (max-width: 1179px) {") :]
    assert "#notation-choices > summary { display: list-item;" in folded[: folded.index("\n}")]


def test_a_turned_phone_gets_the_bars_laid_out_again_and_the_music_goes_on():
    result = notation_node('''
const paper=t.element("notation-paper");paper.clientWidth=356;await t.show();
const drawn=renderers.at(-1),calls=rendererCalls,loads=requested.length;let laidOut=0;drawn.render=()=>{laidOut++;};drawn.setOptions=options=>{Object.assign(drawn.options,options);};
const settle=()=>new Promise(resolve=>setTimeout(resolve,260));
turned();await settle();const same=laidOut;
paper.clientWidth=802;turned();turned();await settle();
console.log(JSON.stringify({same,laidOut,named:drawn.options.drawPartNames,fresh:rendererCalls-calls,loads:requested.length-loads,redrawn}));
''', audio_setup='''
let turned=null,redrawn=0;global.addEventListener=(kind,handler)=>{if(kind==="resize")turned=handler;};
global.PopexNotationAudio={Review:class{setScore(){}redrawn(){redrawn++;}},measureCue:()=>()=>{}};
''')
    assert result["same"] == 0  # the same width, as when only the address bar moves
    assert result["laidOut"] == 1 and result["named"] is True
    assert result["fresh"] == 0 and result["loads"] == 0 and result["redrawn"] == 1


def test_the_playing_bar_is_marked_again_in_a_new_drawing():
    script = '''
const nodes=new Map(),make=()=>({listeners:{},value:"",dataset:{},addEventListener(){},replaceChildren(){},add(){},removeAttribute(){},load(){},pause(){this.paused=true;},paused:true,currentTime:0});
const get=id=>{if(!nodes.has(id))nodes.set(id,make());return nodes.get(id);};global.document={getElementById:get};global.Option=class{};
require(%s);
const review=new globalThis.PopexNotationAudio.Review(get),id="a".repeat(32),first=[],second=[];
review.setScore({jobId:id,sourceUrl:`/api/jobs/${id}/files/analysis.wav`,start:1,end:2,measures:[0,1].map(index=>({measureIndex:index,startSeconds:index*2,endSeconds:index*2+2}))},(bar,playing)=>first.push([bar,playing]));
const audio=get("notation-audio");audio.paused=false;audio.currentTime=2.5;review.updateCue();const seen=first.length;
review.redrawn((bar,playing)=>second.push([bar,playing]));
console.log(JSON.stringify({second,more:first.length-seen,paused:audio.paused,time:audio.currentTime}));
''' % json.dumps(str(ROOT / "app/static/score-notation-audio.js"))
    result = json.loads(subprocess.run(["node", "-"], input=script, check=True, capture_output=True, text=True, encoding="utf-8").stdout)
    assert result == {"second": [[1, True]], "more": 0, "paused": False, "time": 2.5}


def test_a_long_rest_is_cut_where_a_section_starts():
    # Eight silent bars from bar 2 that the renderer joined into one rest, with a section mark in the fifth of them.
    result = notation_node('''
let updates=0;
const rest=number=>({isReducedToMultiRest:true,multipleRestMeasureNumber:number,multipleRestMeasures:number===1?8:undefined});
const Mock=opensheetmusicdisplay.OpenSheetMusicDisplay;
let section=5;
Mock.prototype.load=async function(){const bars=[{rehearsalExpression:{}},...[1,2,3,4,5,6,7,8].map(rest),{}];if(section)bars[section].rehearsalExpression={};this.Sheet={SourceMeasures:bars};};
Mock.prototype.updateGraphic=()=>{updates++;};
await t.render({preventDefault(){}});await t.printScore();
const lengths=renderers.map(item=>item.Sheet.SourceMeasures.map(bar=>bar.multipleRestMeasures??0)),joined=renderers[0].EngravingRules.AutoGenerateMultipleRestMeasuresFromRestMeasures,cut=updates;
section=1;renderers.length=0;
await t.render({preventDefault(){}});
console.log(JSON.stringify({lengths,joined,cut,plain:renderers[0].Sheet.SourceMeasures.map(bar=>bar.multipleRestMeasures??0),updates}));
''')
    assert result["lengths"] == [[0, 4, 0, 0, 0, 4, 0, 0, 0, 0]] * 2  # on the screen and on paper
    assert result["joined"] is False and result["cut"] == 2
    assert result["plain"] == [0, 8, 0, 0, 0, 0, 0, 0, 0, 0] and result["updates"] == 2
