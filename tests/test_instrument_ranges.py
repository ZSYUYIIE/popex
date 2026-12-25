from __future__ import annotations

import copy
import json

from app.instrument_ranges import instrument_range_checks, range_check_warnings
from test_score_corrections import EDIT_DETAIL, EDIT_JOB, _run_node


def _line(kind: str, pitches: list[int]) -> list[dict]:
    return [
        {"id": f"{kind}-{index}", "sourceKind": kind, "midiNote": midi, "quantizedBeat": float(index)}
        for index, midi in enumerate(pitches)
    ]


def test_notes_inside_the_range_are_not_flagged() -> None:
    checks = instrument_range_checks([{"notes": _line("bass", [28, 40, 43, 67]) + _line("vocals", [48, 72, 84])}])
    assert checks["notes"] == {}
    bass = next(line for line in checks["lines"] if line["sourceKind"] == "bass")
    assert (bass["lowestName"], bass["highestName"], bass["noteCount"]) == ("B0", "G4", 4)
    assert bass["aboveCount"] == bass["belowCount"] == 0
    assert range_check_warnings(checks) == []


def test_a_bass_harmonic_two_octaves_up_gets_the_octave_of_its_neighbours() -> None:
    # E2 G2 A2 then an E5 (two octaves too high), then A2 G2.
    checks = instrument_range_checks([{"notes": _line("bass", [40, 43, 45, 76, 45, 43])}])
    flag = checks["notes"]["bass-3"]
    assert flag == {
        "instrument": "bass",
        "position": "above",
        "limitName": "G4",
        "suggestedMidi": 40,
        "suggestedName": "E2",
    }
    (warning,) = range_check_warnings(checks)
    assert warning.startswith("1 bass line note falls outside a bass guitar's usual range (1 above G4)")
    assert "It has a suggested octave" in warning


def test_a_vocal_note_with_no_neighbours_in_range_gets_no_suggestion() -> None:
    checks = instrument_range_checks([{"notes": _line("vocals", [30, 31])}])
    assert {flag["suggestedMidi"] for flag in checks["notes"].values()} == {None}
    assert {flag["position"] for flag in checks["notes"].values()} == {"below"}
    (warning,) = range_check_warnings(checks)
    assert "2 vocal line notes fall outside a singer's usual range (2 below E2)" in warning
    assert "suggested octave" not in warning


def test_a_suggestion_must_sit_near_the_neighbours() -> None:
    # Neighbours around C3; the only in-range octaves of the C#6 that is too high are far from them.
    checks = instrument_range_checks([{"notes": _line("bass", [48, 48, 85, 48, 48])}])
    assert checks["notes"]["bass-2"]["suggestedMidi"] == 49
    # Neighbours F2 F2 B5 B5 (median G#4): the F#1 that is too low moves to F#4, the in-range octave within a fifth.
    far = instrument_range_checks([{"notes": _line("vocals", [41, 41, 30, 83, 83])}])
    assert far["notes"]["vocals-2"]["suggestedMidi"] == 66
    # Neighbours an octave and more apart from every in-range octave of the note: no suggestion.
    none = instrument_range_checks([{"notes": _line("vocals", [40, 40, 100, 40, 40])}])
    assert none["notes"]["vocals-2"]["suggestedMidi"] is None


def test_other_lines_are_not_checked_and_notes_can_be_left_out() -> None:
    measures = [{"notes": _line("other", [10, 120]) + _line("mix_chords", [5]) + _line("mix_bass", [80, 40, 40])}]
    checks = instrument_range_checks(measures, include_notes=False)
    assert "notes" not in checks
    assert [line["sourceKind"] for line in checks["lines"]] == ["mix_bass"]
    assert checks["lines"][0]["aboveCount"] == 1


def test_saved_score_payload_carries_range_checks(tmp_path) -> None:
    from app.main import _saved_score_payload

    document = {
        "sourceFingerprint": "x",
        "warnings": ["Built."],
        "pipelineVersion": "v",
        "builderVersion": "b",
        "createdAt": "now",
        "sources": {},
        "layers": {},
        "timing": {"beatsPerMeasure": 4},
        "parts": [],
        "counts": {},
        "exports": {},
        "measures": [{"notes": _line("bass", [40, 43, 76, 43])}],
    }
    record = {"score_status": "completed"}
    light = _saved_score_payload("job", document, record, include_measures=False)
    assert "notes" not in light["rangeChecks"] and light["rangeChecks"]["lines"][0]["aboveCount"] == 1
    assert any("bass line note falls outside" in warning for warning in light["warnings"])
    full = _saved_score_payload("job", document, record, include_measures=True)
    assert full["rangeChecks"]["notes"]["bass-2"]["suggestedName"] == "E2"
    assert document["warnings"] == ["Built."]  # the saved document is not changed


