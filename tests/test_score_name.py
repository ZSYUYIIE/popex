"""A downloaded score carries the song's name (Cycle 157)."""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from urllib.parse import unquote

import pytest

from app import db
from app.score_name import content_disposition, file_name, score_title
from test_harmony_api import make_settings
from test_score_corrections import build, client_for
from test_score_percussion import create_drum_job


@pytest.mark.parametrize(("record", "song", "title"), [
    ({"title": "Fast One"}, None, "Fast One"),
    ({"title": "", "original_filename": "demo take.final.wav"}, None, "demo take.final"),
    ({"title": None, "original_filename": None}, None, "Draft score"),
    ({"title": "a\nb\t\u202ec\u0000 d"}, None, "a b c d"),
    ({"title": "audio_final2", "version_label": "live in Oslo"}, {"title": "Midnight Train"}, "Midnight Train (live in Oslo)"),
    ({"title": "audio_final2", "version_label": None}, {"title": "Midnight Train"}, "Midnight Train"),
    ({"title": "x" * 500}, None, "x" * 160),
])
def test_the_library_names_a_song_better_than_its_file(record, song, title) -> None:
    assert score_title(record, song) == title


@pytest.mark.parametrize(("title", "details", "name"), [
    ("Fast One", (), "Fast One.musicxml"),
    ("AC/DC: What? \"Live\"", ("Melody", "for Trumpet in B♭"), "AC DC What Live - Melody - for Trumpet in B♭.musicxml"),
    ("../../etc/passwd", (), "etc passwd.musicxml"),
    ("CON", (), "Draft score CON.musicxml"),
    ("...", (), "Draft score.musicxml"),
    ("夜に駆ける", (), "夜に駆ける.musicxml"),
])
def test_every_system_can_store_the_file(title, details, name) -> None:
    assert file_name(title, "musicxml", *details) == name


def test_a_long_name_keeps_its_ending() -> None:
    name = file_name("y" * 300, "mid", "original prediction")
    assert name.endswith(".mid") and len(name) == 104


def test_the_header_is_safe_and_keeps_every_letter() -> None:
    assert content_disposition("Fast One.mid") == 'attachment; filename="Fast One.mid"'
    header = content_disposition("Café – ünd.mid")
    assert 'filename="Cafe und.mid"' in header and unquote(header.split("filename*=UTF-8''")[1]) == "Café – ünd.mid"
    japanese = content_disposition("夜に駆ける.mid")
    assert 'filename="Draft score.mid"' in japanese and header.isascii() and japanese.isascii()


def _midi_name(content: bytes) -> str:
    at = content.index(b"MTrk") + 8
    assert content[at : at + 3] == b"\x00\xff\x03"
    return content[at + 4 : at + 4 + content[at + 3]].decode("utf-8")


def test_downloads_are_named_inside_and_out(tmp_path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    base = f"/api/jobs/{job_id}/score/saved/download"
    with client_for(settings) as client:
        build(client, job_id)
        db.update_job(settings.database_path, job_id, title="Tom & Jérry <3")
        whole = client.get(f"{base}?format=musicxml")
        root = ET.fromstring(whole.content)
        # The order the MusicXML schema asks for: the work before who made the file.
        assert [child.tag for child in root][:4] == ["work", "identification", "credit", "part-list"]
        assert root.findtext("work/work-title") == "Tom & Jérry <3"
        assert 'filename="Tom & Jerry 3.musicxml"' in whole.headers["content-disposition"]
        assert _midi_name(client.get(f"{base}?format=midi").content) == "Tom & Jérry <3"
        drums = client.get(f"{base}?format=musicxml&part=drums&view=original")
        assert 'filename="Tom & Jerry 3 - Drum kit - original prediction.musicxml"' in drums.headers["content-disposition"]
        # Filed in the library, the song's own name counts.
        song = client.post("/api/compositions", json={"title": "Midnight Train"}).json()
        client.put(f"/api/jobs/{job_id}/version", json={"arrangementId": song["arrangementId"], "label": "live", "kind": "live"})
        assert 'filename="Midnight Train (live).json"' in client.get(f"{base}?format=json").headers["content-disposition"]


def test_a_long_midi_title_is_cut_between_letters(tmp_path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        db.update_job(settings.database_path, job_id, title="夜" * 100)
        assert _midi_name(client.get(f"/api/jobs/{job_id}/score/saved/download?format=midi").content) == "夜" * 40


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="needs the MusicXML 3.1 schema")
def test_the_titled_file_is_valid_musicxml(tmp_path) -> None:
    from lxml import etree

    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        content = client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml").content
    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    assert schema.validate(etree.fromstring(content)), schema.error_log
