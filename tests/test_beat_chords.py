"""Chords that change on any beat of the bar (cycle 64)."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from app.audio_chords import recognize_chords
from app.score_artifacts import ScoreArtifactValidationError, _validate_chord_changes
from app.score_construction import build_score_document, score_to_musicxml_text
from app.score_pipeline import _map_harmony, score_outdated_reason
from test_audio_chords import BEAT, SR, drums, tone
from test_frontend_score import SUMMARY, _run_node
from test_seventh_chords import QUALITIES, split


def beat_song(symbols, *, chord_level=0.15, bass_level=0.3):
    """Accompaniment and bass with one chord symbol per beat, the bass on each root."""
    parts, basses = [], []
    for symbol in symbols:
        root, quality = split(symbol)
        parts.append(
            sum(tone(60 + (root + step) % 12, BEAT, level=chord_level) for step in QUALITIES[quality]).astype("float32")
        )
        basses.append(tone(36 + root, BEAT, level=bass_level))
    return np.concatenate(parts), np.concatenate(basses), [index * BEAT for index in range(len(symbols) + 1)]


def bars_heard(result, meter=4):
    per_beat = []
    for segment in result["segments"]:
        per_beat += [segment["symbol"]] * segment["beats"]
    return [per_beat[index : index + meter] for index in range(0, len(per_beat), meter)]


BARS = [["C", "C", "C", "G"], ["Am", "Am", "F", "G"], ["C", "G", "Am", "F"], ["G", "G", "G", "G"]] * 2


@pytest.mark.parametrize("source", ["stems", "mix"])
def test_a_push_on_beat_four_and_two_quick_chords_are_heard(source):
    accompaniment, bass, beats = beat_song([symbol for bar in BARS for symbol in bar])
    if source == "stems":
        result = recognize_chords(beats, meter=4, accompaniment=accompaniment, bass=bass)
    else:
        result = recognize_chords(beats, meter=4, mix=accompaniment + bass + drums(len(accompaniment) / SR))
    heard = bars_heard(result)
    assert heard[0] == ["C", "C", "C", "G"]  # the push into the next bar
    assert heard[1] == ["Am", "Am", "F", "G"]
    assert heard[3] == ["G", "G", "G", "G"]
    assert sum(got == want for got, want in zip(heard, BARS)) >= 6


def test_a_walking_bass_under_one_chord_per_bar_adds_no_changes():
    # Root, second, third and fifth under each chord: the passing notes are the
    # roots of neighbouring chords, so only the bass-and-margin gate keeps them out.
    progression = ["C", "Am", "F", "G", "C", "Em", "Dm", "G"]
    parts, basses = [], []
    for symbol in progression:
        root, quality = split(symbol)
        third = 3 if quality == "m" else 4
        for step in (0, 2, third, 7):
            parts.append(
                sum(tone(60 + (root + s) % 12, BEAT, level=0.12) for s in QUALITIES[quality]).astype("float32")
            )
            basses.append(tone(36 + root + step, BEAT, level=0.35))
    beats = [index * BEAT for index in range(len(progression) * 4 + 1)]
    result = recognize_chords(beats, meter=4, accompaniment=np.concatenate(parts), bass=np.concatenate(basses))
    assert [bar for bar in bars_heard(result)] == [[symbol] * 4 for symbol in progression]


def _segment(seg_id, start, end, symbol):
    return {
        "id": seg_id,
        "rawStartSeconds": start,
        "rawEndSeconds": end,
        "unresolved": symbol is None,
        "primaryCandidate": None if symbol is None else {"symbol": symbol, "confidence": 0.8},
    }


def test_bars_change_chord_on_the_beats_where_each_beat_is_clear():
    measures = [{"startSeconds": 0.0, "endSeconds": 2.0}, {"startSeconds": 2.0, "endSeconds": 4.0}]
    segments = [
        _segment("c", 0.0, 1.5, "C"), _segment("g", 1.5, 2.0, "G"),  # C for three beats, G on beat 4
        _segment("c2", 2.0, 2.5, "C"), _segment("g2", 2.5, 3.0, "G"),
        _segment("a2", 3.0, 3.5, "Am"), _segment("f2", 3.5, 4.0, "F"),  # one chord per beat
    ]
    stats = _map_harmony(measures, segments, seconds_per_beat=0.5, beats_per_measure=4)
    assert measures[0]["chordChanges"] == [{"beat": 0.0, "symbol": "C"}, {"beat": 3.0, "symbol": "G"}]
    assert [change["symbol"] for change in measures[1]["chordChanges"]] == ["C", "G", "Am", "F"]
    assert [change["beat"] for change in measures[1]["chordChanges"]] == [0.0, 1.0, 2.0, 3.0]
    assert stats["split"] == 2
    waltz = [{"startSeconds": 0.0, "endSeconds": 1.5}]
    _map_harmony(waltz, [_segment("c", 0.0, 1.0, "C"), _segment("g", 1.0, 1.5, "G")], seconds_per_beat=0.5,
                 beats_per_measure=3)
    assert waltz[0]["chordChanges"] == [{"beat": 0.0, "symbol": "C"}, {"beat": 2.0, "symbol": "G"}]
    six_eight = [{"startSeconds": 0.0, "endSeconds": 1.5}]
    _map_harmony(six_eight, [_segment("c", 0.0, 1.0, "C"), _segment("g", 1.0, 1.5, "G")], seconds_per_beat=0.5,
                 beats_per_measure=3, compound=True)
    assert six_eight[0]["chordChanges"] == []  # 6/8 changes only on its dotted quarters


def _evidence(*entries):
    return [
        {"segmentId": f"s{i}", "startBeat": start, "endBeat": end, "symbol": symbol,
         "confidence": 0.8, "unresolved": False}
        for i, (symbol, start, end) in enumerate(entries)
    ]


def test_saved_changes_on_beats_validate_from_schema_17():
    harmony = _evidence(("C", 0.0, 1.0), ("G", 1.0, 2.0), ("Am", 2.0, 3.0), ("F", 3.0, 4.0))
    four = {"chordChanges": [{"beat": float(b), "symbol": s} for b, s in enumerate(["C", "G", "Am", "F"])]}
    _validate_chord_changes(four, harmony, 4, "m", on_beats=True)
    with pytest.raises(ScoreArtifactValidationError):
        _validate_chord_changes(four, harmony, 4, "m")  # schema 16 and earlier: halves only
    for bad in (
        [{"beat": 0.0, "symbol": "C"}, {"beat": 1.5, "symbol": "G"}],  # not a whole beat
        [{"beat": 1.0, "symbol": "C"}, {"beat": 2.0, "symbol": "G"}],  # not from beat 1
        [{"beat": 0.0, "symbol": "C"}, {"beat": 1.0, "symbol": "C"}],  # not a change
        [{"beat": 0.0, "symbol": "C"}, {"beat": 1.0, "symbol": "D"}],  # no evidence for D
        [{"beat": 0.0, "symbol": "C"}],  # one chord is a whole-bar chord
        [{"beat": 0.0, "symbol": "C"}, {"beat": 2.0, "symbol": "G"}, {"beat": 1.0, "symbol": "Am"}],
    ):
        with pytest.raises(ScoreArtifactValidationError):
            _validate_chord_changes({"chordChanges": bad}, harmony, 4, "m", on_beats=True)


def test_musicxml_places_each_chord_before_the_note_on_its_beat():
    notes = [
        {"id": f"n{i}", "startSeconds": i * 0.5, "endSeconds": i * 0.5 + 0.4, "midiNote": 60 + i, "confidence": 0.9}
        for i in range(4)
    ]
    document = build_score_document(notes, tempo_bpm=120.0)
    document["measures"][0]["chordChanges"] = [
        {"beat": float(b), "symbol": s} for b, s in enumerate(["C", "G", "Am", "F"])
    ]
    measure = ET.fromstring(score_to_musicxml_text(document)).find(".//measure")
    sequence = [
        child.findtext("root/root-step") if child.tag == "harmony" else child.findtext("pitch/step")
        for child in measure
        if child.tag in ("harmony", "note")
    ]
    assert sequence == ["C", "C", "G", "D", "A", "D", "F", "E"]  # chord root, then its beat's note: C, D flat, D, E flat
    assert all(h.find("offset") is None for h in measure.findall("harmony"))


def test_older_scores_with_harmony_are_offered_beat_changes_and_the_page_says_why():
    record = {"score_version": "score-pipeline-v21", "harmony_status": "completed"}
    assert score_outdated_reason(record) == "beat-chords"
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v47"}) is None
    assert score_outdated_reason({**record, "harmony_status": "not_started"}) is None
    detail = {
        "available": True, "createdAt": SUMMARY["createdAt"], "layers": {}, "counts": {}, "warnings": [],
        "timing": {"tempoBpm": 120, "beatsPerMeasure": 4},
        "measures": [
            {"measureIndex": 0, "startSeconds": 0, "endSeconds": 2, "chordSymbol": None,
             "chordChanges": [{"beat": b, "symbol": s} for b, s in enumerate(["C", "G", "Am", "F"])],
             "notes": [], "harmony": [], "percussionHits": []},
        ],
    }
    result = _run_node(
        f"""
t.setDetail("b", {json.dumps(detail)});
const html=t.renderScore({{id:"b",score:{json.dumps(SUMMARY)}}});
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"beat-chords"}}}});
console.log(JSON.stringify({{html,stale}}));
"""
    )
    assert (
        '<span class="chord-split">C <span class="detail-note">then G from beat 2, then Am from beat 3, '
        "then F from beat 4</span></span>"
    ) in result["html"]
    assert "before a bar could change chord on any beat" in result["stale"]
