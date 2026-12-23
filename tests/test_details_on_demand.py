"""The recordings page loads step details when a recording is opened (cycle 69)."""

from __future__ import annotations

import json

from test_frontend_score import _run_node


def job(job_id: str, *, busy: bool = False) -> dict:
    base = f"/api/jobs/{job_id}"
    return {
        "id": job_id, "title": f"Song {job_id}", "status": "completed", "preparation_status": "completed", "files": [],
        "analysis": {"status": "completed", "endpoint": f"{base}/analysis"},
        "transcription": {"status": "completed", "available": True, "detailsUrl": f"{base}/transcription?includeEvents=true"},
        "interpretation": {"status": "processing" if busy else "completed", "available": True,
                           "fullDetailsUrl": f"{base}/interpretation?includeItems=true"},
        "harmony": {"status": "completed", "available": True, "fullDetailsUrl": f"{base}/harmony?includeSegments=true"},
        "score": {"status": "completed", "available": True, "createdAt": "2026-12-17T00:00:00+00:00",
                  "detailsUrl": f"{base}/score/saved?includeMeasures=false",
                  "fullDetailsUrl": f"{base}/score/saved?includeMeasures=true"},
    }


SCRIPT = """
const requested=[];
const jobs=%s;
t.setFetch(async url=>{requested.push(url);
  if(url==="/api/jobs")return {ok:true,status:200,json:async()=>jobs};
  if(url.includes("/score/saved"))return {ok:true,status:200,json:async()=>({createdAt:"2026-12-17T00:00:00+00:00",
    measures:url.includes("includeMeasures=true")?[]:undefined,sections:null})};
  return {ok:true,status:200,json:async()=>({})};});
await t.loadJobs();
const onLoad=[...requested];
requested.length=0;
const toggle=t.getListener("#jobs","toggle");
const open=async(kind,jobId)=>{requested.length=0;
  toggle({target:{tagName:"DETAILS",open:true,classList:{contains:name=>name===kind},dataset:{jobId}}});
  for(let i=0;i<20;i++)await Promise.resolve();
  await new Promise(resolve=>setImmediate(resolve));
  return [...requested]};
const onOpen=await open("job-details","b"),onSteps=await open("how-made","b"),again=await open("how-made","b");
console.log(JSON.stringify({onLoad,onOpen,onSteps,again}));
"""


def run(jobs):
    return _run_node(SCRIPT % json.dumps(jobs))


def test_collapsed_recordings_fetch_only_light_score_details():
    result = run([job("a"), job("b")])
    on_load = result["onLoad"]
    assert "/api/jobs/a/score/saved?includeMeasures=true" in on_load  # the hero piano roll
    assert "/api/jobs/b/score/saved?includeMeasures=false" in on_load  # the section strip only
    assert "/api/jobs/b/score/saved?includeMeasures=true" not in on_load
    for heavy in ("interpretation?includeItems=true", "harmony?includeSegments=true", "transcription?includeEvents=true",
                  "/analysis"):
        assert not any(heavy in url for url in on_load), heavy


def test_opening_a_recording_loads_its_score_only():
    assert run([job("a"), job("b")])["onOpen"] == ["/api/jobs/b/score/saved?includeMeasures=true"]


def test_opening_how_a_draft_was_made_loads_its_steps_once():
    result = run([job("a"), job("b")])
    assert sorted(result["onSteps"]) == [
        "/api/jobs/b/analysis",
        "/api/jobs/b/harmony?includeSegments=true",
        "/api/jobs/b/interpretation?includeItems=true",
        "/api/jobs/b/transcription?includeEvents=true",
    ]
    assert result["again"] == []


def test_a_recording_with_a_running_step_loads_its_details():
    on_load = run([job("a"), job("b", busy=True)])["onLoad"]
    assert "/api/jobs/b/harmony?includeSegments=true" in on_load
    assert "/api/jobs/b/score/saved?includeMeasures=true" in on_load
    assert "/api/jobs/a/harmony?includeSegments=true" not in on_load
