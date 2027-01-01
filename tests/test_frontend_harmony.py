from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
APP_JS = ROOT / "app" / "static" / "app.js"


def _run_node(body: str) -> dict:
    app_path = json.dumps(str(APP_JS))
    script = f"""
const fs = require("fs");
const listeners = new Map();
const elements = new Map();
function element(selector) {{
  if (!elements.has(selector)) {{
    elements.set(selector, {{
      selector,
      value: "",
      files: [],
      disabled: false,
      focused: false,
      textContent: "",
      innerHTML: "",
      dataset: {{}},
      attributes: {{}},
      classList: {{add() {{}}, remove() {{}}, toggle() {{}}}},
      addEventListener(type, handler) {{listeners.set(`${{selector}}:${{type}}`, handler);}},
      setAttribute(name, value) {{this.attributes[name] = String(value);}},
      getAttribute(name) {{return this.attributes[name] ?? null;}},
      reportValidity() {{return true;}},
      focus() {{this.focused = true;}},
      scrollIntoView() {{}},
    }});
  }}
  return elements.get(selector);
}}
global.document = {{querySelector: element}};
global.window = {{location: {{origin: "https://popex.local"}}}};
let fetchImpl = async () => ({{ok: true, status: 200, json: async () => []}});
global.fetch = (...args) => fetchImpl(...args);
global.setTimeout = () => 1;
global.clearTimeout = () => {{}};
const source = fs.readFileSync({app_path}, "utf8").replace("updateFilePresentation();loadJobs();","") + `
;globalThis.__popexHarmonyTest={{
  renderHarmony:job=>renderStep(job,"harmony"),
  deriveState,
  safeRelativeUrl,
  hydrateCompletedSeparations,
  loadJobs,
  setFetch:(value)=>{{fetchImpl=value;}},
  expandJob:(id)=>{{expandedJobs.add(id)}},
  setSongPage:(id)=>{{songPage=id;expandedJobs.add(id)}},
  getElement:element,
  getListener:(selector,type)=>listeners.get(selector+":"+type),
  getRevision:()=>jobsRevision,
  getPollHandle:()=>pollHandle,
  getCacheKeys:()=>({{
    separation:[...separationCache.keys()],
    score:[...scoreCache.keys()]
  }})
}};`;
eval(source);
(async () => {{
  await Promise.resolve();
  await Promise.resolve();
  const t = globalThis.__popexHarmonyTest;
  {body}
}})().catch(error => {{
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
}});
"""
    completed = subprocess.run(
        ["node", "-"],
        input=script,
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return json.loads(completed.stdout)


def test_javascript_syntax() -> None:
    subprocess.run(["node", "--check", str(APP_JS)], cwd=ROOT, check=True)


def test_panel_is_absent_without_live_contract() -> None:
    result = _run_node(
        """
const values = [
  t.renderHarmony({id:"j1"}),
  t.renderHarmony({id:"j2",harmony:null}),
  t.renderHarmony({id:"j3",harmony:"future"}),
  t.renderHarmony({id:"j4",harmony:[]})
];
console.log(JSON.stringify({values}));
"""
    )
    assert result["values"] == ["", "", "", ""]


def test_harmonize_retry_and_reharmonize_actions_render() -> None:
    result = _run_node(
        """
const start = t.renderHarmony({id:"new",harmony:{
  enabled:true,status:"not_started",progress:0,available:false,canStart:true,
  startUrl:"/api/jobs/new/harmonize",counts:{}
}});
const retry = t.renderHarmony({id:"failed",harmony:{
  enabled:true,status:"failed",progress:50,available:false,canStart:true,
  startUrl:"/api/jobs/failed/harmonize",counts:{},error:"bounded failure"
}});
const again = t.renderHarmony({id:"done",harmony:{
  enabled:true,status:"completed",progress:100,available:true,canReharmonize:true,
  startUrl:"/api/jobs/done/harmonize",counts:{events:3,segments:1,resolved:1,unresolved:0,unresolvedEvents:0,warnings:0}
}});
console.log(JSON.stringify({start,retry,again}));
"""
    )
    assert 'data-action="harmony"' in result["start"]
    assert ">Start</button>" in result["start"]
    assert 'data-force="false"' in result["start"]
    assert ">Try again</button>" in result["retry"]
    assert 'data-retry="true"' in result["retry"]
    assert ">Do it again</button>" in result["again"]
    assert 'data-force="true"' in result["again"]


def test_reharmonize_click_adds_force_true_and_preserves_existing_actions() -> None:
    source = APP_JS.read_text(encoding="utf-8")
    for action in (
        'data-action="${key}"',
        'data-action="separation"',
    ):
        assert action in source
    assert all(f"{step}:{{title:" in source for step in ("analysis", "transcription", "interpretation", "harmony"))

    result = _run_node(
        """
const requested = [];
t.setFetch(async (url, options={}) => {
  requested.push({url,method:options.method||"GET"});
  return {ok:true,status:200,json:async()=>[]};
});
const button = {
  dataset:{
    action:"harmony",jobId:"job",startUrl:"/api/jobs/job/harmonize?source=review",
    force:"true",retry:"false"
  },
  disabled:false,
  textContent:"Re-harmonize",
  focus(){}
};
const listener = t.getListener("#jobs","click");
await listener({target:{closest:()=>button}});
console.log(JSON.stringify({requested,buttonText:button.textContent}));
"""
    )
    assert result["requested"][0] == {
        "url": "/api/jobs/job/harmonize?source=review&force=true",
        "method": "POST",
    }
    assert result["buttonText"] == "Started"


def test_retry_click_does_not_force_and_unsafe_start_url_is_rejected() -> None:
    result = _run_node(
        """
const requested=[];
t.setFetch(async (url,options={})=>{
  requested.push({url,method:options.method||"GET"});
  return {ok:true,status:200,json:async()=>[]};
});
const listener=t.getListener("#jobs","click");
const retry={dataset:{action:"harmony",jobId:"retry",startUrl:"/api/jobs/retry/harmonize",force:"false",retry:"true"},disabled:false,textContent:"Retry harmony",focus(){this.focused=true;}};
await listener({target:{closest:()=>retry}});
const unsafe={dataset:{action:"harmony",jobId:"unsafe",startUrl:"https://evil.example/harmonize",force:"false",retry:"false"},disabled:false,textContent:"Harmonize",focused:false,focus(){this.focused=true;}};
await listener({target:{closest:()=>unsafe}});
console.log(JSON.stringify({requested,retryText:retry.textContent,unsafeText:unsafe.textContent,unsafeDisabled:unsafe.disabled,unsafeFocused:unsafe.focused,message:t.getElement("#jobs-message").textContent}));
"""
    )
    assert result["requested"][0] == {
        "url": "/api/jobs/retry/harmonize",
        "method": "POST",
    }
    assert len(result["requested"]) == 2  # second request is the job refresh
    assert result["retryText"] == "Started"
    assert result["unsafeText"] == "Start"
    assert result["unsafeDisabled"] is False
    assert result["unsafeFocused"] is True
    assert "Reload the page" in result["message"]


def test_processing_harmony_keeps_polling_and_change_announcements_track_it() -> None:
    source = APP_JS.read_text(encoding="utf-8")
    assert 'job.harmony?.status==="processing"' in source
    assert "job.harmony?.stage" in source
    assert "job.harmony?.message" in source

    result = _run_node(
        """
let delay=null;
global.setTimeout=(_fn,value)=>{delay=value;return 9;};
let round=0;
t.setFetch(async()=>({ok:true,status:200,json:async()=>[{
  id:"job",title:"Song",status:"completed",stage:"completed",message:"Ready",
  preparation_status:"completed",files:[],analysis:{status:"completed"},
  transcription:{status:"completed"},
  harmony:{status:"processing",stage:round++?"saving_harmonic_context":"inferring_harmonic_context",message:round>1?"Saving harmonic context.":"Inferring harmonic candidates.",progress:55,available:false,counts:{}}
}]}));
await t.loadJobs();
await t.loadJobs();
console.log(JSON.stringify({delay,message:t.getElement("#jobs-message").textContent}));
"""
    )
    assert result["delay"] == 1500
    assert "Song: Listening for chords." in result["message"]


def test_derive_state_prioritizes_active_harmony_and_reports_outcomes() -> None:
    result = _run_node(
        """
const base={preparation_status:"completed",analysis:{status:"completed"},transcription:{status:"completed"}};
const processing=t.deriveState({...base,harmony:{status:"processing"}});
const completed=t.deriveState({...base,harmony:{status:"completed"}});
const failed=t.deriveState({...base,harmony:{status:"failed"}});
const unknown=t.deriveState({...base,harmony:{status:"future"}});
console.log(JSON.stringify({processing,completed,failed,unknown}));
"""
    )
    assert result["processing"]["label"] == "Listening for chords"
    assert result["completed"]["label"] == "Chords ready"
    assert result["failed"]["label"] == "Chords need attention"
    assert result["unknown"]["label"] == "Chords: waiting for news"


def test_duplicate_harmony_action_is_ignored_while_first_request_is_pending() -> None:
    result = _run_node(
        """
const posts=[];
const releases=[];
t.setFetch((url,options={})=>{
  if(options.method==="POST"){
    posts.push(url);
    return new Promise(resolve=>releases.push(()=>resolve({ok:true,status:200,json:async()=>({})})));
  }
  return Promise.resolve({ok:true,status:200,json:async()=>[]});
});
const button={dataset:{action:"harmony",jobId:"job",startUrl:"/api/jobs/job/harmonize",force:"false",retry:"false"},disabled:false,textContent:"Harmonize",focus(){}};
const listener=t.getListener("#jobs","click");
const first=listener({target:{closest:()=>button}});
await Promise.resolve();
const second=listener({target:{closest:()=>button}});
await Promise.resolve();
const beforeRelease=posts.length;
for(const release of releases)release();
await Promise.all([first,second]);
console.log(JSON.stringify({beforeRelease,posts}));
"""
    )
    assert result["beforeRelease"] == 1
    assert result["posts"] == ["/api/jobs/job/harmonize"]


def test_failed_harmony_request_reenables_action_and_restores_focus() -> None:
    result = _run_node(
        """
t.setFetch(async (url,options={})=>({ok:false,status:500,json:async()=>({detail:"bounded failure"})}));
const button={dataset:{action:"harmony",jobId:"job",startUrl:"/api/jobs/job/harmonize",force:"false",retry:"false"},disabled:false,focused:false,textContent:"Harmonize",focus(){this.focused=true;}};
const listener=t.getListener("#jobs","click");
await listener({target:{closest:()=>button}});
console.log(JSON.stringify({disabled:button.disabled,focused:button.focused,text:button.textContent,message:t.getElement("#jobs-message").textContent}));
"""
    )
    assert result["disabled"] is False
    assert result["focused"] is True
    assert result["text"] == "Start"
    assert result["message"] == "bounded failure"


def test_newer_load_wins_when_older_success_resolves_last() -> None:
    result = _run_node(
        """
const requests=[];
const timerCalls=[];
global.setTimeout=(_fn,delay)=>{timerCalls.push(delay);return timerCalls.length;};
global.clearTimeout=()=>{};
t.setFetch(url=>{
  if(url!=="/api/jobs")throw new Error("unexpected request "+url);
  return new Promise((resolve,reject)=>requests.push({resolve,reject}));
});
const older=t.loadJobs({announce:true});
const newer=t.loadJobs({announce:true});
requests[1].resolve({ok:true,status:200,json:async()=>[{
  id:"new",title:"New job",status:"processing",stage:"processing",message:"New work",
  preparation_status:"processing",files:[]
}]});
await newer;
const snapshot=()=>({
  html:t.getElement("#jobs").innerHTML,
  message:t.getElement("#jobs-message").textContent,
  busy:t.getElement("#jobs").getAttribute("aria-busy"),
  poll:t.getPollHandle(),
  timerCalls:[...timerCalls],
  caches:t.getCacheKeys()
});
const before=snapshot();
requests[0].resolve({ok:true,status:200,json:async()=>[{
  id:"old",title:"Old job",status:"completed",stage:"completed",message:"Old work",
  preparation_status:"completed",files:[],analysis:{status:"not_started"}
}]});
await older;
const after=snapshot();
console.log(JSON.stringify({before,after}));
"""
    )
    assert result["before"] == result["after"]
    assert "New job" in result["after"]["html"]
    assert "Old job" not in result["after"]["html"]
    assert result["after"]["message"] == ""
    assert result["after"]["busy"] == "false"
    assert result["after"]["timerCalls"] == [1500]
    assert result["after"]["caches"] == {"separation": [], "score": []}


def test_newer_load_wins_when_older_failure_resolves_last() -> None:
    result = _run_node(
        """
const requests=[];
const timerCalls=[];
global.setTimeout=(_fn,delay)=>{timerCalls.push(delay);return timerCalls.length;};
global.clearTimeout=()=>{};
t.setFetch(url=>{
  if(url==="/api/health")return Promise.resolve({ok:true});
  if(url!=="/api/jobs")throw new Error("unexpected request "+url);
  return new Promise((resolve,reject)=>requests.push({resolve,reject}));
});
const older=t.loadJobs({announce:true});
const newer=t.loadJobs({announce:true});
requests[1].resolve({ok:true,status:200,json:async()=>[{
  id:"new",title:"New job",status:"processing",stage:"processing",message:"New work",
  preparation_status:"processing",files:[]
}]});
await newer;
const snapshot=()=>({
  html:t.getElement("#jobs").innerHTML,
  message:t.getElement("#jobs-message").textContent,
  busy:t.getElement("#jobs").getAttribute("aria-busy"),
  poll:t.getPollHandle(),
  timerCalls:[...timerCalls],
  caches:t.getCacheKeys()
});
const before=snapshot();
requests[0].reject(new Error("stale request failed"));
await older;
const after=snapshot();
console.log(JSON.stringify({before,after}));
"""
    )
    assert result["before"] == result["after"]
    assert "New job" in result["after"]["html"]
    assert "Recent audio could not be loaded" not in result["after"]["html"]
    assert "stale request failed" not in result["after"]["message"]
    assert result["after"]["busy"] == "false"
    assert result["after"]["timerCalls"] == [1500]


def test_superseded_inflight_hydrators_cannot_cache_or_rerender() -> None:
    result = _run_node(
        """
await t.loadJobs();
const cases=[
  {
    name:"separation",url:"/detail/separation",hydrate:t.hydrateCompletedSeparations,
    jobs:[{id:"old-separation",separation:{status:"completed",detailsUrl:"/detail/separation"}}],
    payload:{stems:[]},cache:"separation"
  }
];
const results=[];
for(const item of cases){
  const revision=t.getRevision();
  let resolveDetail=null;
  t.setFetch(url=>{
    if(url===item.url)return new Promise(resolve=>{resolveDetail=resolve;});
    if(url==="/api/jobs")return Promise.resolve({ok:true,status:200,json:async()=>[{
      id:`new-${item.name}`,title:`New ${item.name}`,status:"processing",stage:"processing",message:"New work",
      preparation_status:"processing",files:[]
    }]});
    throw new Error("unexpected request "+url);
  });
  const pending=item.hydrate(item.jobs,revision);
  await Promise.resolve();
  await t.loadJobs({announce:true});
  const snapshot=()=>({
    html:t.getElement("#jobs").innerHTML,
    message:t.getElement("#jobs-message").textContent,
    busy:t.getElement("#jobs").getAttribute("aria-busy"),
      poll:t.getPollHandle(),
    caches:t.getCacheKeys()
  });
  const before=snapshot();
  resolveDetail({ok:true,status:200,json:async()=>item.payload});
  await pending;
  const after=snapshot();
  results.push({name:item.name,cache:item.cache,oldId:`old-${item.name}`,before,after});
}
console.log(JSON.stringify({results}));
"""
    )
    assert [item["name"] for item in result["results"]] == ["separation"]
    for item in result["results"]:
        assert item["before"] == item["after"]
        assert f"New {item['name']}" in item["after"]["html"]
        assert item["oldId"] not in item["after"]["caches"][item["cache"]]
        assert item["after"]["busy"] == "false"


def test_no_final_score_export_or_voicing_claims() -> None:
    source = APP_JS.read_text(encoding="utf-8").lower()
    for phrase in (
        "roman numeral",
        "final chord chart",
        "exact voicing",
        "guitar voicing",
        "tablature ready",
        "tablature is ready",
        "midi export",
        "engraving",
        "publication-ready",
        "publication ready",
    ):
        assert phrase not in source
    # MusicXML is only offered from the persisted draft score (its panel and
    # the draft panel's and library rows' download links), never by the harmony review or
    # other stages.
    score_functions = (
        "function renderscore(", "function staletext(",
        "function renderdraftdownloads(", "  const whole=", "  return `<details class=\"menu download-menu\"",
        "function renderscoremeasures(",
        "function scorestatustext(",
        "function scorestagetext(",
    )
    for line in source.splitlines():
        if "musicxml" in line:
            assert line.startswith(score_functions), line[:80]
