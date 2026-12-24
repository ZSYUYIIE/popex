"""A recording can be given a better name than its file had (Cycle 158)."""

from __future__ import annotations

import json

import pytest

from app import db
from test_frontend_score import SUMMARY, _run_node
from test_harmony_api import make_settings
from test_score_corrections import build, client_for, score_file_digest
from test_score_percussion import create_drum_job


def test_the_name_changes_and_nothing_else(tmp_path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        before, digest = client.get(f"/api/jobs/{job_id}").json(), score_file_digest(settings, job_id)
        answer = client.patch(f"/api/jobs/{job_id}", json={"title": "  Midnight   Train "})
        assert answer.status_code == 200 and answer.json()["title"] == "Midnight Train"
        after = client.get(f"/api/jobs/{job_id}").json()
        assert {key for key in before if before[key] != after[key]} <= {"title", "updated_at"}
        assert after["score"]["stale"] is False and score_file_digest(settings, job_id) == digest
        download = client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml")
        assert 'filename="Midnight Train.musicxml"' in download.headers["content-disposition"]
        assert b"<work-title>Midnight Train</work-title>" in download.content


@pytest.mark.parametrize("body", [{"title": ""}, {"title": "   "}, {"title": "a\nb"}, {"title": "x" * 161}, {"title": "<b>"}, {"title": 5}, {}, {"title": "a", "status": "failed"}])
def test_only_a_name_is_taken(tmp_path, body) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        before = db.get_job(settings.database_path, job_id)
        assert client.patch(f"/api/jobs/{job_id}", json=body).status_code == 422
        assert db.get_job(settings.database_path, job_id) == before
        assert client.patch(f"/api/jobs/{'0' * 32}", json={"title": "a"}).status_code == 404


def test_the_page_renames_in_place() -> None:
    job = {"id": "a" * 32, "title": "audio \"final\" 2", "source_type": "upload", "status": "completed", "score": SUMMARY}
    result = _run_node(f"""
const job={json.dumps(job)},sent=[];t.roll.setJobs([job]);
t.setFetch(async(url,options={{}})=>{{if(options.method==="PATCH")sent.push([url,JSON.parse(options.body)]);return{{ok:true,status:200,json:async()=>options.method==="PATCH"?{{...job,title:"New"}}:[{{...job,title:sent.length?"New":job.title}}]}}}});
const calm=t.renderJob(job),input=t.getElement(`[data-name-input="${{job.id}}"]`);t.setRenaming(job.id,true);const edit=t.renderJob(job);
input.value="   ";await t.saveName(job.id);const empty=t.getElement("#jobs-message").textContent,still=t.renderJob(job).includes("data-name-input");
input.value=job.title;await t.saveName(job.id);const same=sent.length;
t.setRenaming(job.id,true);input.value=" New ";await t.saveName(job.id);
console.log(JSON.stringify({{calm,edit,empty,still,same,sent,done:t.renderJob(job).includes("data-name-input"),message:t.getElement("#jobs-message").textContent}}));
""")
    assert 'aria-label="Rename audio &quot;final&quot; 2">Rename</button>' in result["calm"] and "data-name-input" not in result["calm"]
    assert 'value="audio &quot;final&quot; 2"' in result["edit"]
    # The heading stays for screen readers and for links to the recording.
    assert f'<h3 id="job-{"a" * 32}-title">' in result["edit"]
    assert result["empty"] == "Give the recording a name." and result["still"] is True and result["same"] == 0
    assert result["sent"] == [[f"/api/jobs/{'a' * 32}", {"title": "New"}]] and result["done"] is False
    assert result["message"].startswith("Renamed to “New”")
