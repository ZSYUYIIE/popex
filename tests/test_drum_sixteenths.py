"""Drums are written on sixteenths when the hits show them (Cycle 84)."""

from __future__ import annotations

import copy
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from app.score_artifacts import ScoreArtifactValidationError, validate_score_artifact
from app.score_construction import build_score_document, choose_drum_grid, score_to_midi_bytes, score_to_musicxml_text
from app.score_corrections import CorrectionError, apply_corrections, new_operation, validate_operation
from app.score_pipeline import score_outdated_reason
from midi_reader import read_midi
from test_frontend_score import SUMMARY, _run_node
from test_harmony_api import make_settings
from test_score_corrections import add, build, client_for, hits_of, saved, stored_document
from test_score_percussion import create_drum_job


def hit(beat: float, voice: str = "closed_high_frequency", tempo: float = 100.0, **changes) -> dict:
    return {
        "eventId": f"d{beat:g}", "hitIndex": len(voice), "timeSeconds": beat * 60 / tempo, "strength": 0.7,
        "confidence": 0.8, "sourceKind": "drums", "rawKind": "x", "resolved": True,
        "interpretationPlacement": None, "broadVoice": voice, **changes,
    }


def funk(tempo: float = 100.0, bars: int = 2, **changes) -> list[dict]:
    """Hi-hats on every sixteenth, a kick on 1 and the last sixteenth of beat 1, a snare on 2 and 4."""
    hits = []
    for bar in range(bars):
        hits += [hit(bar * 4 + step / 4, tempo=tempo, **changes) for step in range(16)]
        hits += [hit(bar * 4 + beat, "low_drum", tempo) for beat in (0, 0.75, 2)]
        hits += [hit(bar * 4 + beat, "mid_drum", tempo) for beat in (1, 3)]
    return hits


def document_of(hits: list[dict], tempo: float = 100.0, **options) -> dict:
    return build_score_document([], tempo_bpm=tempo, percussion_hits=hits, **options)


def placed(document: dict) -> list[tuple[float, str]]:
    return [
        (item["quantizedBeat"], item["broadVoice"])
        for measure in document["measures"]
        for item in measure["percussionHits"]
        if item["notation"] == "notated"
    ]


def test_sixteenth_hi_hats_keep_every_stroke() -> None:
    document = document_of(funk())
    assert document["percussionGrid"] == "sixteenth" and document["measureCount"] == 2
    assert len(placed(document)) == 2 * (16 + 3 + 2)
    assert (0.75, "low_drum") in placed(document)
    assert not any("shifted by more than 50ms" in warning for warning in document["warnings"])


def test_the_last_sixteenth_does_not_open_a_new_bar() -> None:
    assert document_of(funk(bars=1))["measureCount"] == 1


@pytest.mark.parametrize(
    "hits",
    [
        [hit(step / 2) for step in range(16)],  # plain eighths
        [hit(step / 2) for step in range(24)] + [hit(3.25), hit(7.75)],  # two stray strokes
        funk(resolved=False, broadVoice="unresolved_percussion"),  # nothing recognised as a drum
    ],
)
def test_without_clear_sixteenths_drums_stay_on_eighths(hits: list[dict]) -> None:
    hits = [item for item in hits if item["broadVoice"] not in ("low_drum", "mid_drum")]
    assert document_of(hits)["percussionGrid"] == "eighth"


def test_double_bass_drums_in_a_fast_song_keep_every_stroke() -> None:
    hits = [hit(step / 4, "low_drum", 180.0) for step in range(32) if step % 4 != 3]
    document = document_of(hits, tempo=180.0)
    assert document["percussionGrid"] == "sixteenth" and len(placed(document)) == 24


def test_unreadably_fast_or_swung_strokes_stay_on_eighths() -> None:
    assert document_of(funk(tempo=210.0), tempo=210.0)["percussionGrid"] == "eighth"
    assert choose_drum_grid(funk(), seconds_per_beat=0.6, swung=True) == "eighth"
    assert choose_drum_grid([], seconds_per_beat=0.6) == "eighth"


def test_exports_write_sixteenths_with_beams_and_separate_midi_strokes() -> None:
    document = document_of(funk(bars=1))
    part = ET.fromstring(score_to_musicxml_text(document)).find("part[@id='P2']")
    hands = [note for note in part.iter("note") if note.findtext("voice") == "1" and note.find("chord") is None]
    assert [note.findtext("type") for note in hands] == ["16th"] * 16
    assert [note.findtext("beam[@number='2']") for note in hands[:4]] == ["begin", "continue", "continue", "end"]
    feet = [note for note in part.iter("note") if note.findtext("voice") == "2"]
    assert [(note.findtext("type"), len(note.findall("dot"))) for note in feet] == [("eighth", 1), ("16th", 0), ("quarter", 0)]
    midi = read_midi(score_to_midi_bytes(document))
    hats = [(tick, status & 0xF0) for tick, status, data in midi.tracks[-1].channel if data[0] == 42]
    # Each stroke ends before the next one starts, also at the same moment.
    assert hats == [(step * 120 + end, 0x80 if end else 0x90) for step in range(16) for end in (0, 120)]


def test_the_saved_score_records_its_drum_grid_from_schema_19(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        details = saved(client, job_id)
    document = stored_document(settings, job_id)
    assert details["percussion"]["gridUnit"] == document["percussion"]["gridUnit"] == "eighth"
    broken = copy.deepcopy(document)
    broken["percussion"]["gridUnit"] = "thirds"
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(broken)
    older = copy.deepcopy(document)
    older["schemaVersion"] = 18
    del older["tonality"]["keyChanges"], older["timing"]["slowerTempoBpm"]
    del older["percussion"]["gridUnit"]
    for grid in older["rhythmGrids"]:
        del grid["strayOnsets"]
    validate_score_artifact(older)
    hits_of(older)[0]["quantizedBeat"] = 0.25
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(older)


def test_corrections_can_use_sixteenths_only_where_the_score_can(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    operation = {"op": "add_hit", "measureIndex": 0, "beat": 0.75, "broadVoice": "low_drum"}
    with client_for(settings) as client:
        build(client, job_id)
        assert add(client, job_id, 0, operation).status_code == 200
        move = {"op": "set_hit_timing", "target": {"eventId": "d_crash_1", "hitIndex": 0}, "measureIndex": 0, "beat": 1.25}
        assert add(client, job_id, 1, move).status_code == 200
        beats = {item["eventId"]: item["quantizedBeat"] for item in hits_of(saved(client, job_id))}
    assert beats["d_crash_1"] == 1.25 and 0.75 in beats.values()
    older = stored_document(settings, job_id)
    older["schemaVersion"] = 18
    del older["percussion"]["gridUnit"]
    _corrected, report = apply_corrections(older, [new_operation(operation), new_operation(move)])
    assert [item["reason"] for item in report["notApplicable"]] == [
        "This score places drums on eighths; draft it again to use sixteenths and triplets."
    ] * 2
    with pytest.raises(CorrectionError):
        validate_operation({**operation, "beat": 0.3})


def test_older_scores_with_drums_are_flagged_and_the_page_says_why() -> None:
    record = {"score_version": "score-pipeline-v25", "score_note_count": 12, "percussion_event_count": 30,
              "transcription_version": "stem-notes-onset-v4"}
    assert score_outdated_reason(record) == "drum-sixteenths"
    assert score_outdated_reason({**record, "percussion_event_count": 0}) != "drum-sixteenths"
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v75"}) != "drum-sixteenths"
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"drum-sixteenths"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "drums could be written on sixteenths" in result["stale"]
