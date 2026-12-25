"""The key is said in the same words everywhere, and named only when it is clear (Cycle 229)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db
from app.library import version_summary
from app.main import create_app
from app.score_artifacts import load_score_artifact
from app.tonal_context import score_key_text
from test_compound_stale import _six_eight_job
from test_frontend_score import ROLL_DETAIL, _run_node

ROOT = Path(__file__).resolve().parents[1]


def _tonality(confidence: float, fifths: int | None, mode: str = "none", **extra) -> dict:
    return {
        "primaryCandidate": {"displayName": "G# minor", "confidence": confidence},
        "keySignature": None if fifths is None else {"fifths": fifths, "mode": mode}, **extra,
    }


@pytest.mark.parametrize(
    ("tonality", "said"),
    [
        (_tonality(0.8, 5, "minor"), "G# minor"),
        (_tonality(0.4, 5), "5 sharps"),
        (_tonality(0.4, -1), "1 flat"),
        (_tonality(0.4, 0), "no sharps or flats"),
        (_tonality(0.3, None), "no clear key"),
        ({"primaryCandidate": None, "keySignature": None}, "no clear key"),
        (None, "no clear key"),
    ],
)
def test_the_key_of_a_score_in_words(tonality: dict | None, said: str) -> None:
    assert score_key_text({"tonality": tonality}) == said


def test_the_library_says_what_the_score_says_and_not_the_first_estimate(tmp_path: Path) -> None:
    settings, job_id = _six_eight_job(tmp_path)
    saved = db.get_job(settings.database_path, job_id)
    said = score_key_text(load_score_artifact(job_id, settings, artifact_file_name=saved["score_artifact_file_name"]))
    assert saved["score_key_name"] == said
    db.update_job(settings.database_path, job_id, key_symbol="F# major", score_key_name=None)
    before = db.get_job(settings.database_path, job_id)["updated_at"]
    entry = lambda client: client.get("/api/library").json()["unassigned"][0]  # noqa: E731
    with TestClient(create_app(settings)) as client:  # starting the app fills in what older scores lack
        assert (entry(client)["keySymbol"], entry(client)["keySource"]) == (said, "score")
        db.update_job(settings.database_path, job_id, score_key_name=None)
        assert (entry(client)["keySymbol"], entry(client)["keySource"]) == (None, None)
        db.update_job(settings.database_path, job_id, score_status="not_started")
        assert (entry(client)["keySymbol"], entry(client)["keySource"]) == ("F# major", "analysis")
    assert before is not None
    with pytest.raises(ValueError):
        db.record_score_key(settings.database_path, job_id, "x", "")
    assert db.record_score_key(settings.database_path, job_id, "another-score.json", "G major") is False


def test_the_start_page_says_the_same_beside_the_preview() -> None:
    detail = {**ROLL_DETAIL, "createdAt": "2026-10-01T00:00:00+00:00"}
    shown = _run_node(f"""
const show=(id,tonality)=>{{const detail=JSON.parse(JSON.stringify({json.dumps(detail)}));detail.tonality=tonality;
  for(let i=0;i<20;i++)detail.measures[0].notes.push({{id:"n"+i,midiNote:60+i%12,quantizedBeat:i%4,quantizedDurationBeats:.5,confidence:.9,sourceKind:"other"}});
  t.setDetail(id,detail);renderHeroRoll([{{id,title:"Take"}}]);
  return {{roll:t.getElement("#hero-roll").innerHTML,copy:t.getElement("#hero-copy").innerHTML}}}};
console.log(JSON.stringify({{unsure:show("a",{json.dumps(_tonality(0.4, 5))}),sure:show("b",{json.dumps(_tonality(0.8, 5, "minor"))}),none:show("c",{json.dumps(_tonality(0.3, None))})}}));
""")
    assert "<strong>5 sharps</strong>" in shown["unsure"]["roll"] and "5 sharps ·" in shown["unsure"]["copy"]
    assert "minor" not in shown["unsure"]["roll"] + shown["unsure"]["copy"]
    assert "<strong>G# minor</strong>" in shown["sure"]["roll"] and "G# minor ·" in shown["sure"]["copy"]
    assert ">Key " not in shown["none"]["roll"] and "no clear key ·" in shown["none"]["copy"]


def test_the_comparison_says_it_the_same_way() -> None:
    def version(tonality: dict | None, **extra) -> dict:
        document = {"measures": [], "tonality": tonality, **extra}
        record = {"id": "a", "key_symbol": "F# major", "key_confidence": 0.6}
        return version_summary(record, None if tonality is None else document, stale=False, corrections_active=0)

    change = {"startMeasure": 8, "keySignature": {"fifths": 0, "mode": "none"}, "displayName": None}
    data = {"versions": [
        version(_tonality(0.4, 5, keyChanges=[change])), version(_tonality(0.8, 5, "minor")),
        version(_tonality(0.8, 2, chosenKey=True)), version(None),
    ]}
    html = _run_node(f"""
t.setFetch(async url=>({{ok:true,status:200,json:async()=>url.includes("comparison")?{json.dumps(data)}:{{versionKinds:[],unassigned:[],compositions:[{{id:"s",title:"Song",url:"/api/compositions/s",comparisonUrl:"/api/compositions/s/comparison",arrangements:[]}}]}}}}));
await loadLibrary();
const button={{dataset:{{action:"compare-versions",songId:"s",url:"/api/compositions/s/comparison",focusKey:"k"}}}};button.closest=()=>button;
await t.getListener("#library","click")({{target:button}});
console.log(JSON.stringify({{html:t.getElement("#library").innerHTML}}));
""")["html"]
    row = html[html.index('<th scope="row" role="rowheader">Key</th>') :]
    cells = row[: row.index("</tr>")].split('<td role="cell">')[1:]
    assert cells[0].startswith("5 sharps ") and "B major or G# minor, changes in bar 9" in cells[0]
    assert cells[1].startswith("G# minor ") and "80% sure" in cells[1]
    assert cells[2].startswith("2 sharps ") and "your choice" in cells[2]
    assert cells[3].startswith("F# major ") and "rough estimate" in cells[3]
    assert "Tonal context" not in html and "baseline" not in html


def test_the_file_picker_says_once_whether_a_file_is_chosen() -> None:
    """The browser's own "No file chosen" stays there after a file is dropped, so only its button shows."""
    styles = (ROOT / "app" / "static" / "styles.css").read_text(encoding="utf-8")
    picker = styles[styles.index(".drop-zone input {") :]
    assert "font-size: 0;" in picker[: picker.index("}")]
    button = picker[picker.index(".drop-zone input::file-selector-button {") :]
    assert "font: 650 .88rem" in button[: button.index("}")]


def test_controls_without_a_border_show_the_focus_with_an_outline() -> None:
    styles = (ROOT / "app" / "static" / "styles.css").read_text(encoding="utf-8")
    general = styles.index("input:focus-visible, select:focus-visible {")
    outlined = styles.index('input:is([type="file"], [type="checkbox"], [type="radio"], [type="range"]):focus-visible {')
    assert outlined > general and "outline: 2px solid var(--accent);" in styles[outlined : styles.index("}", outlined)]
