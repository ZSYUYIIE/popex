"""Kicks and snares that nobody plays in swing are left out of the score (Cycle 407)."""

from __future__ import annotations

from pathlib import Path

import pytest

import test_score_percussion as drums
from app import score_pipeline
from app.jazz_kit import without_unplayed
from test_score_api import make_settings


def strokes(kind: str, confidences: list[float], source: str = "full_mix") -> list[dict]:
    return [{"rawKind": kind, "confidence": confidence, "sourceKind": source} for confidence in confidences]


RIDE, PLUCKS, BODIES = strokes("cymbal", [0.5] * 40), strokes("kick", [0.45] * 30 + [0.9] * 3), strokes("snare", [0.5] * 20 + [0.8])


def test_a_drum_without_a_sure_stroke_is_left_out() -> None:
    kept, left_out = without_unplayed([*RIDE, *PLUCKS, *BODIES])
    assert kept == RIDE and left_out == {"bass drum": 33, "snare and tom": 21}


def test_a_drum_that_is_played_keeps_its_weak_strokes_too() -> None:
    kicks, snares = strokes("kick", [0.5] * 10 + [0.99] * 10), strokes("snare", [0.6] * 5 + [0.95] * 5)
    assert without_unplayed([*RIDE, *kicks, *snares]) == ([*RIDE, *kicks, *snares], {})
    assert without_unplayed([]) == ([], {})


def test_separated_drums_stay() -> None:
    stem = strokes("kick", [0.45] * 30, "drums")
    assert without_unplayed(stem) == (stem, {})


@pytest.mark.parametrize("swings", [True, False])
@pytest.mark.parametrize("with_ride", [True, False])
def test_the_score_says_what_it_leaves_out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, swings: bool, with_ride: bool) -> None:
    events = [
        {"id": f"k{index}", "sourceKind": "full_mix", "timeSeconds": index * 0.5, "strength": 0.8,
         "hits": [{"kind": "kick", "confidence": 0.5}, *([{"kind": "cymbal", "confidence": 0.9}] if with_ride else [])]}
        for index in range(4)
    ]
    monkeypatch.setattr(drums, "percussion_events", lambda: events)
    collected = score_pipeline.collect_score_evidence
    monkeypatch.setattr(score_pipeline, "collect_score_evidence", lambda *given: {**collected(*given), "swings": swings})
    settings = make_settings(tmp_path)
    _job, details = drums.build_and_load(settings, drums.create_drum_job(settings))
    kinds = [hit["rawKind"] for hit in drums.all_hits(details)]
    assert kinds.count("kick") == (0 if swings else 4) and kinds.count("cymbal") == 4 * with_ride
    assert any("left out: 4 for the bass drum" in warning for warning in details["warnings"]) == swings
    assert details["counts"]["percussionEvents"] == 4  # what was heard stays on record
