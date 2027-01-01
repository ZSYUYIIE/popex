"""A draft that was cut off with PopEx says so and goes on from there (Cycle 207)."""

from __future__ import annotations

import json

import pytest

from test_frontend_score import _run_node


def shown(**steps: object) -> dict:
    job = {
        "id": "j", "title": "Song", "source_type": "upload", "status": "completed", "preparation": {"status": "completed"},
        "analysis": {"status": "completed"}, "draft": {"startUrl": "/api/jobs/j/draft", "canStart": True, "running": False, "progress": None}, **steps,
    }
    return _run_node(f"""
const job={json.dumps(job)};console.log(JSON.stringify({{state:t.deriveState(job).label,draft:t.renderDraft(job),card:t.renderJob(job)}}));
""")


def cut_off(step: str) -> dict:
    return {"status": "failed", "error": f"{step} was interrupted by a server restart."}


@pytest.mark.parametrize(
    "steps",
    [
        {"analysis": cut_off("Audio analysis")},
        {"transcription": cut_off("Raw transcription")},
        {"transcription": {"status": "completed"}, "harmony": cut_off("Harmonic context")},
        {"transcription": {"status": "completed"}, "score": {**cut_off("Score construction"), "available": False}},
    ],
)
def test_a_draft_that_was_cut_off_can_go_on(steps: dict) -> None:
    result = shown(**steps)
    assert result["state"] == "Draft interrupted"
    assert "PopEx was stopped while it drafted this score" in result["draft"] and ">Go on drafting</button>" in result["draft"]


def test_other_trouble_keeps_its_name() -> None:
    failed = {"status": "failed", "error": "The audio could not be read."}
    result = shown(transcription=failed)
    assert result["state"] == "Notes and drums need attention" and ">Draft the score</button>" in result["draft"]
    # Trouble beside an interruption is still trouble.
    assert shown(separation=failed, transcription=cut_off("Raw transcription"))["state"] == "Notes and drums need attention"


def test_a_running_draft_and_a_saved_score_are_not_interrupted() -> None:
    running = shown(transcription=cut_off("Raw transcription"), draft={"startUrl": "/d", "canStart": False, "running": True, "progress": None})
    assert running["state"] != "Draft interrupted"
    saved = shown(transcription=cut_off("Raw transcription"), score={"status": "completed", "available": True})
    assert ">Draft again</button>" in saved["card"]
