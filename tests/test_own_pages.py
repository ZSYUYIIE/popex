"""Other websites can neither read PopEx nor change something in it (Cycle 275)."""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

import pytest

from app.config import Settings
from app.own_pages import comes_from_elsewhere, is_own_name
from test_harmony_api import make_settings
from test_score_corrections import client_for

ROOT = Path(__file__).resolve().parents[1]
SOUND = {"file": ("song.wav", b"RIFF" * 9, "audio/wav")}


@pytest.mark.parametrize("host", [
    "localhost:8000", "127.0.0.1:8000", "[::1]:8000", "192.168.1.20:8000", "[fe80::1]:8000", "my-pc", "my-pc.local:8000",
    "LOCALHOST.", "popex.home.arpa",
])
def test_the_names_of_this_computer_and_its_network(host):
    assert is_own_name(host)


@pytest.mark.parametrize("host", [
    "other.example", "other.example:8000", "localhost.other.example", "127.0.0.1.other.example", "local", "", ":8000", "[broken", "a.local.example",
])
def test_names_that_another_site_could_have(host):
    assert is_own_name(host) is (host == "local")


@pytest.mark.parametrize(("headers", "elsewhere"), [
    ({}, False),  # curl and scripts
    ({"sec-fetch-site": "same-origin"}, False),
    ({"sec-fetch-site": "none"}, False),
    ({"sec-fetch-site": "cross-site"}, True),
    ({"sec-fetch-site": "same-site"}, True),  # another program on another port of this computer
    ({"origin": "http://192.168.1.20:8000", "host": "192.168.1.20:8000"}, False),
    ({"origin": "http://other.example", "host": "192.168.1.20:8000"}, True),
    ({"origin": "http://192.168.1.20:9000", "host": "192.168.1.20:8000"}, True),
    ({"origin": "null", "host": "localhost:8000"}, True),
    ({"origin": "http://[broken", "host": "localhost:8000"}, True),
    # Behind a proxy the names differ, and the browser knows better.
    ({"sec-fetch-site": "same-origin", "origin": "https://popex.example", "host": "localhost:8000"}, False),
])
def test_where_a_change_comes_from(headers, elsewhere):
    assert comes_from_elsewhere("POST", headers) is elsewhere
    assert comes_from_elsewhere("DELETE", headers) is elsewhere
    assert comes_from_elsewhere("GET", headers) is False


def test_another_site_puts_nothing_into_popex(tmp_path):
    with client_for(make_settings(tmp_path)) as client:
        answer = client.post("/api/uploads", files=SOUND, headers={"Sec-Fetch-Site": "cross-site"})
        assert answer.status_code == 403 and "another website" in answer.json()["detail"]
        assert client.get("/api/jobs").json() == []
        assert client.post("/api/uploads", files=SOUND, headers={"Sec-Fetch-Site": "same-origin"}).status_code == 202


def test_another_site_reads_nothing_under_a_name_of_its_own(tmp_path):
    foreign = {"Host": "other.example:8000"}
    with client_for(make_settings(tmp_path)) as client:
        for path in ("/", "/api/jobs", "/static/app.js", "/api/library"):
            answer = client.get(path, headers=foreign)
            assert answer.status_code == 421 and "localhost" in answer.text
        shown = client.get("/", headers={**foreign, "Accept": "text/html,*/*"})
        assert shown.headers["content-type"].startswith("text/plain") and shown.text.startswith("PopEx does not answer")


def test_a_name_of_ones_own_can_be_set(tmp_path, monkeypatch):
    monkeypatch.setenv("POPEX_SERVER_NAMES", " Music.Example.org , ")
    assert Settings.from_env().server_names == ("music.example.org",)
    settings = replace(make_settings(tmp_path), server_names=("music.example.org",))
    with client_for(settings) as client:
        assert client.get("/api/jobs", headers={"Host": "music.example.org"}).status_code == 200
        assert client.get("/api/jobs", headers={"Host": "other.example.org"}).status_code == 421


def test_docker_opens_popex_to_this_computer_only():
    ports = re.search(r"ports:\n((?:\s+[#-].*\n)+)", (ROOT / "docker-compose.yml").read_text(encoding="utf-8")).group(1)
    assert re.findall(r'- "(.*)"', ports) == ["127.0.0.1:8000:8000"]
