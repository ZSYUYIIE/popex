"""A malformed request is refused with a reason, not with a server error (Cycle 288)."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.library import LibraryError, clean_recording_name
from app.main import create_app
from test_harmony_api import make_settings

HALF = "\ud83c"  # the first half of an emoji
JSON = {"content-type": "application/json"}
WAYS = {
    "a file where JSON belongs": {"files": {"file": ("song.wav", b"\xff\xfe\x00", "audio/wav")}},
    "bytes that are no text": {"content": b"\xff\xfe{", "headers": JSON},
    "a number that is none": {"content": b'{"url": NaN, "title": NaN}', "headers": JSON},
    "half an emoji for everything": {"half": True},
    "a field with half an emoji as its name": {"content": json.dumps({HALF: 1}).encode(), "headers": JSON},
    "endless nesting": {"content": b"[" * 100_000, "headers": JSON},
}


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory):
    with TestClient(create_app(make_settings(tmp_path_factory.mktemp("malformed"))), raise_server_exceptions=False) as client:
        yield client


@pytest.mark.parametrize("way", WAYS)
def test_every_address_that_takes_json_refuses_with_a_reason(client: TestClient, way: str) -> None:
    schema = client.app.openapi()
    asked = 0
    for path, methods in schema["paths"].items():
        for method, operation in methods.items():
            body = operation.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema", {})
            if "$ref" not in body:
                continue
            sent = dict(WAYS[way])
            if sent.pop("half", False):
                fields = schema["components"]["schemas"][body["$ref"].rsplit("/", 1)[-1]].get("properties", {})
                sent = {"content": json.dumps({name: HALF for name in fields}).encode(), "headers": JSON}
            response = client.request(method, path.replace("{", "").replace("}", ""), **sent)
            assert 400 <= response.status_code < 500, (method, path, response.text[:200])
            assert response.json()["detail"], (method, path)
            asked += 1
    assert asked >= 15


def test_the_answer_names_the_field_and_not_what_was_sent(client: TestClient) -> None:
    response = client.put("/api/jobs/0/score/tempo", json={"tempo": "my secret"})
    assert response.status_code == 422 and "my secret" not in response.text
    assert response.json()["detail"][0]["loc"] == ["body", "tempo"]


def test_a_name_with_half_an_emoji_is_refused() -> None:
    with pytest.raises(LibraryError, match="half a character"):
        clean_recording_name(f"Song {HALF}")
    assert clean_recording_name("Song \U0001f3b5") == "Song \U0001f3b5"
