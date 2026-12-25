"""A 6/8 bar can change chord on its second dotted quarter (cycle 61)."""

from __future__ import annotations

import copy
import json
import os
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import db
from app.audio_chords import AudioChordsError, recognize_chords
from app.main import create_app
from app.score_artifacts import (
    ScoreArtifactValidationError,
    _validate_chord_changes,
    load_score_artifact,
    validate_score_artifact,
)
from app.score_construction import build_score_document, score_to_musicxml_text
from app.score_pipeline import _map_harmony
from test_audio_chords import SR, drums, tone
from test_audio_chords_pipeline import write_analysis_audio
from test_frontend_score import SUMMARY, _run_node
from test_harmony_api import create_job, make_settings
from test_seventh_chords import QUALITIES, split

BEAT = 0.4  # a quarter note of 6/8 at a dotted quarter of 100 per minute
EIGHTH = BEAT / 2


def six_eight_song(bars: list[tuple[str, str]], *, chord_level: float = 0.15, bass_level: float = 0.3):
    """Accompaniment and bass, each bar two dotted quarters ``(first, second)``."""
    parts, basses = [], []
    for halves in bars:
        for symbol in halves:
            root, quality = split(symbol)
            seconds = 3 * EIGHTH
            parts.append(
                sum(tone(60 + (root + step) % 12, seconds, level=chord_level) for step in QUALITIES[quality]).astype(
                    "float32"
                )
            )
            basses.append(tone(36 + root, seconds, level=bass_level))
    beats = [index * BEAT for index in range(len(bars) * 3 + 1)]
    return np.concatenate(parts), np.concatenate(basses), beats


def per_half(result: dict) -> list[str]:
    """The chords heard on each dotted quarter, ``"G"`` or ``"A/G"`` when mixed."""
    per_eighth: list[str | None] = []
    for segment in result["segments"]:
        per_eighth += [segment["symbol"]] * segment["beats"]
    return [
        "/".join(sorted({str(symbol) for symbol in per_eighth[index : index + 3]}))
        for index in range(0, len(per_eighth), 3)
    ]


BARS = [("D", "D"), ("G", "A"), ("Bm", "G"), ("A", "A")] * 2


@pytest.mark.parametrize("source", ["stems", "mix"])
def test_a_change_on_the_second_dotted_quarter_is_heard(source):
    accompaniment, bass, beats = six_eight_song(BARS)
    if source == "stems":
        result = recognize_chords(beats, meter=3, accompaniment=accompaniment, bass=bass, compound=True)
    else:
        mix = accompaniment + bass + drums(len(accompaniment) / SR)
        result = recognize_chords(beats, meter=3, mix=mix, compound=True)
    assert result["beats"] == len(BARS) * 6  # counted in eighths
    assert per_half(result) == [symbol for halves in BARS for symbol in halves]


def test_bars_of_three_quarter_beats_cannot_split_on_the_dotted_quarter():
    # The same audio read as 3/4 changes only on quarter-note beats, so the
    # change lands one eighth early or late, or is not heard.
    accompaniment, bass, beats = six_eight_song(BARS)
    result = recognize_chords(beats, meter=3, accompaniment=accompaniment, bass=bass)
    on_eighths = []
    for segment in result["segments"]:
        on_eighths += [segment["symbol"]] * (2 * segment["beats"])
    halves = [on_eighths[index : index + 3] for index in range(0, len(on_eighths), 3)]
    assert any(len(set(half)) > 1 for half in halves)


def test_one_chord_per_bar_stays_one_chord_in_six_eight():
    bars = [("D", "D"), ("G", "G"), ("A", "A"), ("D", "D")] * 2
    accompaniment, bass, beats = six_eight_song(bars)
    result = recognize_chords(beats, meter=3, accompaniment=accompaniment, bass=bass, compound=True)
    assert [segment["symbol"] for segment in result["segments"]] == ["D", "G", "A", "D", "G", "A", "D"]


def test_compound_recognition_needs_bars_of_three_beats():
    accompaniment, bass, _beats = six_eight_song(BARS)
    with pytest.raises(AudioChordsError):
        recognize_chords([i * 0.5 for i in range(20)], meter=4, accompaniment=accompaniment, bass=bass, compound=True)


