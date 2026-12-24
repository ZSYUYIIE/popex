"""Where the drums do not say how long a bar is, the notes do (Cycle 162)."""

from __future__ import annotations

import json

import pytest

from app.score_api import score_meter
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node
from test_note_metre import FIRST, recording, song


def on_every_beat(pulses: int, bpm: float) -> list[dict]:
    """A kick on each beat and a snare on each second eighth: nothing says where a bar starts."""
    period = 60 / bpm
    return [
        {"timeSeconds": FIRST + (index + late) * period, "hits": [{"kind": kind, "confidence": 0.9}]}
        for index in range(pulses) for late, kind in ((0.0, "kick"), (0.5, "snare"))
    ]


@pytest.mark.parametrize("beats", [3, 4])
def test_the_notes_say_how_long_the_bar_is(beats: int) -> None:
    pulses = 24 * beats
    analysis, raw = recording(song(beats), pulses, 96.0, drums=on_every_beat(pulses, 96.0))
    # Loudness alone guesses wrong.
    analysis["timing"].update(meter=7 - beats, meterConfidence=0.13)
    meter, source, chance = score_meter(analysis, raw)
    assert (meter, source) == (beats, "notes") and chance >= 0.7


def test_a_faint_guess_of_three_is_not_a_waltz() -> None:
    # The same chord all the time: neither the drums nor the notes say anything.
    notes = [(beat, beat + 0.9, midi, 0.6) for beat in range(96) for midi in (48, 52, 55)]
    analysis, raw = recording(notes, 96, 96.0, drums=on_every_beat(96, 96.0))
    analysis["timing"].update(meter=3, meterConfidence=0.13)
    assert score_meter(analysis, raw) == (4, "fallback-4/4", None)
    analysis["timing"]["meterConfidence"] = 0.4
    assert score_meter(analysis, raw) == (3, "analysis", 0.4)
    analysis["timing"].update(meter=4, meterConfidence=0.13)
    assert score_meter(analysis, raw) == (4, "analysis", 0.13)


def test_older_scores_with_drums_are_flagged() -> None:
    record = {"score_version": "score-pipeline-" + "v45", "score_note_count": 40, "score_measure_count": 12, "percussion_event_count": 90}
    assert score_outdated_reason(record) == "open-meter"
    assert score_outdated_reason({**record, "percussion_event_count": 0}) != "open-meter"
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v51"}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"open-meter"}}}})}}));
""")["html"]
    assert "how many beats a bar has where the drums do not" in page
