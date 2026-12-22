from __future__ import annotations

import copy
import json
from pathlib import Path

from test_score_corrections import EDIT_DETAIL, EDIT_JOB, _run_node

STYLES = (Path(__file__).resolve().parents[1] / "app" / "static" / "styles.css").read_text(encoding="utf-8")

DETAIL = copy.deepcopy(EDIT_DETAIL)
DETAIL["parts"] = [
    {"id": "part_mix_bass", "instrumentKind": "source_pitched_line", "role": "bass_line", "sourceKind": "mix_bass"}
]
DETAIL["measures"][0]["notes"][0].update({"partId": "part_mix_bass", "sourceKind": "mix_bass"})
DETAIL["measures"][0]["harmony"] = [{"symbol": "Dm", "startBeat": 0, "confidence": 0.9}]

TOGGLE = """
const toggle={dataset:{action:"score-edit-toggle",jobId:"edit",focusKey:"x"},closest:()=>toggle};
await t.getListener("#jobs","click")({target:{closest:()=>toggle}});
"""


def _render(edit: bool) -> str:
    result = _run_node(
        f"""
t.setDetail("edit", {json.dumps(DETAIL)});
t.renderScore({json.dumps(EDIT_JOB)});
{TOGGLE if edit else ""}
const html=t.renderScore({json.dumps(EDIT_JOB)});
console.log(JSON.stringify({{html}}));
"""
    )
    return result["html"]


def test_review_keeps_the_harmonic_evidence_column() -> None:
    html = _render(edit=False)
    assert '<th scope="col">Harmonic evidence</th>' in html
    assert 'class="score-measures"' in html and "is-editing" not in html
    assert 'class="edit-evidence"' not in html


def test_editing_moves_the_evidence_under_the_chord_and_drops_its_column() -> None:
    html = _render(edit=True)
    assert 'class="score-measures is-editing"' in html
    assert '<th scope="col">Harmonic evidence</th>' not in html
    assert "(shown under each chord while editing)" in html
    chord_input = html.index('aria-label="Chord symbol for bar 1"')
    evidence = html.index('<div class="edit-evidence">')
    notes = html.index('<ul class="score-notes">')
    assert chord_input < evidence < notes  # evidence sits in the chord cell, beside its control
    assert "Dm" in html[evidence:notes]


def test_timing_disclosures_are_short_but_name_the_note_for_screen_readers() -> None:
    html = _render(edit=True)
    assert '<summary>Timing<span class="visually-hidden"> for B1</span></summary>' in html
    assert "Timing for B1</summary>" not in html
    assert '<summary>Timing<span class="visually-hidden"> for Low Drum at beat 1</span></summary>' in html


def test_generic_source_lines_read_as_the_line_they_come_from() -> None:
    html = _render(edit=False)
    assert "B1 · beat 1 · 1 beat · lowest line" in html
    assert "Source Pitched Line" not in html


def test_edit_controls_lay_out_as_one_compact_row() -> None:
    assert ".score-measures.is-editing .score-edit-controls {" in STYLES
    block = STYLES.split(".score-measures.is-editing .score-edit-controls {", 1)[1].split("}", 1)[0]
    assert "display: flex" in block and "flex-wrap: wrap" in block
    sizing = STYLES.split(".score-measures.is-editing select.mini {\n  margin: 0;", 1)[1].split("}", 1)[0]
    assert "min-height: 28px" in sizing  # still above the 24px minimum target size
