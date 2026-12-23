"""A musician can choose 12/8: bars of four beats of three eighths (cycle 63)."""

from __future__ import annotations

import copy
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import db
from app.audio_chords import recognize_chords
from app.beat_grid import BeatGrid, pair_compound_bars
from app.main import create_app
from app.score_api import score_compound, score_evidence_warnings, score_meter
from app.score_artifacts import ScoreArtifactValidationError, load_score_artifact, validate_score_artifact
from app.score_construction import ScoreConstructionError, build_score_document, score_to_midi_bytes, score_to_musicxml_text
from app.score_pipeline import score_time_signature
from app.score_sources import validate_meter_request
from test_audio_chords_pipeline import write_analysis_audio
from test_compound_chords import EIGHTH, per_half, six_eight_song
from test_frontend_score import SUMMARY, _run_node
from test_harmony_api import create_job, make_settings


def six_eight_grid(bars: int = 8, beat: float = 0.5) -> BeatGrid:
    times = [index * beat for index in range(bars * 3 + 1)]
    return BeatGrid(
        times, meter=3, mode="steady", tempo_bpm=60 / beat, bar_phase_source="drums",
        bar_phase_confidence=0.8, onset_shift_seconds=0.0, tracked_beats=len(times),
    )


def test_chord_changes_choose_which_six_eight_bar_starts_a_twelve_eight_bar():
    grid = six_eight_grid()
    bar = 1.5  # seconds per 6/8 bar
    # Chords change on 6/8 bars 1, 3, 5, 7 (counting from 0): the second of each pair.
    paired, source = pair_compound_bars(grid, [bar * index for index in (1, 3, 5, 7)])
    assert source == "chords" and paired.meter == 6
    assert paired.times[0] == pytest.approx(-bar) and paired.times[6] == pytest.approx(bar)
    assert (len(paired.times) - 1) % 6 == 0
    on_time, source = pair_compound_bars(grid, [bar * index for index in (2, 4, 6)])
    assert source == "chords" and on_time.times[0] == 0.0 and on_time.times[6] == pytest.approx(2 * bar)
    _unknown, source = pair_compound_bars(grid, [])
    assert source == "none"
    _tied, source = pair_compound_bars(grid, [bar, 2 * bar])
    assert source == "none"
    # Changes between bar lines say nothing about the pairing.
    assert pair_compound_bars(grid, [bar * 1.5, bar * 3.5])[1] == "none"
    with pytest.raises(ValueError):
        pair_compound_bars(
            BeatGrid([0.0, 0.5, 1.0, 1.5, 2.0], meter=4, mode="steady", tempo_bpm=120, bar_phase_source="none",
                     bar_phase_confidence=None, onset_shift_seconds=0.0, tracked_beats=5)
        )


def test_choosing_twelve_eight_makes_bars_of_six_compound_beats():
    assert validate_meter_request("12/8") == "12/8"
    beats = [index * 0.5 for index in range(48)]
    analysis = {"timing": {"beatsSeconds": beats, "meter": 4, "meterConfidence": 0.9}}
    raw = {"percussionEvents": [], "pitchedNoteEvents": []}
    assert score_meter(analysis, raw, "12/8") == (6, "musician", None)
    assert score_compound(analysis, raw, beats_per_measure=6, meter_source="musician", request="12/8") == "eighth"
    assert score_time_signature({"timing": {"beatsPerMeasure": 6, "compound": True}}) == "12/8"
    assert score_time_signature({"timing": {"beatsPerMeasure": 6, "compound": False}}) == "6/4"


def test_a_twelve_eight_bar_changes_chord_on_its_third_dotted_quarter():
    # Two 6/8-sized halves per 12/8 bar: chords change on the bar line and halfway.
    halves = [("C", "C"), ("Am", "Am"), ("F", "G"), ("C", "C")] * 2
    accompaniment, bass, beats = six_eight_song(halves)
    result = recognize_chords(beats, meter=6, accompaniment=accompaniment, bass=bass, compound=True)
    assert per_half(result) == [symbol for pair in halves for symbol in pair]


def _twelve_eight_document(compound: bool = True) -> dict:
    notes = [
        {"id": f"n{i}", "startSeconds": i * 3 * EIGHTH, "endSeconds": (i + 0.9) * 3 * EIGHTH, "midiNote": 60 + i,
         "confidence": 0.9}
        for i in range(4)
    ]
    document = build_score_document(notes, tempo_bpm=150.0, beats_per_measure=6)
    document["compound"] = compound
    return document