def _segment(seg_id: str, start: float, end: float, symbol: str | None) -> dict:
    return {
        "id": seg_id,
        "rawStartSeconds": start,
        "rawEndSeconds": end,
        "unresolved": symbol is None,
        "primaryCandidate": None if symbol is None else {"symbol": symbol, "confidence": 0.8},
    }


def test_a_six_eight_bar_splits_on_beat_one_and_a_half():
    bar = 3 * BEAT
    segments = [_segment("g", 0.0, bar / 2, "G"), _segment("a", bar / 2, bar, "A")]
    measures = [{"startSeconds": 0.0, "endSeconds": bar}]
    stats = _map_harmony(measures, segments, seconds_per_beat=BEAT, beats_per_measure=3, compound=True)
    assert measures[0]["chordChanges"] == [{"beat": 0.0, "symbol": "G"}, {"beat": 1.5, "symbol": "A"}]
    assert stats["split"] == 1
    waltz = [{"startSeconds": 0.0, "endSeconds": bar}]
    _map_harmony(waltz, segments, seconds_per_beat=BEAT, beats_per_measure=3)
    assert (waltz[0]["chordSymbol"], waltz[0]["chordChanges"]) == (None, [])  # 3/4 still never splits


def _evidence(*entries):
    return [
        {"segmentId": f"s{i}", "startBeat": start, "endBeat": end, "symbol": symbol,
         "confidence": 0.8, "unresolved": False}
        for i, (symbol, start, end) in enumerate(entries)
    ]


def test_saved_six_eight_changes_sit_on_the_dotted_quarter():
    harmony = _evidence(("G", 0.0, 1.5), ("A", 1.5, 3.0))
    ok = {"chordChanges": [{"beat": 0.0, "symbol": "G"}, {"beat": 1.5, "symbol": "A"}]}
    _validate_chord_changes(ok, harmony, 3, "m", compound=True)
    with pytest.raises(ScoreArtifactValidationError):
        _validate_chord_changes(ok, harmony, 3, "m")  # a 3/4 bar has no middle
    on_beat_two = {"chordChanges": [{"beat": 0.0, "symbol": "G"}, {"beat": 1.0, "symbol": "A"}]}
    with pytest.raises(ScoreArtifactValidationError):
        _validate_chord_changes(on_beat_two, harmony, 3, "m", compound=True)


def test_drafting_in_six_eight_saves_schema_15_changes_and_rejects_them_earlier(tmp_path: Path):
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        assert client.put(f"/api/jobs/{job_id}/score/meter", json={"meter": "6/8"}).status_code == 200
        assert client.post(f"/api/jobs/{job_id}/draft").status_code == 202
    record = db.get_job(settings.database_path, job_id)
    document = load_score_artifact(job_id, settings, artifact_file_name=record["score_artifact_file_name"])
    assert document["schemaVersion"] == 27 and document["timing"]["compound"] is True
    assert document["layers"]["chordSymbols"] != "omitted"

    split_bar = copy.deepcopy(document)
    measure = split_bar["measures"][0]
    if measure["chordSymbol"] is not None:
        split_bar["counts"]["chordSymbols"] -= 1
    measure["chordSymbol"] = None
    measure["harmony"] = [{**entry, "others": []} for entry in _evidence(("G", 0.0, 1.5), ("A", 1.5, 3.0))]
    measure["chordChanges"] = [{"beat": 0.0, "symbol": "G"}, {"beat": 1.5, "symbol": "A"}]
    validate_score_artifact(split_bar)
    older = copy.deepcopy(split_bar)
    older["schemaVersion"] = 14
    older["percussion"].pop("gridUnit")  # from schema 19
    for entry in (entry for bar in older["measures"] for entry in bar["harmony"]):
        del entry["others"]  # from schema 27
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(older)
    waltz = copy.deepcopy(split_bar)
    waltz["timing"]["compound"] = False
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(waltz)


def _six_eight_bar(changes):
    notes = [
        {"id": f"n{i}", "startSeconds": i * EIGHTH, "endSeconds": (i + 0.9) * EIGHTH, "midiNote": 60 + i,
         "confidence": 0.9}
        for i in range(6)
    ]
    document = build_score_document(notes, tempo_bpm=60 / BEAT, beats_per_measure=3)
    document["compound"] = True
    document["measures"][0]["chordChanges"] = changes
    document["measures"][0]["chordSymbol"] = None
    return document


