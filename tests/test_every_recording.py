"""Every recording can be reached, and many of them stay easy to read (Cycle 156)."""

from __future__ import annotations

import json
import re

from app import db
from test_frontend_score import SUMMARY, _run_node
from test_harmony_api import create_job, make_settings
from test_score_corrections import client_for


def _jobs(count: int, **changes) -> list[dict]:
    return [{"id": f"{index:032x}", "title": f"Take {index}", "source_type": "upload", "status": "completed", "duration_seconds": 61, "created_at": "2026-12-01T10:00:00+00:00", "score": SUMMARY, **changes.get(f"at{index}", {})} for index in range(count)]


def _page(jobs: list[dict], body: str) -> dict:
    return _run_node(f"const jobs={json.dumps(jobs)};t.setFetch(async()=>({{ok:true,status:200,json:async()=>jobs}}));t.roll.setJobs(jobs);" + body)


CARDS, ROWS = 'class="job-card"', 'class="job-row"'


def test_the_server_lists_more_than_fifty(tmp_path) -> None:
    settings = make_settings(tmp_path)
    settings.ensure_directories()
    db.init_database(settings.database_path)
    made = {create_job(settings) for _ in range(53)}
    with client_for(settings) as client:
        assert {job["id"] for job in client.get("/api/jobs").json()} == made


def test_the_newest_stand_in_full_and_the_others_on_one_line() -> None:
    jobs = _jobs(30, at9={"status": "processing"}, at4={"title": "<i>Four</i>", "score": {**SUMMARY, "available": False}})
    result = _page(jobs, """
const html=t.renderRecordings(jobs);await t.openRecording(jobs[12].id);const opened=t.renderRecordings(jobs);await t.openRecording(jobs[12].id,false);
console.log(JSON.stringify({html,opened,closed:t.renderRecordings(jobs),few:t.renderRecordings(jobs.slice(0,3))}));
""")
    html = result["html"]
    # Three newest and the one that is worked on; twenty lines; the rest on request.
    assert html.count(CARDS) == 4 and html.count(ROWS) == 20 and "Show 6 older recordings" in html
    line = html[html.index("job-00000000000000000000000000000004-title") :]
    line = line[: line.index("</article>")]
    assert "&lt;i&gt;Four" in line and "<i>" not in line and "Open notation" not in line
    fifth = html[html.index("job-00000000000000000000000000000005-title") :]
    assert 'aria-expanded="false">Take 5</button>' in fifth and f'href="/jobs/{5:032x}/notation" aria-label="Open notation of Take 5"' in fifth
    assert result["opened"].count(CARDS) == 5 and "Show as one line" in result["opened"]
    assert result["closed"].count(CARDS) == 4 and result["closed"].count(ROWS) == 20
    assert result["few"].count(CARDS) == 3 and "Show" not in re.sub(r"<li><article.*?</article></li>", "", result["few"], flags=re.S)


def test_finding_a_recording() -> None:
    jobs = _jobs(40, at0={"title": "Café del Mar"}, at30={"title": "Mar y café", "uploader": "Someone"}, at35={"title": "x", "original_filename": "cafe-mar.wav"})
    result = _page(jobs, """
const names=()=>[...t.renderRecordings(jobs).matchAll(/data-action="open-recording"[^>]*>([^<]*)</g)].map(match=>match[1]);
t.findRecordings("  CAFE mar ");const found=names(),cards=t.renderRecordings(jobs).split('class="job-card"').length-1;
t.findRecordings("nobody <b>");const none=t.renderRecordings(jobs);t.findRecordings("");console.log(JSON.stringify({found,cards,none,all:t.renderRecordings(jobs).split('class="job-row"').length-1}));
""")
    # Every word counts, accents and capitals do not, and all recordings are searched, not only the lines shown.
    assert result["found"] == ["Café del Mar", "Mar y café", "x"] and result["cards"] == 0
    assert "No recording matches “nobody &lt;b&gt;”" in result["none"] and result["all"] == 20


def test_a_link_from_the_library_opens_its_line() -> None:
    jobs = _jobs(60)
    result = _page(jobs, """
t.findRecordings("Take 1");const link=id=>({target:{closest:()=>({getAttribute:()=>`#job-${id}-title`})}}),before=t.renderRecordings(jobs).includes("Take 55");
t.openLinked(link(jobs[55].id));const html=t.renderRecordings(jobs);t.openLinked(link("nothing"));
console.log(JSON.stringify({before,html}));
""")
    assert result["before"] is False
    # The search is given up, or the link would lead nowhere.
    at = result["html"].index(f'id="job-{55:032x}-title"')
    assert result["html"].rindex(CARDS, 0, at) > result["html"].rindex(ROWS, 0, at)


def test_a_recording_that_only_waits_takes_one_line():
    page = _run_node("""
const ready={status:"completed",preparation:{status:"completed"},analysis:{status:"completed"}},score={status:"completed",available:true},draft=state=>({draft:{running:true,canStart:false,progress:{state,message:"",steps:[]}}});
const job=(id,title,...rest)=>Object.assign({id,title,source_type:"upload",files:[],created_at:"2026-12-27T07:00:00Z"},ready,...rest);
const jobs=[job("a","File in line",{status:"processing",stage:"queued",preparation:{status:"processing"}},draft("waiting")),job("b","Draft in line",draft("waiting")),
  job("c","At work",draft("running")),job("d","Drafted again",{score},draft("waiting")),job("e","Third",{score}),job("f","Fourth",{score})];
const cards=()=>[...t.renderRecordings(jobs).matchAll(/class="job-(card|row)"/g)].map(match=>match[1]),html=t.renderRecordings(jobs),first=cards();
t.findRecordings("line");const found=cards();t.findRecordings("");await t.openRecording("b");
console.log(JSON.stringify({html,first,found,opened:cards()}));
""")
    # What waits leaves the room to the newest three that show something; one with a score to look at stays in full.
    assert page["first"] == ["row", "row", "card", "card", "card", "row"]
    assert page["html"].count("Waiting for its turn ·") == 2
    assert page["found"] == ["row", "row"] and page["opened"] == ["row", "card", "card", "card", "card", "row"]
