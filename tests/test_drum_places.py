"""Only a hit that misses the beats of the score itself is called hard to place (Cycle 164)."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

import app.main
from app.beat_grid import build_beat_grid
from app.score_construction import build_score_document
from test_beat_grid import note, steady_beats
from test_harmony_api import make_settings
from test_score_corrections import build, client_for, saved
from test_score_percussion import create_drum_job

FALSE_ALARM = "113 drum hits had no clear place in the rhythm and are written at the nearest one."


def score_of(seconds: float, *, grid: bool) -> dict:
    """One kick that an earlier step, on beats of its own, could not place."""
    beats = steady_beats(120.0, 32, first=0.0)
    kick = {
        "eventId": "r000001", "hitIndex": 0, "sourceKind": "drums", "rawKind": "kick", "broadVoice": "low_drum",
        "resolved": True, "timeSeconds": seconds, "strength": 0.8, "confidence": 0.9, "interpretationPlacement": "unassigned",
    }
    return build_score_document(
        [note("n", 0.0, 0.5)], tempo_bpm=120.0, beats_per_measure=4, percussion_hits=[kick],
        beat_grid=build_beat_grid(beats, meter=4, end_seconds=beats[-1]) if grid else None,
    )


def hits_of(document: dict) -> list[dict]:
    return [hit for measure in document["measures"] for hit in measure["percussionHits"]]


def test_a_hit_on_the_beat_of_the_score_has_a_clear_place() -> None:
    (hit,) = hits_of(score_of(4.0, grid=True))
    assert hit["interpretationPlacement"] is None and hit["quantizationShiftSeconds"] == pytest.approx(0.0, abs=0.01)
    (hit,) = hits_of(score_of(4.0, grid=False))
    assert hit["interpretationPlacement"] == "unassigned"


def test_a_saved_score_no_longer_raises_the_false_alarm(tmp_path: Path, monkeypatch) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        load, grid = app.main._load_saved_score_for_http, {"version": "beat-grid-v1"}

        def as_saved_before(*args):
            document = copy.deepcopy(load(*args))
            document["counts"]["unplacedPercussionHits"] = 113
            document["warnings"].append(FALSE_ALARM)
            document["timing"]["beatGrid"] = grid
            return document

        monkeypatch.setattr(app.main, "_load_saved_score_for_http", as_saved_before)
        details = saved(client, job_id)
        assert FALSE_ALARM not in details["warnings"] and details["counts"]["unplacedPercussionHits"] == 0
        # On one constant tempo the earlier step used the beats of the score.
        grid = None
        details = saved(client, job_id)
        assert FALSE_ALARM in details["warnings"] and details["counts"]["unplacedPercussionHits"] == 113
