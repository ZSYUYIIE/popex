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
      textContent: "",
      innerHTML: "",
      dataset: {{}},
      classList: {{add() {{}}, remove() {{}}, toggle() {{}}}},
      addEventListener(type, handler) {{listeners.set(`${{selector}}:${{type}}`, handler);}},
      setAttribute() {{}},
      reportValidity() {{return true;}},
      focus() {{}},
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
const source = fs.readFileSync({app_path}, "utf8") + `
;globalThis.__popexInterpretationTest={{
  renderInterpretation:job=>renderStep(job,"interpretation"),
  deriveState,
  safeRelativeUrl,
  loadJobs,
  setFetch:(value)=>{{fetchImpl=value;}},
  expandJob:(id)=>{{expandedJobs.add(id)}},
  getElement:element,
  getListener:(selector,type)=>listeners.get(selector+":"+type)
}};`;
eval(source);
(async () => {{
  await Promise.resolve();
  await Promise.resolve();
  const t = globalThis.__popexInterpretationTest;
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
  t.renderInterpretation({id:"j1"}),
  t.renderInterpretation({id:"j2",interpretation:null}),
  t.renderInterpretation({id:"j3",interpretation:"future"}),
  t.renderInterpretation({id:"j4",interpretation:[]})
];
console.log(JSON.stringify({values}));
"""
    )
    assert result["values"] == ["", "", "", ""]


def test_interpret_retry_and_reinterpret_actions_render() -> None:
    result = _run_node(
        """
const start = t.renderInterpretation({id:"new",interpretation:{
  enabled:true,status:"not_started",progress:0,available:false,canStart:true,
  startUrl:"/api/jobs/new/interpret",counts:{}
}});
const retry = t.renderInterpretation({id:"failed",interpretation:{
  enabled:true,status:"failed",progress:50,available:false,canStart:true,
  startUrl:"/api/jobs/failed/interpret",counts:{},error:"bounded failure"
}});
const again = t.renderInterpretation({id:"done",interpretation:{
  enabled:true,status:"completed",progress:100,available:true,canReinterpret:true,
  startUrl:"/api/jobs/done/interpret",counts:{parts:1,phrases:1,pitched:1,percussion:0,warnings:0}
}});
console.log(JSON.stringify({start,retry,again}));
"""
    )
    assert 'data-action="interpretation"' in result["start"]
    assert ">Start</button>" in result["start"]
    assert 'data-force="false"' in result["start"]
    assert ">Try again</button>" in result["retry"]
    assert 'data-retry="true"' in result["retry"]
    assert ">Do it again</button>" in result["again"]
    assert 'data-force="true"' in result["again"]


def test_reinterpret_click_adds_force_true_and_preserves_existing_actions() -> None:
    source = APP_JS.read_text(encoding="utf-8")
    for action in ("analysis", "separation", "transcription", "interpretation"):
        assert f'action==="{action}"' in source

    result = _run_node(
        """
const requested = [];
t.setFetch(async (url, options={}) => {
  requested.push({url,method:options.method||"GET"});
  return {ok:true,status:200,json:async()=>[]};
});
const button = {
  dataset:{
    action:"interpretation",jobId:"job",startUrl:"/api/jobs/job/interpret",
    force:"true",retry:"false"
  },
  disabled:false,
  textContent:"Re-interpret"
};
const listener = t.getListener("#jobs","click");
await listener({target:{closest:()=>button}});
console.log(JSON.stringify({requested,buttonText:button.textContent}));
"""
    )
    assert result["requested"][0] == {
        "url": "/api/jobs/job/interpret?force=true",
        "method": "POST",
    }
    assert result["buttonText"] == "Started"


def test_processing_interpretation_keeps_polling() -> None:
    source = APP_JS.read_text(encoding="utf-8")
    assert 'job.interpretation?.status==="processing"' in source

    result = _run_node(
        """
let delay = null;
global.setTimeout = (_fn, value) => {delay = value; return 9;};
t.setFetch(async () => ({ok:true,status:200,json:async()=>[{
  id:"job",status:"completed",preparation_status:"completed",files:[],
  analysis:{status:"completed"},
  transcription:{status:"completed"},
  interpretation:{status:"processing",progress:55,available:false,counts:{}}
}]}));
await t.loadJobs();
console.log(JSON.stringify({delay}));
"""
    )
    assert result["delay"] == 1500


@pytest.mark.parametrize(
    ("value", "accepted"),
    [
        ("/api/jobs/j/interpret", True),
        ("/api/jobs/j/interpretation?includeItems=true", True),
        ("https://evil.example/api", False),
        ("//evil.example/api", False),
        ("/api/../secret", False),
        ("/api/%2e%2e/secret", False),
        ("/api/%252e%252e/secret", False),
        (r"/api\\secret", False),
        ("/api/%5csecret", False),
        ("/api/%255csecret", False),
    ],
)
def test_interpretation_urls_use_existing_strict_relative_url_guard(
    value: str,
    accepted: bool,
) -> None:
    result = _run_node(
        f"""
const value=t.safeRelativeUrl({json.dumps(value)});
console.log(JSON.stringify({{value}}));
"""
    )
    assert bool(result["value"]) is accepted


def test_job_state_tracks_interpretation_status() -> None:
    result = _run_node(
        """
const base={status:"completed",preparation_status:"completed",analysis:{status:"completed"},transcription:{status:"completed"}};
const processing=t.deriveState({...base,interpretation:{status:"processing"}});
const completed=t.deriveState({...base,interpretation:{status:"completed"}});
const failed=t.deriveState({...base,interpretation:{status:"failed"}});
console.log(JSON.stringify({processing,completed,failed}));
"""
    )
    assert result["processing"]["label"] == "Organising parts and rhythm"
    assert result["completed"]["label"] == "Parts and rhythm ready"
    assert result["failed"]["label"] == "Parts and rhythm need attention"


def test_no_premature_score_or_export_placeholders() -> None:
    source = APP_JS.read_text(encoding="utf-8").lower()
    for phrase in (
        "score engraving",
        "midi export",
        "tablature ready",
        "chord symbols ready",
        "publication-ready score",
    ):
        assert phrase not in source
    step = source[source.index("function renderstep(") : source.index("function stepbutton(")]
    assert "musicxml" not in step
