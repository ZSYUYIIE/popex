"""A recording is named by the title in its file, and by the musician before anything else."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import shutil
import subprocess
from typing import Any
import wave

from fastapi.testclient import TestClient
import pytest

from app import db
from app.file_tags import recording_name, tags_of
from app.song_names import suggest_filing
from app.main import create_app
from app.media import MediaResult, prepare_source, process_upload
from test_harmony_api import make_settings

JOB = "a" * 32
HARBOUR = {"title": "Quiet Harbour", "artist": "The Test Band"}


def folder_of_job(tmp_path: Path) -> tuple[Any, Path]:
    config = replace(make_settings(tmp_path), audio_analysis_enabled=False, ffmpeg_binary="ffmpeg", ffprobe_binary="ffprobe")
    (config.exports_dir / JOB).mkdir(parents=True)
    return config, config.exports_dir / JOB


def probed(tags=None, *, form="mp3", stream=None) -> dict:
    return {"format": {"format_name": form, **({"tags": tags} if tags else {})}, "streams": [{"codec_type": "audio", "tags": stream or {}}]}


def test_the_title_and_the_artist_are_read_wherever_a_format_keeps_them() -> None:
    assert tags_of(probed(HARBOUR)) == HARBOUR
    assert tags_of(probed({"title": "Quiet Harbour", "ARTIST": "The Test Band"}, form="matroska,webm")) == HARBOUR
    assert tags_of(probed(form="ogg", stream={"TITLE": "Quiet Harbour", "Artist": "The Test Band"})) == HARBOUR
    assert tags_of(probed()) == {} == tags_of({})


def test_the_name_of_a_sound_track_in_a_video_is_no_song() -> None:
    assert tags_of(probed(form="matroska,webm", stream={"title": "Stereo"})) == {}


@pytest.mark.parametrize("text", [
    "", "  \n", "Track 03", "track3", "AudioTrack 07", "Titel 5", "Unknown Artist", "<unknown>", "Untitled", "Various Artists",
    "ÎÒµÄ", "\u0083\u0082\u0083\u0093", "a\ufffd", 7, None,
])
def test_placeholders_and_garbled_text_are_no_names(text) -> None:
    assert tags_of(probed({"title": text, "artist": text})) == {}


@pytest.mark.parametrize("text", ["1999", "99 Luftballons", "Track of My Tears", "Éléa", "Für Elise", "月亮代表我的心", "Ночь", "Unknown Pleasures"])
def test_real_titles_are_kept(text) -> None:
    assert tags_of(probed({"title": text}))["title"] == text


def test_a_title_is_one_line_of_a_sensible_length() -> None:
    assert tags_of(probed({"title": " Quiet\r\nHarbour \x00"}))["title"] == "Quiet Harbour"
    assert len(tags_of(probed({"title": "la " * 500}))["title"]) <= 200


@pytest.mark.parametrize(("file_name", "title", "name"), [
    ("03 Track 3.mp3", "Quiet Harbour", "Quiet Harbour"),
    ("03 Track 3.mp3", None, "03 Track 3"),
    ("Yellow (Live in Osaka).mp3", "Yellow", "Yellow (Live in Osaka)"),
    ("Yellow - Acoustic.mp3", "Yellow", "Yellow (Acoustic)"),
    ("Yellow (Live in Osaka).mp3", "Yellow (Live)", "Yellow (Live)"),
    ("Oasis - Live Forever.mp3", "Live Forever", "Live Forever"),
    ("", None, "Uploaded media"),
])
def test_only_what_the_title_does_not_say_comes_from_the_file_name(file_name, title, name) -> None:
    assert recording_name(file_name, {"title": title} if title else {}) == name


@pytest.mark.parametrize(("name", "artist", "title", "credits"), [
    ("Quiet Harbour", "The Test Band", "Quiet Harbour", "The Test Band"),
    ("Test Band - Quiet Harbour", "The Test Band", "Quiet Harbour", "Test Band"),
    ("Quiet Harbour - The Test Band", "The Test Band", "Quiet Harbour", "The Test Band"),
    ("Suite: Morning", "The Test Band", "Suite: Morning", "The Test Band"),
    ("03 - Quiet Harbour", None, "Quiet Harbour", None),
    ("03. The Test Band - Quiet Harbour", None, "Quiet Harbour", "The Test Band"),
    ("99 Luftballons", None, "99 Luftballons", None),
    ("1-800-273-8255", None, "1-800-273-8255", None),
])
def test_the_library_suggests_the_artist_of_the_file(name, artist, title, credits) -> None:
    found = suggest_filing(name, artist=artist)
    assert (found["title"], found["credits"]) == (title, credits)


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs FFmpeg")
@pytest.mark.parametrize("ending", ["mp3", "flac", "ogg", "m4a", "wav", "webm", "mp4", "mov"])
def test_real_files_name_their_recording(tmp_path: Path, ending: str) -> None:
    config, folder = folder_of_job(tmp_path)
    sound = ["-c:a", "libopus", "-ar", "48000"] if ending == "webm" else []
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=440:duration=1", *sound, "-metadata", "title=Quiet Harbour",
         "-metadata", "artist=The Test Band", str(folder / f"source.{ending}")], check=True,
    )
    result = process_upload(JOB, f"source.{ending}", f"03 Track 3.{ending}", config, lambda *_: None, lambda _: None)
    assert (result.title, result.uploader) == ("Quiet Harbour", "The Test Band")


def test_a_link_keeps_the_name_it_came_with(tmp_path: Path, monkeypatch) -> None:
    config, folder = folder_of_job(tmp_path)
    (folder / "source.mp3").write_bytes(b"x")
    monkeypatch.setattr("app.media.probe_media", lambda *_: {
        "duration_seconds": 1.0, "format_name": "mp3", "sample_rate": 44100, "channel_count": 2, "tags": HARBOUR,
    })
    monkeypatch.setattr("app.media.normalize_audio", lambda _source, target, _settings: target.write_bytes(b"x"))
    result = prepare_source(
        job_id=JOB, source_path=folder / "source.mp3", title="A video", uploader="A channel", settings=config,
        stage_callback=lambda *_: None, progress_callback=lambda _: None, metadata_extra={"source_type": "url"},
    )
    assert (result.title, result.uploader) == ("A video", "A channel")


def prepared(title: str) -> MediaResult:
    return MediaResult(
        title=title, uploader="The Test Band", duration_seconds=1.0, source_format="wav", sample_rate=44100, channel_count=1,
        source_file_name="source.wav", normalized_file_name="analysis.wav", files=(),
    )


@pytest.mark.parametrize(("renamed", "expected"), [(None, "Quiet Harbour"), ("Midnight Train", "Midnight Train")])
def test_a_name_given_while_the_file_is_prepared_stays(tmp_path: Path, renamed, expected) -> None:
    config = replace(make_settings(tmp_path), audio_analysis_enabled=False, ffmpeg_binary="ffmpeg", ffprobe_binary="ffprobe")

    def processor(job_id, *_rest):
        if renamed:  # the musician is quicker than the preparation
            db.update_job(config.database_path, job_id, title=renamed)
        return prepared("Quiet Harbour")

    song = tmp_path / "03 Track 3.wav"
    with wave.open(str(song), "wb") as sound:
        sound.setparams((1, 2, 8000, 0, "NONE", ""))
        sound.writeframes(b"\0\0" * 800)
    with TestClient(create_app(settings=config, upload_processor=processor)) as client:
        added = client.post("/api/uploads", files={"file": (song.name, song.read_bytes(), "audio/wav")})
        assert added.status_code < 300, added.text
        job = client.get(f"/api/jobs/{added.json()['id']}").json()
        assert (job["title"], job["uploader"], job["original_filename"]) == (expected, "The Test Band", "03 Track 3.wav")
        entry = client.get("/api/library").json()["unassigned"][0]
        assert (entry["suggestion"]["title"], entry["suggestion"]["credits"]) == (expected, "The Test Band")


def test_the_channel_of_a_link_is_not_the_artist(tmp_path: Path) -> None:
    config = make_settings(tmp_path)
    with TestClient(create_app(settings=config)) as client:
        db.create_job(config.database_path, JOB, source_type="url", source_url="https://www.youtube.com/watch?v=abc")
        db.update_job(config.database_path, JOB, title="Quiet Harbour", uploader="Lyrics Channel")
        assert client.get("/api/library").json()["unassigned"][0]["suggestion"]["credits"] is None
