"""Tablature settings on one line per instrument (Cycle 152)."""

from __future__ import annotations

import json
import re

from test_frontend_score import DETAIL, SUMMARY, _run_node

URL = "/api/jobs/done/score/tablature"


def _show(request: dict, *, written: dict | None = None, notes: list[str] | None = None) -> str:
    score = {**SUMMARY, "tablature": {"request": request, "origin": "musician", "settingsUrl": URL}, "tempoChoice": {"tempo": None, "settingsUrl": "/api/jobs/done/score/tempo"}}
    if written:
        score.update(stale=True, staleReason="evidence")
    measures = [{"measureIndex": 0, "harmony": [], "notes": [{"id": f"n{i}", "midiNote": 60, "noteName": "C4", "quantizedBeat": 0, "quantizedDurationBeats": 1, "sourceKind": kind} for i, kind in enumerate(notes or [])]}]
    return _run_node(f"""
t.setDetail("done",{json.dumps({**DETAIL, "measures": measures, **({"tablature": {"request": written, "instruments": []}} if written else {})})});
console.log(JSON.stringify({{html:t.renderScore({{id:"done",score:{json.dumps(score)},draft:{{canStart:true,running:false,startUrl:"/api/jobs/done/draft"}}}})}}));
""")["html"]


def _states(html: str) -> list[str]:
    group = html[html.index("tab-group") : html.index("</fieldset>", html.index("tab-group"))]
    return re.findall(r'class="count-state">([^<]*)<', group)


def test_each_instrument_says_what_it_has() -> None:
    assert _states(_show({"bass": "bass", "guitar": None})) == ["Bass line", "No tablature"]
    assert _states(_show({"bass": None, "guitar": "mix_melody", "tunings": {"guitar": "dadgad"}, "capo": {"guitar": 2}})) == ["No tablature", "Melody, DADGAD, capo 2"]
    # A capo changes the chord shapes also without tablature.
    assert _states(_show({"bass": "bass", "guitar": None, "tunings": {"bass": "drop_d"}, "capo": {"guitar": 3}})) == ["Bass line, Drop D", "No tablature, capo 3"]


def test_only_lines_of_this_draft_are_offered() -> None:
    html = _show({"bass": "bass", "guitar": "vocals"}, notes=["mix_melody", "mix_bass"])
    guitar = html[html.index('id="tab-guitar-done"') :]
    offered = re.findall(r'<option value="([a-z_]*)"', guitar[: guitar.index("</select>")])
    # What was chosen before stays visible, also when this draft lacks the line.
    assert offered == ["", "bass", "vocals", "mix_melody", "mix_bass"]


def test_drafting_again_stands_beside_the_choice_that_needs_it() -> None:
    """The server says only that a choice changed; the saved score knows its own tablature."""

    def groups(html: str) -> tuple[int, int]:
        at = html.index("tab-group")
        end = html.index("</fieldset>", at)
        return html[:at].count('class="count-apply"'), html[at:end].count('class="count-apply"')

    now = {"bass": "bass", "guitar": "mix_melody", "tunings": {"guitar": "standard"}}
    assert groups(_show(now, written={"bass": "bass", "guitar": None})) == (1, 1)
    assert groups(_show({**now, "capo": {"guitar": 2}}, written=now)) == (1, 1)
    # A standard tuning left out is a standard tuning, so another choice, such as the tempo, made it out of date.
    assert groups(_show(now, written={"bass": "bass", "guitar": "mix_melody"})) == (1, 0)
    assert groups(_show(now)) == (0, 0)
