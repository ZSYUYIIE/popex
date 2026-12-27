"""Drafts that earlier versions of PopEx really made still open, export and take corrections (Cycle 276).

The files hold one song of eight bars, made from sine tones and noise, as the last PopEx of each schema version drafted
it. Documents built by hand for a test have the names and keys of today, so they cannot show what an update breaks.
"""

from __future__ import annotations

import gzip
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from app import db
from app.score_artifacts import SCORE_ARTIFACT_SCHEMA_VERSION, ScoreArtifactValidationError, validate_score_artifact
from test_harmony_api import make_settings
from test_score_corrections import client_for
from test_score_percussion import create_drum_job

FOLDER = Path(__file__).parent / "fixtures" / "old_drafts"
VERSIONS = range(1, SCORE_ARTIFACT_SCHEMA_VERSION)


def _draft(version: int) -> dict:
    return json.loads(gzip.decompress((FOLDER / f"schema-{version:02}.json.gz").read_bytes()))


def test_there_is_a_draft_of_every_earlier_version():
    # When the schema version goes up, keep a draft of the version before: see the README of the folder.
    assert sorted(path.name for path in FOLDER.glob("*.gz")) == [f"schema-{version:02}.json.gz" for version in VERSIONS]
    assert [_draft(version)["schemaVersion"] for version in VERSIONS] == list(VERSIONS)


@pytest.mark.parametrize("version", VERSIONS)
def test_a_draft_of_an_earlier_version_can_be_used(tmp_path, version):
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    draft = {**_draft(version), "jobId": job_id}
    counts = draft["counts"]
    name = f"score/score-document.{'a' * 32}.json"
    path = settings.exports_dir / job_id / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(draft), encoding="utf-8")
    db.update_job(
        settings.database_path, job_id, score_status="completed", score_artifact_file_name=name,
        score_version=draft["pipelineVersion"], score_source_fingerprint=draft["sourceFingerprint"],
        scored_at=draft["createdAt"], score_measure_count=counts["measures"], score_note_count=counts["notes"],
        score_chord_symbol_count=counts["chordSymbols"], score_warning_count=len(draft["warnings"]),
    )
    with client_for(settings) as client:
        url = f"/api/jobs/{job_id}/score"
        opened = client.get(f"{url}/saved?includeMeasures=true")
        assert opened.status_code == 200, opened.text
        notes = [note for measure in opened.json()["measures"] for note in measure["notes"]]
        assert len(notes) == counts["notes"] >= 8
        changed = client.post(f"{url}/corrections", json={
            "expectedRevision": 0, "operation": {"op": "delete_note", "target": {"noteId": notes[3]["id"]}},
        })
        assert changed.status_code == 200, changed.text
        midi = client.get(f"{url}/saved/download?format=midi")
        assert midi.status_code == 200 and midi.content.startswith(b"MThd")
        sheet = client.get(f"{url}/saved/download?format=musicxml")
        assert sheet.status_code == 200, sheet.text
        bars = {bar.get("number") for bar in ET.fromstring(sheet.content).iter("measure")}
        assert len(bars) == counts["measures"]
        assert client.get(f"/jobs/{job_id}/notation").status_code == 200


@pytest.mark.parametrize("change", [
    {"noteCount": 1}, {"id": "vocals"}, {"sourceKinds": ["bass"]}, {"clef": "alto"}, {"name": ""}, {"name": 3}, {"more": 1},
])
def test_parts_that_are_not_those_of_the_notes_are_refused(change):
    draft = _draft(21)
    validate_score_artifact(draft)
    draft["scoreParts"][0].update(change)
    with pytest.raises(ScoreArtifactValidationError, match="scoreParts"):
        validate_score_artifact(draft)
