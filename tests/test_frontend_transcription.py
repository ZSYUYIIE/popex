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
;globalThis.__popexTest={{
  renderTranscription:job=>renderStep(job,"transcription"),
  safeRelativeUrl,
  deriveState,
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
  const t = globalThis.__popexTest;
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
  t.renderTranscription({id:"j1"}),
  t.renderTranscription({id:"j2",transcription:null}),
  t.renderTranscription({id:"j3",transcription:"future"}),
  t.renderTranscription({id:"j4",transcription:[]})
];
console.log(JSON.stringify({values}));
"""
    )
    assert result["values"] == ["", "", "", ""]


def test_start_retry_polling_and_existing_actions_remain() -> None:
    source = APP_JS.read_text(encoding="utf-8")
    for action in ("analysis", "separation", "transcription"):
        assert f'action==="{action}"' in source
    assert 'job.transcription?.status==="processing"' in source

    result = _run_node(
        """
const start = t.renderTranscription({
  id:"job-1",
  transcription:{
    enabled:true,status:"not_started",progress:0,counts:{pitched:0,percussion:0,aligned:0},
    canStart:true,startUrl:"/api/jobs/job-1/transcribe"
  }
});
const retry = t.renderTranscription({
  id:"job-2",
  transcription:{
    enabled:true,status:"failed",available:false,progress:20,
    counts:{pitched:0,percussion:0,aligned:0},
    canStart:true,startUrl:"/api/jobs/job-2/transcribe"
  }
});
let delay = null;
global.setTimeout = (_fn, value) => {delay = value; return 9;};
t.setFetch(async () => ({
  ok:true,status:200,
  json:async()=>[{id:"job-3",status:"completed",preparation_status:"completed",
    analysis:{status:"completed"},files:[],
    transcription:{status:"processing",progress:40,counts:{pitched:0,percussion:0,aligned:0}}}]
}));
await t.loadJobs();
console.log(JSON.stringify({start,retry,delay}));
"""
    )
    assert ">Start</button>" in result["start"]
    assert 'data-action="transcription"' in result["start"]
    assert ">Try again</button>" in result["retry"]
    assert result["delay"] == 1500


@pytest.mark.parametrize(
    ("value", "accepted"),
    [
        ("/api/jobs/j/transcribe", True),
        ("/api/jobs/j/details?format=json", True),
        ("https://evil.example/api", False),
        ("//evil.example/api", False),
        ("/api/../secret", False),
        ("/api/%2e%2e/secret", False),
        ("/api/%252e%252e/secret", False),
        (r"/api\\secret", False),
        ("/api/%5csecret", False),
        ("/api/%255csecret", False),
        ("/%252f%252fevil.example/path", False),
    ],
)
def test_safe_relative_url_rejects_traversal_and_backslashes(
    value: str,
    accepted: bool,
) -> None:
    result = _run_node(
        f"""
const value = t.safeRelativeUrl({json.dumps(value)});
console.log(JSON.stringify({{value}}));
"""
    )
    assert bool(result["value"]) is accepted


def test_no_notation_or_accuracy_placeholder_claims() -> None:
    source = APP_JS.read_text(encoding="utf-8").lower()
    for phrase in (
        "sheet music",
        "publication-ready",
        "publication ready",
        "tablature ready",
        "notation ready",
        "accuracy guaranteed",
    ):
        assert phrase not in source


def test_a_new_link_is_sent_once_and_the_field_is_free_again() -> None:
    result = _run_node(
        """
    const posts=[];
    t.getElement("#video-url").value="https://example.com/watch";
    t.setFetch(async(url,options={})=>{if(options.method==="POST")posts.push(url);return {ok:true,status:200,json:async()=>options.method==="POST"?{id:"new"}:[]}});
    await t.getListener("#extract-form","submit")({preventDefault(){}});
    console.log(JSON.stringify({posts,url:t.getElement("#video-url").value}));
    """
    )
    assert result["posts"][0] == "/api/jobs" and result["url"] == ""
