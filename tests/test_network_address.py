"""PopEx says where a tablet finds it, and only when it can."""

from __future__ import annotations

import json
from pathlib import Path
import socket

from fastapi.testclient import TestClient
import pytest

from app import network_address
from app.config import Settings
from app.main import create_app
from dataclasses import replace

from test_frontend_score import _run_node

PAGE = (Path(__file__).resolve().parents[1] / "app/templates/index.html").read_text(encoding="utf-8")


@pytest.fixture
def one_address(monkeypatch: pytest.MonkeyPatch) -> None:
    """A computer whose address in the network is one that every test machine can listen on."""
    monkeypatch.setattr(network_address, "own_address", lambda: "127.0.0.1")
    monkeypatch.setattr(network_address, "in_a_container", lambda: False)


def test_an_open_port_is_named_and_a_closed_one_is_not(one_address: None) -> None:
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]
        assert network_address.address_for_others(port) == f"http://127.0.0.1:{port}"
    assert network_address.address_for_others(port) is None


def test_inside_a_container_no_address_is_named(one_address: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(network_address, "in_a_container", lambda: True)
    with socket.create_server(("127.0.0.1", 0)) as server:
        assert network_address.address_for_others(server.getsockname()[1]) is None


def test_without_a_network_there_is_no_address(monkeypatch: pytest.MonkeyPatch) -> None:
    class Offline:
        def __init__(self, *_kind: object) -> None: ...
        def __enter__(self) -> Offline:
            return self

        def __exit__(self, *_error: object) -> None: ...
        def connect(self, _address: object) -> None:
            raise OSError("Network is unreachable")

    monkeypatch.setattr(network_address.socket, "socket", Offline)
    assert network_address.own_address() is None


def test_the_api_answers_for_the_port_it_was_asked_on(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    asked = []
    monkeypatch.setattr("app.main.address_for_others", lambda port: asked.append(port) or "http://192.168.1.23:8000")
    monkeypatch.setattr("app.main.in_a_container", lambda: False)
    with TestClient(create_app(replace(Settings.from_env(), data_dir=tmp_path))) as client:
        assert client.get("/api/network").json() == {"address": "http://192.168.1.23:8000", "container": False}
    assert asked == [80]


def said(network: object) -> dict[str, str]:
    return _run_node(f"""
sayNetwork({json.dumps(network)});
console.log(JSON.stringify({{note:element("#network-note").innerHTML,state:element("#workspace-state").innerHTML}}));
""")


def test_the_page_says_where_a_tablet_finds_it_and_what_others_can_do() -> None:
    result = said({"address": "http://192.168.1.23:8000", "container": False})
    assert "<strong>http://192.168.1.23:8000</strong>" in result["note"]
    assert "everyone in this network can listen to, change and delete your recordings" in result["note"]
    assert result["state"] == '<a href="#network-note">Open to your network</a>'


def test_a_closed_popex_keeps_the_words_of_the_page() -> None:
    assert said({"address": None, "container": False}) == {"note": "", "state": ""}
    assert "--host 0.0.0.0" in PAGE and "do it only at home" in PAGE and "Runs on your computer" in PAGE
    assert "docker-compose.yml" in said({"address": None, "container": True})["note"]


def test_only_an_address_is_ever_shown() -> None:
    assert said({"address": "http://<img src=x>", "container": False}) == {"note": "", "state": ""}