RANGE_DETAIL = copy.deepcopy(EDIT_DETAIL)
RANGE_DETAIL["measures"][0]["notes"][0].update({"noteName": "B4", "midiNote": 71, "sourceKind": "bass"})
RANGE_DETAIL["rangeChecks"] = {
    "version": "instrument-ranges-v1",
    "lines": [
        {"sourceKind": "bass", "instrument": "bass", "lowestName": "B0", "highestName": "G4", "noteCount": 12,
         "aboveCount": 1, "belowCount": 0, "suggestedCount": 1},
        {"sourceKind": "vocals", "instrument": "voice", "lowestName": "E2", "highestName": "C6", "noteCount": 1,
         "aboveCount": 0, "belowCount": 0, "suggestedCount": 0},
    ],
    "notes": {"b1": {"instrument": "bass", "position": "above", "limitName": "G4", "suggestedMidi": 47,
                     "suggestedName": "B2"}},
}


def test_review_shows_the_range_panel_and_marks_the_note() -> None:
    result = _run_node(
        f"""
t.setDetail("edit", {json.dumps(RANGE_DETAIL)});
const html=t.renderScore({json.dumps(EDIT_JOB)});
console.log(JSON.stringify({{html}}));
"""
    )
    html = result["html"]
    assert "<strong>Instrument ranges</strong>" in html
    assert '<strong>Bass line</strong> <span class="detail-note">(usual range B0 to G4)</span>' in html
    assert '<span class="score-low">1 of 12 notes outside</span> · 1 with a suggested octave' in html
    assert "<strong>Vocal line</strong>" in html and "all 1 note inside" in html
    assert '<span class="score-low">above the usual bass range (G4)</span>' in html
    assert '<span class="detail-note">try B2</span>' in html
    assert ">Use B2</button>" not in html  # the fix button only appears while editing


def test_a_flagged_note_outside_the_tab_range_is_not_marked_twice() -> None:
    detail = copy.deepcopy(RANGE_DETAIL)
    detail["measures"][0]["notes"][0]["tab"] = {"instrument": "bass", "status": "out_of_range", "string": None,
                                               "fret": None}
    result = _run_node(
        f"""
t.setDetail("edit", {json.dumps(detail)});
const html=t.renderScore({json.dumps(EDIT_JOB)});
console.log(JSON.stringify({{html}}));
"""
    )
    assert "above the usual bass range (G4)" in result["html"]
    assert "outside bass range" not in result["html"]


def test_edit_mode_offers_the_suggested_octave_as_one_click() -> None:
    result = _run_node(
        f"""
t.setDetail("edit", {json.dumps(RANGE_DETAIL)});
const toggle={{dataset:{{action:"score-edit-toggle",jobId:"edit",focusKey:"x"}},closest:()=>toggle}};
t.renderScore({json.dumps(EDIT_JOB)});
await t.getListener("#jobs","click")({{target:{{closest:()=>toggle}}}});
const html=t.renderScore({json.dumps(EDIT_JOB)});
console.log(JSON.stringify({{html}}));
"""
    )
    html = result["html"]
    assert 'data-op="set_pitch" data-job-id="edit" data-note-id="b1" data-midi="47"' in html
    assert 'aria-label="Move B4 to the suggested B2">Use B2</button>' in html


def test_unsafe_range_data_is_ignored() -> None:
    bad = copy.deepcopy(RANGE_DETAIL)
    bad["rangeChecks"]["notes"]["b1"] = {"instrument": "kazoo", "position": "above", "suggestedMidi": 999}
    bad["rangeChecks"]["lines"] = [{"instrument": "<script>", "noteCount": 1}]
    result = _run_node(
        f"""
t.setDetail("edit", {json.dumps(bad)});
const html=t.renderScore({json.dumps(EDIT_JOB)});
console.log(JSON.stringify({{html}}));
"""
    )
    assert "Instrument ranges" not in result["html"]
    assert "usual" not in result["html"]
