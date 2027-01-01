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


def test_every_recording_is_one_line_and_the_rest_on_request() -> None:
    jobs = _jobs(60, at9={"status": "processing"}, at4={"title": "<i>Four</i>", "score": {**SUMMARY, "available": False}})
    html = _page(jobs, "console.log(JSON.stringify({html:t.renderRecordings(jobs)}));")["html"]
    assert html.count(ROWS) == 50 and CARDS not in html and "Show 10 more" in html
    line = html[html.index("job-00000000000000000000000000000004-title") :]
    line = line[: line.index("</article>")]
    # Without a score the name opens the recording, with one it opens the sheet music.
    assert "&lt;i&gt;Four" in line and "<i>" not in line and f'href="/jobs/{4:032x}"' in line and "/notation" not in line and ">Open</a>" in line
    fifth = html[html.index("job-00000000000000000000000000000005-title") :]
    assert f'<a href="/jobs/{5:032x}/notation"' in fifth and f'href="/jobs/{5:032x}" aria-label="Edit Take 5">Edit</a>' in fifth


def test_the_line_says_what_the_score_is_and_whose_song() -> None:
    jobs = _jobs(3, at2={"uploader": "Ona Vale"})
    version = {"jobId": jobs[0]["id"], "kind": "live", "label": None, "tempoBpm": 117.6, "tempoSource": "score", "keySymbol": "Bb major", "keySource": "score"}
    library = {"versionKinds": [{"id": "live", "label": "Live"}], "unassigned": [{"jobId": jobs[1]["id"], "tempoBpm": 90, "tempoSource": "analysis", "keySymbol": "C", "keySource": "analysis"}],
               "compositions": [{"id": "a" * 32, "title": "Midnight", "credits": "The Trio", "arrangements": [{"versions": [version]}]}]}
    html = _page(jobs, f"""t.setFetch(async url=>({{ok:true,status:200,json:async()=>String(url).includes("library")?{json.dumps(library)}:jobs}}));await loadLibrary();const all=t.renderRecordings(jobs);t.findRecordings("trio live");
console.log(JSON.stringify({{all,found:t.renderRecordings(jobs)}}));""")
    first, second, third = html["all"].split("</article>")[:3]
    assert "<p>The Trio · Live</p>" in first and "<dd>B♭ major</dd>" in first and "<dd>118 BPM</dd>" in first and "<dd>1:01</dd>" in first
    assert "BPM" not in second and "<dt>Key</dt><dd></dd>" in second  # a rough estimate is not shown as a fact
    assert "<p>Ona Vale</p>" in third
    assert html["found"].count(ROWS) == 1 and "Take 0" in html["found"]


def test_the_page_of_a_recording_holds_only_that_one() -> None:
    result = _page(_jobs(3), "t.setSongPage(jobs[1].id);const one=t.renderRecordings(jobs);t.setSongPage('f'.repeat(32));console.log(JSON.stringify({one,gone:t.renderRecordings(jobs)}));")
    assert result["one"].count(CARDS) == 1 and ROWS not in result["one"] and "Take 1" in result["one"] and "Take 2" not in result["one"]
    assert "not here any more" in result["gone"] and 'href="/"' in result["gone"]


def test_the_page_of_a_recording_is_served(tmp_path) -> None:
    settings = make_settings(tmp_path)
    settings.ensure_directories()
    db.init_database(settings.database_path)
    job_id = create_job(settings)
    with client_for(settings) as client:
        page = client.get(f"/jobs/{job_id}")
        assert page.status_code == 200 and '<body data-page="recording"' in page.text and "/static/app.js?v=" in page.text
        assert client.get(f"/jobs/{'0' * 32}", headers={"accept": "text/html"}).status_code == 404
        assert '<body data-page="home"' in client.get("/").text


def test_finding_a_recording() -> None:
    jobs = _jobs(40, at0={"title": "Café del Mar"}, at30={"title": "Mar y café", "uploader": "Someone"}, at35={"title": "x", "original_filename": "cafe-mar.wav"})
    result = _page(jobs, """
const names=()=>[...t.renderRecordings(jobs).matchAll(/<h2[^>]*><a[^>]*>([^<]*)</g)].map(match=>match[1]);
t.findRecordings("  CAFE mar ");const found=names(),cards=t.renderRecordings(jobs).split('class="job-card"').length-1;
t.findRecordings("nobody <b>");const none=t.renderRecordings(jobs);t.findRecordings("");console.log(JSON.stringify({found,cards,none,all:t.renderRecordings(jobs).split('class="job-row"').length-1}));
""")
    # Every word counts, accents and capitals do not, and all recordings are searched, not only the lines shown.
    assert result["found"] == ["Café del Mar", "Mar y café", "x"] and result["cards"] == 0
    assert "Nothing found for “nobody &lt;b&gt;”" in result["none"] and result["all"] == 40


def test_a_recording_that_only_waits_takes_one_line():
    page = _run_node("""
const ready={status:"completed",preparation:{status:"completed"},analysis:{status:"completed"}},score={status:"completed",available:true},draft=state=>({draft:{running:true,canStart:false,progress:{state,message:"",steps:[]}}});
const job=(id,title,...rest)=>Object.assign({id,title,source_type:"upload",files:[],created_at:"2026-12-27T07:00:00Z"},ready,...rest);
const jobs=[job("a","File in line",{status:"processing",stage:"queued",preparation:{status:"processing"}},draft("waiting")),job("b","Draft in line",draft("waiting")),
  job("c","At work",draft("running")),job("d","Drafted again",{score},draft("waiting")),job("e","Third",{score}),job("f","Fourth",{score})];
const html=t.renderRecordings(jobs);console.log(JSON.stringify({html}));
""")
    lines = page["html"].split("</article>")
    assert page["html"].count(">Waiting for its turn</p>") == 3 and all("Waiting for its turn" in line for line in (*lines[:2], lines[3]))
    # What has a score stays one press away from its music, also while it is drafted again.
    assert 'href="/jobs/d/notation"' in lines[3]
