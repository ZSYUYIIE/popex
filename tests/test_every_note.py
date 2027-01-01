"""A long or dense song keeps all of its notes (Cycle 210)."""

from __future__ import annotations

import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import pytest

from app import score_limits, transcription_pipeline
from app.score_construction import build_score_document, score_to_midi_bytes, score_to_musicxml_text
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node


def heard(kind: str, count: int, confidence: float = 0.9) -> transcription_pipeline._DetectorOutput:
    events = tuple({"id": f"{kind}-{index}", "confidence": confidence - (index % 10) / 100} for index in range(count))
    return transcription_pipeline._DetectorOutput(kind, "v", events, (), "stem")


def test_a_song_of_six_thousand_notes_is_written_whole() -> None:
    # Ten minutes of four voices in quarters at 150 BPM: more than one line or one score held before.
    notes = [
        {"id": f"n{beat}-{voice}", "startSeconds": beat * 0.4, "endSeconds": beat * 0.4 + 0.38, "midiNote": 48 + 5 * voice, "confidence": 0.9}
        for beat in range(1500) for voice in range(4)
    ]
    document = build_score_document(notes, tempo_bpm=150.0)
    assert sum(len(bar["notes"]) for bar in document["measures"]) == 6000
    written = ET.fromstring(score_to_musicxml_text(document)).findall(".//note/pitch")
    assert len(written) == 6000 and score_to_midi_bytes(document).startswith(b"MThd")


def test_the_stems_of_a_song_fit_into_one_score(monkeypatch) -> None:
    monkeypatch.setattr(transcription_pipeline, "MAX_HEARD_NOTES", 1000)
    warnings: list[str] = []
    lines = [heard("vocals", 200), heard("bass", 300), heard("other", 500)]
    assert transcription_pipeline._within_the_score(lines, warnings) == lines and not warnings
    kept = transcription_pipeline._within_the_score([*lines[:2], heard("other", 600)], warnings)
    assert [len(output.events) for output in kept] == [200, 300, 500]
    # The faintest of the longest line go, and the rest stay in order.
    assert min(event["confidence"] for event in kept[2].events) > 0.81
    names = [int(event["id"].split("-")[1]) for event in kept[2].events]
    assert names == sorted(names)
    assert warnings == ["This recording has more notes than a score can hold; the 100 faintest were left out."]


def test_the_limits_leave_room_for_half_an_hour() -> None:
    assert score_limits.MAX_LINE_NOTES >= 30 * 400 and score_limits.MAX_HEARD_NOTES >= 30 * 500
    assert score_limits.MAX_LINE_NOTES < score_limits.MAX_HEARD_NOTES < score_limits.MAX_SCORE_NOTES
    assert score_limits.MAX_DRUM_EVENTS >= 30 * 400


def test_a_dense_half_hour_gets_its_printed_score() -> None:
    # Five voices in syncopated notes at 120 BPM: more than the 6 million characters that were allowed once.
    notes = [
        {"id": f"n{beat}-{voice}", "startSeconds": beat * 0.5 + 0.125, "endSeconds": beat * 0.5 + 0.6, "midiNote": 40 + 7 * voice,
         "confidence": 0.9, "sourceKind": ("bass", "other", "vocals")[min(voice, 2)]}
        for beat in range(4000) for voice in range(5)
    ]  # fmt: skip
    written = score_to_musicxml_text(build_score_document(notes, tempo_bpm=120.0))
    assert 6_000_000 < len(written) < score_limits.MAX_MUSICXML_CHARACTERS
    page = (Path(__file__).parents[1] / "app/static/score-notation.js").read_text(encoding="utf-8")
    megabytes = int(re.search(r"const limit = (\d+) \* 1024 \* 1024;", page)[1])
    assert score_limits.MAX_MUSICXML_CHARACTERS < megabytes * 1024 * 1024  # the page reads what PopEx writes


@pytest.mark.parametrize(("notes", "version", "reason"), [
    (2600, "stem-notes-onset-v31", "note-limit"), (1500, "stem-notes-onset-v31", None), (2600, "stem-notes-onset-v32", None),
])
def test_scores_that_may_have_lost_notes_say_so(notes: int, version: str, reason: str | None) -> None:
    record = {"score_version": "score-pipeline-v75", "transcription_version": version, "score_note_count": notes}
    assert score_outdated_reason(record) == reason


def test_the_page_says_what_drafting_again_brings() -> None:
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"note-limit"}}}})}}));
""")["html"]
    assert "a long or dense song could lose its softest ones" in page
