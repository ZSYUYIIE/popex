"""Files from music programs, messengers and phones are added like any other (Cycle 354)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import re
import shutil
import subprocess

from fastapi.testclient import TestClient
import pytest
import soundfile as sf

from app.config import SUPPORTED_MEDIA_EXTENSIONS, Settings
from app.main import create_app
from app.song_names import suggest_filing

ROOT = Path(__file__).resolve().parents[1]
#: How FFmpeg writes one of each. It has no encoder for AMR, whose frames are written below by hand.
CODECS = {
    ".aif": ["pcm_s16be"], ".aiff": ["pcm_s24be"], ".aifc": ["pcm_s16be", "-f", "aiff"], ".m4b": ["aac", "-f", "ipod"],
    ".caf": ["alac"], ".oga": ["flac", "-f", "ogg"], ".opus": ["libopus", "-ar", "48000"], ".mka": ["flac"], ".mp2": ["mp2"],
    ".wma": ["wmav2"], ".3gp": ["aac"], ".3ga": ["aac", "-f", "3gp"], ".m4v": ["aac", "-f", "mp4"], ".mkv": ["flac"], ".avi": ["mp2"],
}  # fmt: skip


def test_the_page_offers_what_popex_takes() -> None:
    script = (ROOT / "app/static/app.js").read_text(encoding="utf-8")
    page = (ROOT / "app/templates/index.html").read_text(encoding="utf-8")
    known = re.search(r"supportedExtensions=new Set\(\[(.*?)\]\)", script)[1].replace('"', "").split(",")
    offered = re.search(r'id="media-file"[^>]* accept="([^"]*)"', page)[1].split(",")
    assert [f".{ending}" for ending in known] == list(SUPPORTED_MEDIA_EXTENSIONS)
    assert offered == [*SUPPORTED_MEDIA_EXTENSIONS, "audio/*", "video/*"]
    assert len(set(SUPPORTED_MEDIA_EXTENSIONS)) == len(SUPPORTED_MEDIA_EXTENSIONS)


@pytest.mark.parametrize("ending", SUPPORTED_MEDIA_EXTENSIONS)
def test_no_ending_becomes_part_of_the_song(ending: str) -> None:
    assert suggest_filing(f"Harbour Lights{ending}", [])["title"] == "Harbour Lights"


def _added(tmp_path: Path, source: Path) -> dict:
    settings = replace(Settings.from_env(), data_dir=tmp_path / "data")
    with TestClient(create_app(settings, analysis_processor=lambda *_args, **_options: {})) as client:
        with source.open("rb") as file:
            answer = client.post("/api/uploads", files={"file": (source.name, file, "application/octet-stream")})
        assert answer.status_code == 202, answer.text
        return client.get(f"/api/jobs/{answer.json()['id']}").json() | {"folder": settings.exports_dir / answer.json()["id"]}


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs FFmpeg")
@pytest.mark.parametrize("ending", sorted(CODECS))
def test_a_file_of_every_new_kind_is_made_ready(tmp_path: Path, ending: str) -> None:
    source = tmp_path / f"take{ending}"
    made = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=440:duration=2:sample_rate=44100", "-c:a", *CODECS[ending], str(source)],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    if made.returncode:
        pytest.skip(f"this FFmpeg writes no {ending}")
    job = _added(tmp_path, source)
    assert job["preparation"]["status"] == "completed", job
    assert job["source_file_name"].endswith(ending)
    assert sf.info(job["folder"] / "analysis.wav").duration == pytest.approx(2, abs=0.15)


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs FFmpeg")
def test_a_phone_recording_in_amr_is_made_ready(tmp_path: Path) -> None:
    # A frame of 20 ms at 12.2 kbit/s is a header byte and 31 bytes.
    source = tmp_path / "rehearsal.amr"
    source.write_bytes(b"#!AMR\n" + b"".join(b"\x3c" + bytes((7 * index + place) % 256 for place in range(31)) for index in range(100)))
    job = _added(tmp_path, source)
    assert job["preparation"]["status"] == "completed", job
    assert sf.info(job["folder"] / "analysis.wav").duration == pytest.approx(2, abs=0.15)
