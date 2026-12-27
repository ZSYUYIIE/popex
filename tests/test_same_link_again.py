"""A video that is here already is not fetched a second time by accident (Cycle 301)."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import create_app
from app.same_video import video_of
from test_app import fake_url_processor, make_settings
from test_frontend_score import _run_node


@pytest.mark.parametrize("link", [
    "https://www.youtube.com/watch?v=abc123", "https://youtu.be/abc123?si=share", "https://m.youtube.com/watch?list=PL1&v=abc123&t=30s",
    "https://music.youtube.com/watch?v=abc123", "https://youtube.com/shorts/abc123", "https://www.youtube.com/live/abc123?feature=share",
])
def test_one_video_has_many_links(link):
    assert video_of(link) == "abc123"


def test_other_links_are_taken_as_they_are():
    for link in ("https://www.youtube.com/watch", "https://www.youtube.com/@band", "https://example.org/watch?v=abc123", "https://youtu.be/"):
        assert video_of(link) == link


def test_the_same_video_is_refused_and_leaves_nothing(tmp_path):
    settings = make_settings(tmp_path)
    fetched = []

    def fetch(job_id, *rest):
        fetched.append(job_id)
        return fake_url_processor(job_id, *rest)

    with TestClient(create_app(settings, url_processor=fetch)) as client:
        add = lambda url, **more: client.post("/api/jobs", json={"url": url, **more})
        first = add("https://www.youtube.com/watch?v=abc123").json()["id"]
        title = client.get(f"/api/jobs/{first}").json()["title"]
        refused = add("https://youtu.be/abc123?si=share")
        assert refused.status_code == 409
        assert refused.json() == {"detail": f"This video is already here as “{title}”.", "jobId": first}
        assert fetched == [first] and len(client.get("/api/jobs").json()) == 1
        assert add("https://youtu.be/ABC123").status_code == 202  # capitals tell videos apart
        assert add("https://youtu.be/abc123", again=True).status_code == 202 and len(fetched) == 3


def test_one_that_is_still_fetched_counts_and_one_that_failed_does_not(tmp_path):
    settings = make_settings(tmp_path)
    with TestClient(create_app(settings, url_processor=fake_url_processor)) as client:
        job_id = "1" * 32
        db.create_job(settings.database_path, job_id, source_type="url", source_url="https://youtu.be/abc123")
        db.update_job(settings.database_path, job_id, status="processing", preparation_status="processing")
        refused = client.post("/api/jobs", json={"url": "https://youtu.be/abc123"})
        assert refused.status_code == 409 and refused.json()["detail"] == "This video is already here and is being fetched."
        db.update_job(settings.database_path, job_id, status="failed", preparation_status="failed")
        assert client.post("/api/jobs", json={"url": "https://youtu.be/abc123"}).status_code == 202


def _press(links: list[str]) -> list:
    return _run_node(f"""
const field=document.querySelector("#video-url"),message=document.querySelector("#form-message"),steps=[];let sent;
t.setFetch(async(url,options={{}})=>{{const json=(data,status=200)=>new Response(JSON.stringify(data),{{status,headers:{{"Content-Type":"application/json"}}}});
  if(url==="/api/jobs"&&options.method==="POST"){{sent=JSON.parse(options.body);return sent.again?json({{id:"a".repeat(32),status:"queued"}},202):json({{detail:"This video is already here as “Song”."}},409)}}
  return json(url==="/api/jobs"?[{{id:"a".repeat(32),status:"queued"}}]:{{}})}});
for(const link of {json.dumps(links)}){{field.value=link;await t.addLink();steps.push([sent,message.textContent,field.value])}}
console.log(JSON.stringify(steps));
""")


def test_the_page_offers_it_a_second_time():
    first, second = _press(["https://youtu.be/a", "https://youtu.be/a"])
    assert first == [{"url": "https://youtu.be/a"}, "This video is already here as “Song”. Press “Prepare audio” again to add it a second time.", "https://youtu.be/a"]
    assert second[0] == {"url": "https://youtu.be/a", "again": True} and second[2] == ""
    assert "again" not in _press(["https://youtu.be/a", "https://youtu.be/b"])[1][0]  # another link is asked about anew
