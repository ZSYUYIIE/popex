"""While a recording is worked on, one list of steps says so in one set of words (Cycle 140)."""

from __future__ import annotations

import json
from pathlib import Path
import re

import pytest

from test_frontend_score import SUMMARY, _run_node

ROOT = Path(__file__).resolve().parents[1]
STEPS = [
    ("separate", "Separating vocals, bass, drums and accompaniment"), ("transcribe", "Detecting notes and drum hits"),
    ("interpret", "Organising parts and rhythm"), ("harmonize", "Listening for chords"), ("score", "Writing the score"),
]


def draft(state: str, *, step: str = "", done: int = 0) -> dict:
    steps = [{"key": key, "label": label, "outcome": "ran" if place < done else None} for place, (key, label) in enumerate(STEPS)]
    return {"canStart": False, "running": True, "progress": {"state": state, "step": step, "message": "", "steps": steps}}


def card(job: dict) -> str:
    base = {"id": "r", "title": "Song", "source_type": "upload", "original_filename": "Song.wav", "status": "completed"}
    return _run_node(f"console.log(JSON.stringify({{html:t.renderJob({json.dumps({**base, **job})})}}));")["html"]


def badge(html: str) -> str:
    return re.search(r'<span class="status status-\w+"><span aria-hidden="true">[^<]*</span>([^<]*)<', html)[1]


def steps(html: str) -> list[tuple[str, str]]:
    return re.findall(r'draft-step-label">([^<]*)</span><span class="draft-step-state">([^<]*)<', html)


@pytest.mark.parametrize(
    ("stage", "analysis", "label", "text"),
    [
        ("validating", "not_started", "Getting the audio ready", "Checking the file"),
        ("detecting_beats", "processing", "Finding the beat and key", "Following the beat"),
    ],
)
def test_the_first_two_steps_are_in_the_same_list(stage: str, analysis: str, label: str, text: str) -> None:
    ready = analysis == "processing"
    html = card({
        "status": "completed" if ready else "processing", "preparation": {"status": "completed" if ready else "processing"},
        "analysis": {"status": analysis}, "stage": stage, "progress": 44, "message": "Inspecting source media with ffprobe.",
        "draft": draft("waiting"),
    })
    assert badge(html) == label
    listed = steps(html)
    assert [name for name, _state in listed] == ["Getting the audio ready", "Finding the beat and key", *(name for _key, name in STEPS)]
    assert dict(listed)[label] == "Working…" and [state for _name, state in listed].count("Working…") == 1
    assert text in html and "44%" in html
    assert "ffprobe" not in html and "status-grid" not in html
    assert "Review and correct" not in html  # there is nothing to review yet


@pytest.mark.parametrize(
    ("key", "part"), [("transcribe", "transcription"), ("interpret", "interpretation"), ("harmonize", "harmony"), ("score", "score")]
)
def test_the_badge_and_the_list_use_the_same_words(key: str, part: str) -> None:
    order = ["transcription", "interpretation", "harmony", "score"]
    job = {name: {"status": "completed"} for name in order[: order.index(part)]}
    done = [name for name, _label in STEPS].index(key)
    html = card({
        "preparation": {"status": "completed"}, "analysis": {"status": "completed"}, **job, part: {"status": "processing"},
        "draft": draft("running", step=key, done=done),
    })
    working = [name for name, state in steps(html) if state == "Working…"]
    assert working == [dict(STEPS)[key]] == [badge(html)]


def test_a_finished_score_shows_no_steps_of_preparation() -> None:
    html = card({
        "preparation": {"status": "completed"}, "analysis": {"status": "completed"}, "transcription": {"status": "completed"},
        "score": SUMMARY, "draft": {"canStart": True, "running": False, "startUrl": "/api/jobs/r/draft", "progress": None},
    })
    assert "Getting the audio ready" not in html and "Review and correct" in html


def test_a_recording_that_could_not_be_read_says_so_once() -> None:
    html = card({"status": "failed", "preparation": {"status": "failed"}, "stage": "failed", "error": "No sound was found in this file."})
    assert badge(html) == "The audio needs attention"
    assert "job-progress" not in html and "No sound was found in this file." in html


def test_the_name_and_length_are_not_repeated_or_made_up() -> None:
    html = card({"title": "Song.wav", "duration_seconds": 0, "status": "processing", "draft": draft("waiting")})
    assert html.count(">Song.wav<") == 1 and "0:00" not in html


def test_stage_messages_name_no_tools() -> None:
    source = (ROOT / "app" / "media.py").read_text(encoding="utf-8")
    messages = re.findall(r'stage_callback\(\s*"\w+",\s*"([^"]*)"', source)
    assert len(messages) >= 3
    assert not [message for message in messages if re.search(r"ffprobe|ffmpeg|PCM|kHz", message, re.IGNORECASE)]
