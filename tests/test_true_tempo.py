"""The tempo shown is the score's, and a chosen tempo that did not fit is not claimed (Cycle 106)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db
from app.library import version_summary
from app.main import create_app
from app.score_api import score_evidence_warnings
from app.score_pipeline import score_beat_tempo
from app.review_notes import to_act_on
from test_compound_stale import _six_eight_job
from test_frontend_score import DETAIL, SUMMARY, _run_node


def _entry(client: TestClient) -> dict:
    return client.get("/api/library").json()["unassigned"][0]


def test_the_tempo_is_counted_the_way_the_score_is_written() -> None:
    assert score_beat_tempo({"timing": {"tempoBpm": 84.22, "beatsPerMeasure": 4}}) == 84.22
    # Rounded once, where it is shown: 62.5 would be shown as 63 beside a score that says 62.
    assert score_beat_tempo({"timing": {"tempoBpm": 62.478, "beatsPerMeasure": 4}}) == 62.478
    assert score_beat_tempo({"timing": {"tempoBpm": 120.0, "beatsPerMeasure": 3, "compound": True}}) == 80.0
    assert score_beat_tempo({"timing": {"tempoBpm": 120.0, "beatsPerMeasure": 3, "compound": False}}) == 120.0
    for bad in ({}, {"timing": None}, {"timing": {"tempoBpm": True}}, {"timing": {"tempoBpm": "90"}}, {"timing": {"tempoBpm": 0}}):
        assert score_beat_tempo(bad) is None


def test_the_library_shows_the_scores_tempo_and_reads_it_from_older_scores(tmp_path: Path) -> None:
    settings, job_id = _six_eight_job(tmp_path)
    db.update_job(settings.database_path, job_id, tempo_bpm=200.0, score_tempo_bpm=None)
    before = db.get_job(settings.database_path, job_id)["updated_at"]
    with TestClient(create_app(settings)) as client:  # starting the app fills in what older scores lack
        entry, saved = _entry(client), client.get(f"/api/jobs/{job_id}/score/saved?includeMeasures=false").json()
        assert entry["tempoSource"] == "score"
        assert entry["tempoBpm"] == pytest.approx(saved["timing"]["tempoBpm"] / 1.5, abs=0.1)
        assert "score_tempo_bpm" not in json.dumps(client.get(f"/api/jobs/{job_id}").json())  # stays internal
    assert db.get_job(settings.database_path, job_id)["updated_at"] == before  # the recording did not change


@pytest.mark.parametrize(("kept", "read_again"), [(80.5, True), (80.4, False), (81.0, False)])
def test_a_tempo_kept_on_the_half_is_read_again(tmp_path: Path, kept, read_again) -> None:
    settings, job_id = _six_eight_job(tmp_path)
    exact = db.get_job(settings.database_path, job_id)["score_tempo_bpm"]
    db.update_job(settings.database_path, job_id, score_tempo_bpm=kept)
    before = db.get_job(settings.database_path, job_id)["updated_at"]
    with TestClient(create_app(settings)) as client:
        assert _entry(client)["tempoBpm"] == pytest.approx(exact if read_again else kept)
    assert db.get_job(settings.database_path, job_id)["updated_at"] == before


def test_drafting_again_records_the_new_tempo(tmp_path: Path) -> None:
    settings, job_id = _six_eight_job(tmp_path)
    recorded = db.get_job(settings.database_path, job_id)["score_tempo_bpm"]
    assert isinstance(recorded, float) and recorded > 0
    with pytest.raises(ValueError):
        db.record_score_tempo(settings.database_path, job_id, "x", 0)
    assert db.record_score_tempo(settings.database_path, job_id, "another-score.json", 90.0) is False


def test_without_a_score_the_library_says_that_the_tempo_is_an_estimate(tmp_path: Path) -> None:
    settings, job_id = _six_eight_job(tmp_path)
    db.update_job(settings.database_path, job_id, tempo_bpm=101.0, score_status="not_started")
    with TestClient(create_app(settings)) as client:
        entry = _entry(client)
    assert (entry["tempoBpm"], entry["tempoSource"]) == (101.0, "analysis")
    shown = _run_node('''
const row=extra=>libraryVersionMeta({durationSeconds:60,tempoBpm:101,...extra});
console.log(JSON.stringify({rough:row({tempoSource:"analysis"}),score:row({tempoSource:"score"})}));
''')
    assert "about 101 BPM" in shown["rough"]
    assert "101 BPM" in shown["score"] and "about" not in shown["score"]


def test_the_comparison_shows_each_scores_own_tempo() -> None:
    record = {"id": "a", "tempo_bpm": 160.0, "tempo_confidence": 0.4}
    document = {"timing": {"tempoBpm": 80.0, "beatsPerMeasure": 4, "tempoConfidence": 0.9}}
    scored = version_summary(record, document, stale=False, corrections_active=0)
    assert (scored["tempoBpm"], scored["tempoConfidence"], scored["tempoSource"]) == (80.0, 0.9, "score")
    waiting = version_summary(record, None, stale=False, corrections_active=0)
    assert (waiting["tempoBpm"], waiting["tempoConfidence"], waiting["tempoSource"]) == (160.0, 0.4, "analysis")


@pytest.mark.parametrize(
    ("chosen", "found", "extra", "says"),
    [
        (86, 84.2, {}, "followed at the tempo you chose (86 per minute)"),
        (100, 84.2, {}, "You chose 100 beats per minute"),
        (80, 120.5, {"compound": True, "meterSource": "musician"}, "followed at the tempo you chose (80 per minute)"),
        (120, 121.0, {"compound": True, "meterSource": "drums-and-bass"}, "followed at the tempo you chose (120 per minute)"),
    ],
)
def test_a_chosen_tempo_is_only_claimed_when_it_was_followed(chosen: int, found: float, extra: dict, says: str) -> None:
    evidence = {
        "meterSource": "drums-and-bass", "beatsPerMeasure": 3, "tempoBpm": found, "tempoConfidence": 0.9, "meterConfidence": 0.9,
        "tempoStable": True, "percussionEventCount": 20, "tempoRequest": chosen, **extra,
    }
    notes = [text for text in score_evidence_warnings({"warnings": []}, evidence) if "chose" in text.lower() and "minute" in text]
    assert len(notes) == 1 and says in notes[0]
    if says.startswith("You chose"):
        assert "84 per minute instead" in notes[0] and "Tap the tempo" in notes[0]


def test_an_answer_to_the_musicians_choice_stands_first() -> None:
    notes = ["Choose 2/4 under Time signature.", *(f"Fact {number}." for number in range(6)), "You chose 100 beats per minute, but no."]
    html = _run_node(f"""
t.setDetail("s",{json.dumps({**DETAIL, "warnings": notes, "notesToActOn": to_act_on(notes)})});
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{json.dumps(SUMMARY)}}})}}));
""")["html"]
    panel = html[html.index("Check by ear") :]
    assert panel.index("You chose 100") < panel.index("Choose 2/4") < panel.index("Fact 0")
