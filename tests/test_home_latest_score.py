"""The start page opens on the latest score once there is one (Cycle 191)."""

from __future__ import annotations

import json
from pathlib import Path

from app.library import version_summary

from test_frontend_score import ROLL_DETAIL, _run_node

ROOT = Path(__file__).resolve().parents[1]
WELCOME = '<h1 id="page-title">Sheet music</h1><a class="text-link" href="#how">How it works</a>'


def _rich() -> dict:
    detail = json.loads(json.dumps(ROLL_DETAIL))
    detail["createdAt"] = "2026-10-01T00:00:00+00:00"
    detail["measures"][0]["notes"] += [
        {"id": f"n{i}", "midiNote": 60 + i % 12, "quantizedBeat": i % 4, "quantizedDurationBeats": 0.5, "confidence": 0.9, "sourceKind": "other"}
        for i in range(20)
    ]
    return detail


def test_the_latest_score_takes_the_place_of_the_welcome() -> None:
    seen = _run_node(
        f"""
const copy=t.getElement("#hero-copy"); copy.innerHTML={json.dumps(WELCOME)};
const job={{id:"rich",title:"Live <take>",score:{{available:true,status:"completed",counts:{{measures:40}}}}}};
renderHeroRoll([]); const empty=copy.innerHTML;
renderHeroRoll([job]); const waiting=copy.innerHTML;
t.setDetail("rich",{json.dumps(_rich())});
renderHeroRoll([job]); const latest=copy.innerHTML;
renderHeroRoll([{{...job,title:"Studio"}}]); const renamed=copy.innerHTML, roll=t.getElement("#hero-roll").innerHTML;
renderHeroRoll([]);
console.log(JSON.stringify({{empty,waiting,latest,renamed,roll,gone:copy.innerHTML}}));
"""
    )
    assert seen["empty"] == seen["gone"] == WELCOME
    # Recordings without a score yet: the welcome stays and leads to them.
    assert "Sheet music" in seen["waiting"] and 'href="#recordings">Your recordings' in seen["waiting"]
    latest = seen["latest"]
    assert "Your latest score" in latest and "Live &lt;take&gt;" in latest and latest.count("<h1") == 1
    assert 'href="/jobs/rich/notation">Open notation' in latest and 'data-hero-review="rich"' in latest and " BPM" in latest
    assert latest.index("Open notation") < latest.index("Review and correct") < latest.index("Add a recording")
    assert "Studio" in seen["renamed"] and "Studio" in seen["roll"]


def test_phones_keep_the_links_of_the_page() -> None:
    css = (ROOT / "app" / "static" / "styles.css").read_text(encoding="utf-8")
    assert ".site-nav {\n    display: none" not in css and "min-height: 44px; padding: 0 .6rem" in css


def test_versions_count_every_chord_they_show() -> None:
    measures = [
        {"chordSymbol": "C", "chordChanges": []},
        {"chordSymbol": None, "chordChanges": [{"beat": 0.0, "symbol": "Am"}, {"beat": 2.0, "symbol": "C"}]},
        {"chordSymbol": None, "chordChanges": []},
    ]
    summary = version_summary({"id": "a"}, {"measures": measures, "counts": {"measures": 3, "chordSymbols": 1}}, stale=False, corrections_active=0)
    assert summary["score"]["chordSymbols"] == 3 and summary["score"]["chordsUsed"] == ["C", "Am"]
