"""Bar 1 is the bar the music starts in (Cycle 142)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.beat_grid import build_beat_grid
from app.main import create_app
from app.note_model import ECHO_WARNING
from app.score_api import score_beat_grid
from app.score_pipeline import score_outdated_reason
from test_audio_chords_pipeline import write_analysis_audio
from test_frontend_score import SUMMARY, _run_node
from test_harmony_api import create_job, make_settings

BEATS = [0.5 * beat for beat in range(80)]  # 120 a minute, bar lines on every fourth
LINE = 8.0  # a bar line


def grid(music_start: float | None, **options):
    return build_beat_grid(BEATS, meter=4, end_seconds=39.0, bar_line_seconds=LINE, music_start=music_start, **options)


@pytest.mark.parametrize(
    ("start", "bar_one"),
    [
        (0.0, 0.0), (0.7, 0.0),  # the music starts in the first bar
        (2.0, 2.0), (4.3, 4.0), (12.9, 12.0),  # silence before it gets no bar
        (3.0, 2.0),  # an upbeat of two beats belongs to the bar it lies in
        (3.95, 4.0),  # a little early is still on the bar line
        (3.75, 2.0),  # half a beat early is an upbeat
    ],
)
def test_bar_one_is_the_bar_the_music_starts_in(start: float, bar_one: float) -> None:
    assert grid(start).seconds_at(0) == pytest.approx(bar_one, abs=0.01)


def test_the_bar_lines_themselves_do_not_move() -> None:
    before, after = grid(None), grid(9.1)
    assert before.seconds_at(0) == pytest.approx(0.0, abs=0.01) and after.seconds_at(0) == pytest.approx(8.0, abs=0.01)
    for bar in range(6):
        assert after.seconds_at(4 * bar) == pytest.approx(before.seconds_at(4 * bar + 16), abs=0.01)
    assert after.bar_phase_source == before.bar_phase_source == "musician"


def test_a_shorter_bar_stays_at_its_moment() -> None:
    late = grid(4.1, short_bars=[(12.0, 2)])
    assert late.seconds_at(0) == pytest.approx(4.0, abs=0.01)
    [index] = late.short
    assert late.seconds_at(index * 4) == pytest.approx(12.0, abs=0.05)


def test_a_note_that_is_left_out_of_the_score_does_not_open_it() -> None:
    note = lambda at, *warnings: {  # noqa: E731
        "startSeconds": at, "endSeconds": at + 0.4, "midiNote": 60, "confidence": 0.8, "sourceKind": "vocals", "warnings": list(warnings),
    }
    raw = {"percussionEvents": [], "pitchedNoteEvents": [note(0.1, ECHO_WARNING), *(note(6.0 + at / 2) for at in range(20))]}
    analysis = {"timing": {"beatsSeconds": BEATS, "tempoBpm": 120, "barLineSeconds": LINE, "tempoSource": "musician"}}
    assert score_beat_grid(analysis, raw, beats_per_measure=4).seconds_at(0) == pytest.approx(6.0, abs=0.05)


def test_a_draft_opens_with_music(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        assert client.post(f"/api/jobs/{job_id}/draft").status_code == 202
        score = client.get(f"/api/jobs/{job_id}/score/saved?includeMeasures=true").json()
    first = score["measures"][0]
    assert first["notes"] or first["percussionHits"]


def test_older_scores_are_flagged() -> None:
    record = {"score_version": "score-pipeline-" + "v44", "score_measure_count": 20, "score_note_count": 0}
    assert score_outdated_reason(record) == "first-bar"
    assert score_outdated_reason({**record, "score_measure_count": 1}) is None
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v66"}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"first-bar"}}}})}}));
""")["html"]
    assert "silence before the music could get a bar of its own" in page