def test_exports_write_twelve_eight_and_a_dotted_quarter_tempo():
    root = ET.fromstring(score_to_musicxml_text(_twelve_eight_document()))
    assert (root.findtext(".//time/beats"), root.findtext(".//time/beat-type")) == ("12", "8")
    assert root.find(".//metronome/beat-unit-dot") is not None
    assert root.findtext(".//metronome/per-minute") == "100"
    assert b"\xff\x58\x04" + bytes((12, 3, 36, 8)) in score_to_midi_bytes(_twelve_eight_document())
    plain = ET.fromstring(score_to_musicxml_text(_twelve_eight_document(compound=False)))
    assert (plain.findtext(".//time/beats"), plain.findtext(".//time/beat-type")) == ("6", "4")
    four = build_score_document([], tempo_bpm=100.0, beats_per_measure=4)
    with pytest.raises(ScoreConstructionError):
        score_to_musicxml_text({**four, "compound": True})


def test_slow_six_eight_suggests_twelve_eight():
    def notes_for(tempo, source="drums-and-bass", meter=3):
        evidence = {
            "tempoConfidence": 0.9, "meterConfidence": 0.9, "meterSource": source, "percussionEventCount": 0,
            "beatGrid": None, "tempoBpm": tempo, "beatsPerMeasure": meter, "compound": True, "tempoStable": True,
        }
        return score_evidence_warnings({"warnings": []}, evidence, single_draft_part_warning=False)

    assert any("as 12/8" in warning for warning in notes_for(90.0))  # dotted quarter 60
    assert not any("as 12/8" in warning for warning in notes_for(150.0))  # dotted quarter 100
    assert not any("as 12/8" in warning for warning in notes_for(90.0, source="musician"))
    twelve = notes_for(90.0, source="musician", meter=6)
    assert any("written in 12/8" in warning and "half a bar" in warning for warning in twelve)


def test_drafting_in_twelve_eight_saves_schema_16(tmp_path: Path):
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        choice = client.put(f"/api/jobs/{job_id}/score/meter", json={"meter": "12/8"})
        assert choice.status_code == 200 and "12/8" in choice.json()["options"]
        assert client.post(f"/api/jobs/{job_id}/draft").status_code == 202
        job = client.get(f"/api/jobs/{job_id}").json()
    assert job["score"]["status"] == "completed"
    record = db.get_job(settings.database_path, job_id)
    assert record["score_time_signature"] == "12/8"
    document = load_score_artifact(job_id, settings, artifact_file_name=record["score_artifact_file_name"])
    assert document["schemaVersion"] == 24
    assert (document["timing"]["beatsPerMeasure"], document["timing"]["compound"]) == (6, True)
    assert document["sources"]["meter"] == "12/8"
    assert any("written in 12/8" in warning for warning in document["warnings"])
    older = copy.deepcopy(document)
    older["schemaVersion"] = 15
    older["percussion"].pop("gridUnit")  # from schema 19
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(older)  # schema 15 allows compound bars of three beats only


def test_the_page_shows_twelve_eight_and_offers_it():
    detail = {
        "available": True, "createdAt": SUMMARY["createdAt"], "layers": {}, "counts": {}, "warnings": [],
        "timing": {"tempoBpm": 90, "beatsPerMeasure": 6, "compound": True, "meterSource": "musician"},
        "measures": [],
    }
    score = {**SUMMARY, "meterChoice": {"meter": "12/8", "options": ["auto", "3/4", "4/4", "6/8", "12/8"],
                                        "settingsUrl": "/api/jobs/t/score/meter"}}
    result = _run_node(
        f"""
t.setDetail("t", {json.dumps(detail)});
console.log(JSON.stringify({{html:t.renderScore({{id:"t",score:{json.dumps(score)}}}),
  facts:t.renderDraft({{id:"t",score:{json.dumps(score)},draft:{{canStart:true,running:false}}}})}}));
"""
    )
    html = result["html"]
    assert "<dd>12/8 <span>your choice</span></dd>" in result["facts"] and "60 BPM <span>dotted quarter</span>" in result["facts"]
    assert '<option value="12/8" selected>12/8</option>' in html
