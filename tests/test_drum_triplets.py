"""A musician can write drum fills in triplets (Cycle 369)."""

from __future__ import annotations

import json
import os
from xml.etree import ElementTree

import pytest

from app.score_artifacts import ScoreArtifactError, validate_score_artifact
from app.score_construction import score_to_midi_bytes, score_to_musicxml_text
from app.score_corrections import CorrectionError, apply_corrections, correction_step, new_operation, validate_operation
from app.score_pipeline import score_export_document
from test_copy_drums import _groove_song
from test_old_drafts import _draft
from test_roll_corrections import _roll

SNARE, KICK = "mid_drum", "low_drum"
THIRD = 1 / 3


def _written(hits: list[tuple[float, str]], version: int = 27, bar: int = 0) -> tuple[dict, dict]:
    draft = _draft(version)
    for measure in draft["measures"]:
        measure["percussionHits"] = []
    step = correction_step([{"op": "set_bar_drums", "target": {"measureIndex": bar},
                             "hits": [{"beat": beat, "broadVoice": voice} for beat, voice in hits]}])
    return apply_corrections(draft, step)


def _drum_bar(score: dict, bar: int = 0) -> list[tuple]:
    root = ElementTree.fromstring(score_to_musicxml_text(score_export_document(score)))
    measure = root.findall("part[@id='P2']/measure")[bar]
    return [("rest" if note.find("rest") is not None else "hit", note.findtext("type"),
             note.findtext("time-modification/actual-notes"), [item.get("type") for item in note.iter("tuplet")])
            for note in measure.findall("note") if note.find("chord") is None]


def test_thirds_and_sixths_are_places_for_a_hit() -> None:
    hit = {"op": "add_hit", "measureIndex": 0, "beat": 0.33333333, "broadVoice": SNARE}
    assert validate_operation(hit)["beat"] == THIRD
    for beat in (0.1, 1 / 12, 11.9, -THIRD, float("nan"), "0", True):
        with pytest.raises(CorrectionError):
            validate_operation({**hit, "beat": beat})


@pytest.mark.parametrize(("hits", "group"), [
    ([(0, SNARE), (THIRD, SNARE), (2 * THIRD, SNARE)],
     [("hit", "eighth", "3", ["start"]), ("hit", "eighth", "3", []), ("hit", "eighth", "3", ["stop"])]),
    ([(0, SNARE), (2 * THIRD, SNARE), (4 * THIRD, SNARE)],
     [("hit", "quarter", "3", ["start"]), ("hit", "quarter", "3", []), ("hit", "quarter", "3", ["stop"])]),
    ([(step / 6, SNARE) for step in range(6)],
     [("hit", "16th", "6", ["start"])] + [("hit", "16th", "6", [])] * 4 + [("hit", "16th", "6", ["stop"])]),
    ([(THIRD, SNARE)], [("rest", "eighth", "3", ["start"]), ("hit", "quarter", "3", ["stop"])]),
])
def test_a_fill_is_written_with_its_bracket(hits, group) -> None:
    corrected, report = _written(hits, bar=1)
    assert not report["notApplicable"]
    validate_score_artifact(corrected)
    assert _drum_bar(corrected, 1)[: len(group)] == group


def test_a_triplet_leaves_the_other_beats_and_the_foot_as_they_are() -> None:
    corrected, _report = _written([(0, KICK), (0, SNARE), (THIRD, SNARE), (2 * THIRD, SNARE), (1, SNARE), (1.5, SNARE)])
    bar = _drum_bar(corrected)
    assert [item[2] for item in bar if item[0] == "hit"] == ["3", "3", "3", None, None, None]
    # Every beat that can be halfway through being corrected still has written values.
    halfway, _report = _written([(0.25, SNARE), (THIRD, SNARE)])
    assert all(kind and actual for _what, kind, actual, _bracket in _drum_bar(halfway)[:3])


def test_the_midi_file_strikes_on_the_thirds() -> None:
    corrected, _report = _written([(0, SNARE), (THIRD, SNARE), (2 * THIRD, SNARE)])
    track = score_to_midi_bytes(score_export_document(corrected)).split(b"MTrk")[-1]
    # A stroke is lifted before the next one; both waits together are a third of 480 ticks.
    assert track.count(bytes([0x99, 38])) == 3


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
def test_drum_triplets_validate_against_musicxml_schema() -> None:
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    for hits in ([(0, SNARE), (THIRD, SNARE), (2 * THIRD, KICK)], [(THIRD, SNARE)], [(0.25, SNARE), (THIRD, SNARE)]):
        text = score_to_musicxml_text(score_export_document(_written(hits)[0]))
        assert schema.validate(etree.fromstring(text.encode("utf-8"))), schema.error_log


def test_scores_that_cannot_hold_them_say_why() -> None:
    _corrected, report = _written([(THIRD, SNARE)], version=12)
    assert "draft it again" in report["notApplicable"][0]["reason"]
    draft = _draft(27)
    draft["timing"]["compound"] = True
    _corrected, report = apply_corrections(draft, [new_operation({"op": "add_hit", "measureIndex": 0, "beat": THIRD, "broadVoice": SNARE})])
    assert "divide in three" in report["notApplicable"][0]["reason"]


def test_a_saved_hit_between_the_places_is_refused() -> None:
    corrected, _report = _written([(THIRD, SNARE)])
    corrected["measures"][0]["percussionHits"][0]["quantizedBeat"] = 0.3
    with pytest.raises(ScoreArtifactError):
        validate_score_artifact(corrected)


def test_a_copied_fill_keeps_the_hits_that_are_there() -> None:
    fill = [(0, SNARE), (THIRD, SNARE), (2 * THIRD, SNARE)]
    draft = _written(fill, bar=2)[0]
    again = correction_step([{"op": "set_bar_drums", "target": {"measureIndex": 2},
                              "hits": [{"beat": round(beat, 9), "broadVoice": voice} for beat, voice in fill]}])
    _same, report = apply_corrections(draft, again)
    assert not report["addedHits"] and not report["deletedHits"]


def test_the_page_moves_hits_in_the_chosen_steps() -> None:
    song = {**_groove_song(), "takesTriplets": True}
    result = _roll(f"const g={json.dumps(song)};" + """
document.getElementById=()=>null;document.querySelector=()=>null;t.setDetail("s",g);R.rollChoices.set("s","hit:d0#0");const hit=g.measures[0].percussionHits[0];hit.quantizedBeat=1;
const quarter=R.hitOperation(g,hit,"later").operation.beat;R.setSteps("s","third");const third=R.hitOperation(g,hit,"later").operation.beat,panel=R.renderRollPanel(job,g);
hit.quantizedBeat=4/3;const back=R.hitOperation(g,hit,"earlier").operation.beat;
const old={...g,percussion:{...g.percussion,gridUnit:undefined}};const plain=R.hitOperation(old,{...hit,quantizedBeat:1},"later").operation.beat;R.setSteps("s","quarter");
console.log(JSON.stringify({quarter,third,back,plain,panel}));
""")
    assert result["quarter"] == result["plain"] == 1.25 and result["third"] == 4 / 3 and result["back"] == 1
    assert "Move the hit a third of a beat later" in result["panel"] and 'data-action="roll-steps"' in result["panel"]
