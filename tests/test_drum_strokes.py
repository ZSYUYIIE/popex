"""A musician can say how a drum hit was struck (Cycle 367)."""

from __future__ import annotations

import json
import os
from xml.etree import ElementTree

import numpy as np
import pytest

from app.score_artifacts import ScoreArtifactError, validate_score_artifact
from app.score_audio import _key, score_sound
from app.score_construction import score_to_midi_bytes, score_to_musicxml_text
from app.score_corrections import CorrectionError, apply_corrections, correction_step, new_operation, validate_operation
from app.score_pipeline import score_export_document
from test_copy_drums import _groove_song
from test_old_drafts import _draft
from test_roll_corrections import _roll

SNARES = [{"beat": 0.0, "broadVoice": "mid_drum", "stroke": "accent"}, {"beat": 0.0, "broadVoice": "closed_high_frequency"},
          {"beat": 1.0, "broadVoice": "mid_drum", "stroke": "ghost"}, {"beat": 2.0, "broadVoice": "mid_drum"}]


def _groove(version: int = 27) -> tuple[dict, dict]:
    draft = _draft(version)
    for measure in draft["measures"]:
        measure["percussionHits"] = []
    step = correction_step([{"op": "set_bar_drums", "target": {"measureIndex": 0}, "hits": SNARES}])
    return draft, apply_corrections(draft, step)[0]


def _velocities(document: dict, key: int) -> list[int]:
    midi = score_to_midi_bytes(document)
    return [midi[at + 2] for at in range(len(midi) - 2) if midi[at] == 0x99 and midi[at + 1] == key]


def test_only_the_named_strokes_are_taken() -> None:
    target = {"eventId": "d", "hitIndex": 0}
    for stroke in ("accent", "ghost", None):
        assert validate_operation({"op": "set_hit_stroke", "target": target, "stroke": stroke})["stroke"] == stroke
    for stroke in ("loud", "", 1, ["accent"], True):
        with pytest.raises(CorrectionError):
            validate_operation({"op": "set_hit_stroke", "target": target, "stroke": stroke})
        with pytest.raises(CorrectionError):
            validate_operation({"op": "set_bar_drums", "target": {"measureIndex": 0}, "hits": [{**SNARES[0], "stroke": stroke}]})
    with pytest.raises(CorrectionError):
        validate_operation({"op": "set_hit_stroke", "target": target})


@pytest.mark.parametrize("version", (3, 12, 27))
def test_the_strokes_reach_the_notation_and_the_midi_file(version: int) -> None:
    draft, corrected = _groove(version)
    validate_score_artifact(corrected)
    assert not any("stroke" in hit for measure in draft["measures"] for hit in measure["percussionHits"])
    document = score_export_document(corrected)
    text = score_to_musicxml_text(document)
    root = ElementTree.fromstring(text)
    drums = [note for note in root.iter("note") if note.find("unpitched") is not None]
    # Snare and hi-hat are struck together and share one sign.
    assert len(root.findall(".//articulations/accent")) == 1
    assert drums[0].find("notations/articulations/accent") is not None
    heads = [note.find("notehead") for note in drums]
    assert [head.text for head in heads if head is not None and head.get("parentheses") == "yes"] == ["normal"]
    accent, ghost, plain = _velocities(document, 38)
    assert ghost < plain < accent


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
def test_strokes_validate_against_musicxml_schema() -> None:
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    text = score_to_musicxml_text(score_export_document(_groove()[1]))
    assert schema.validate(etree.fromstring(text.encode("utf-8"))), schema.error_log


def test_a_stroke_can_be_changed_and_taken_back() -> None:
    _draft_, corrected = _groove()
    snare = next(hit for hit in corrected["measures"][0]["percussionHits"] if hit.get("stroke") == "accent")
    target = {"eventId": snare["eventId"], "hitIndex": snare["hitIndex"]}
    base = json.loads(json.dumps(corrected))
    ghost, _report = apply_corrections(base, [new_operation({"op": "set_hit_stroke", "target": target, "stroke": "ghost"})])
    plain, _report = apply_corrections(base, [new_operation({"op": "set_hit_stroke", "target": target, "stroke": None})])
    found = [next(hit for hit in score["measures"][0]["percussionHits"] if (hit["eventId"], hit["hitIndex"]) == tuple(target.values())) for score in (ghost, plain)]
    assert found[0]["stroke"] == "ghost" and "stroke" not in found[1]
    # What was measured is not touched by it.
    assert {hit["strength"] for hit in found} == {snare["strength"]}
    _none, report = apply_corrections(base, [new_operation({"op": "set_hit_stroke", "target": {"eventId": "gone", "hitIndex": 0}, "stroke": "ghost"})])
    assert report["notApplicable"]


def test_a_saved_score_with_another_stroke_is_refused() -> None:
    _draft_, corrected = _groove()
    corrected["measures"][0]["percussionHits"][0]["stroke"] = "loud"
    with pytest.raises(ScoreArtifactError):
        validate_score_artifact(corrected)


def test_the_strokes_are_heard_in_the_written_notes() -> None:
    _draft_, corrected = _groove()
    for measure in corrected["measures"]:
        measure["notes"] = []
    plain = json.loads(json.dumps(corrected))
    for hit in plain["measures"][0]["percussionHits"]:
        hit.pop("stroke", None)
    assert _key(plain, "written", None, 0.0) != _key(corrected, "written", None, 0.0)
    assert not np.array_equal(score_sound(plain, 0.0), score_sound(corrected, 0.0))


def test_the_page_marks_a_hit_and_copies_its_stroke() -> None:
    result = _roll(f"const g={json.dumps(_groove_song())};" + """
t.setDetail("s",g);R.rollChoices.set("s","hit:d0#0");const hit=g.measures[0].percussionHits[0];
const on=R.hitOperation(g,hit,"accent");hit.stroke="accent";const off=R.hitOperation(g,hit,"accent"),other=R.hitOperation(g,hit,"ghost");
console.log(JSON.stringify({on,off,other,panel:R.renderRollPanel(job,g),copied:R.copiedBars(g,0,1,1,1)}));
""")
    assert result["on"]["operation"] == {"op": "set_hit_stroke", "target": {"eventId": "d0", "hitIndex": 0}, "stroke": "accent"}
    assert result["off"]["operation"]["stroke"] is None and result["other"]["operation"]["stroke"] == "ghost"
    assert 'aria-label="Accent" aria-pressed="true"' in result["panel"] and 'aria-label="Ghost note" aria-pressed="false"' in result["panel"]
    assert ", an accent" in result["panel"]
    assert result["copied"][0]["hits"] == [{"beat": 1.5, "broadVoice": "low_drum", "stroke": "accent"}]
    assert validate_operation(result["copied"][0])