def test_musicxml_puts_the_second_chord_before_the_note_it_sounds_with():
    document = _six_eight_bar([{"beat": 0.0, "symbol": "G"}, {"beat": 1.5, "symbol": "A"}])
    measure = ET.fromstring(score_to_musicxml_text(document)).find(".//measure")
    tags = [child.tag for child in measure if child.tag in ("harmony", "note")]
    assert tags == ["harmony", "note", "note", "note", "harmony", "note", "note", "note"]
    assert [h.find("offset") for h in measure.findall("harmony")] == [None, None]


def test_a_chord_between_notes_keeps_the_rest_of_its_offset():
    # 3/4 with an off-beat quarter from 1.5 to 2.5: the chord on beat 2 goes in
    # front of it with half a beat (240 divisions) of offset left.
    notes = [
        {"id": "a", "startSeconds": 0.0, "endSeconds": 0.25, "midiNote": 60, "confidence": 0.9},
        {"id": "b", "startSeconds": 0.25, "endSeconds": 0.75, "midiNote": 62, "confidence": 0.9},
    ]
    document = build_score_document(notes, tempo_bpm=120.0, beats_per_measure=3)
    document["measures"][0]["chordChanges"] = [{"beat": 0.0, "symbol": "C"}, {"beat": 1.0, "symbol": "F"}]
    measure = ET.fromstring(score_to_musicxml_text(document)).find(".//measure")
    children = list(measure)
    second = [child for child in children if child.tag == "harmony"][1]
    following = children[children.index(second) + 1]
    assert following.tag == "note" and following.findtext("pitch/step") == "D"
    assert second.findtext("offset") == "240"


def test_a_chord_under_a_long_note_lands_on_its_beat():
    # The note from beat 2.5 to 4.5 is tied over the middle of the bar, where the chord changes.
    notes = [
        {"id": "a", "startSeconds": 0.0, "endSeconds": 0.4, "midiNote": 60, "confidence": 0.9},
        {"id": "b", "startSeconds": 0.75, "endSeconds": 1.75, "midiNote": 62, "confidence": 0.9},
    ]
    document = build_score_document(notes, tempo_bpm=120.0)
    document["measures"][0]["chordChanges"] = [{"beat": 0.0, "symbol": "C"}, {"beat": 2.0, "symbol": "F"}]
    children = list(ET.fromstring(score_to_musicxml_text(document)).find(".//measure"))
    second = [child for child in children if child.tag == "harmony"][1]
    following = children[children.index(second) + 1]
    assert following.findtext("pitch/step") == "D" and following.find("tie[@type='stop']") is not None
    assert second.find("offset") is None


def test_six_eight_chord_changes_validate_against_musicxml_schema():
    xsd = os.environ.get("POPEX_MUSICXML_XSD")
    if not xsd:
        pytest.skip("set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(xsd))
    for changes in (
        [{"beat": 0.0, "symbol": "G"}, {"beat": 1.5, "symbol": "A"}],
        [{"beat": 0.0, "symbol": "G"}, {"beat": 1.5, "symbol": "Asus2(add11)"}],
    ):
        tree = etree.fromstring(score_to_musicxml_text(_six_eight_bar(changes)).encode("utf-8"))
        assert schema.validate(tree), schema.error_log


def test_the_review_table_says_halfway_through_the_bar():
    detail = {
        "available": True, "createdAt": SUMMARY["createdAt"], "layers": {}, "counts": {}, "warnings": [],
        "timing": {"tempoBpm": 150, "beatsPerMeasure": 3, "compound": True},
        "measures": [
            {"measureIndex": 0, "startSeconds": 0, "endSeconds": 1.2, "chordSymbol": None,
             "chordChanges": [{"beat": 0, "symbol": "G"}, {"beat": 1.5, "symbol": "A"}],
             "notes": [], "harmony": [], "percussionHits": []},
        ],
    }
    result = _run_node(
        f"""
t.setDetail("six", {json.dumps(detail)});
console.log(JSON.stringify({{html:t.renderScore({{id:"six",score:{json.dumps(SUMMARY)}}})}}));
"""
    )
    assert '<span class="chord-split">G <span class="detail-note">then A halfway through the bar</span></span>' in result["html"]
