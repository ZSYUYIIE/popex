"""The library says what the corrected score says, and the prediction is kept."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing

import app.main
from test_frontend_score import _run_node
from test_harmony_api import make_settings
from test_key_corrections import set_key
from test_library import LIBRARY
from test_score_corrections import add, build, client_for
from test_score_tablature import create_stem_job
from test_section_starts import start


def _said(client, job_id: str) -> tuple:
    payload = client.get("/api/library").json()
    found = [item for item in payload["unassigned"] if item["jobId"] == job_id] or [
        version for song in payload["compositions"] for group in song["arrangements"] for version in group["versions"]
        if version["jobId"] == job_id
    ]
    return found[0]["keySymbol"], found[0]["keySource"], found[0]["sectionForm"]


def _rows(settings, query: str) -> list[tuple]:
    with closing(sqlite3.connect(settings.database_path)) as connection:
        return connection.execute(query).fetchall()


def test_the_row_of_a_version_follows_its_corrections_alone(tmp_path) -> None:
    settings = make_settings(tmp_path)
    corrected, other = create_stem_job(settings), create_stem_job(settings)
    with client_for(settings) as client:
        build(client, corrected)
        build(client, other)
        before, untouched = _said(client, corrected), _said(client, other)
        predicted = "SELECT score_key_name, score_section_form, updated_at FROM jobs ORDER BY id"
        kept = _rows(settings, predicted)
        assert add(client, corrected, 0, start(0, "Intro")).status_code == 200
        assert add(client, corrected, 1, set_key(0, 5)).status_code == 200
        assert _said(client, corrected) == ("5 sharps", "score", "A")
        assert _said(client, other) == untouched
        assert _rows(settings, predicted) == kept

        filed = client.post(f"/api/jobs/{corrected}/library", json={"title": "Song"})
        assert filed.status_code in {200, 201}, filed.text
        assert _said(client, corrected) == ("5 sharps", "score", "A")
        song = client.get("/api/library").json()["compositions"][0]
        version = client.get(song["comparisonUrl"]).json()["versions"][0]
        assert version["score"]["sections"]["form"] == "A"

        assert client.post(f"/api/jobs/{corrected}/score/corrections/undo", json={"expectedRevision": 2}).status_code == 200
        assert _said(client, corrected) == (before[0], before[1], "A")
        assert client.post(f"/api/jobs/{corrected}/score/corrections/reset", json={"expectedRevision": 3}).status_code == 200
        assert _said(client, corrected) == before


def test_a_corrected_score_is_read_once_per_change_and_again_after_a_new_draft(tmp_path, monkeypatch) -> None:
    settings = make_settings(tmp_path)
    job_id = create_stem_job(settings)
    reads = []
    view = app.main._score_view_document
    with client_for(settings) as client:
        build(client, job_id)
        assert add(client, job_id, 0, start(0)).status_code == 200
        monkeypatch.setattr(app.main, "_score_view_document", lambda *args: reads.append(args[1]) or view(*args))
        assert _said(client, job_id)[2] == _said(client, job_id)[2] == "A"
        assert reads == [job_id]
        build(client, job_id, force=True)
        reads.clear()
        assert _said(client, job_id)[2] == _said(client, job_id)[2] == "A"
        assert reads == [job_id]


def test_corrections_that_cannot_be_read_leave_the_prediction(tmp_path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_stem_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        before = _said(client, job_id)
        assert add(client, job_id, 0, start(0)).status_code == 200
        with closing(sqlite3.connect(settings.database_path)) as connection:
            connection.execute("UPDATE score_corrections SET payload = '{'")
            connection.commit()
        assert _said(client, job_id) == before
        assert _rows(settings, "SELECT * FROM corrected_score_facts") == []


def test_an_open_comparison_is_read_again_after_a_correction() -> None:
    song = LIBRARY["compositions"][0]["id"]
    result = _run_node(f"""
const asked=[],library={json.dumps(LIBRARY)};
t.setFetch(async url => {{asked.push(String(url));return {{ok:true,status:200,json:async()=>String(url).endsWith("comparison")?{{versions:[]}}:library}}}});
libraryFollows();const early=asked.length;await loadLibrary();asked.length=0;await rereadLibrary();const closed=[...asked];
t.openComparisons.add("{song}");asked.length=0;await rereadLibrary();
console.log(JSON.stringify({{early,closed,open:asked}}));
""")
    assert result == {
        "early": 0, "closed": ["/api/library"], "open": ["/api/library", LIBRARY["compositions"][0]["comparisonUrl"]],
    }
