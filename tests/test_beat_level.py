"""A slow song whose eighths were tracked as beats is written at its own tempo (Cycle 85)."""

from __future__ import annotations

import json

import pytest

from app.beat_grid import halved_beats
from app.score_api import score_beat_grid, score_meter
from app.score_pipeline import score_outdated_reason
from test_bar_start import AM, C, F, G
from test_frontend_score import SUMMARY, _run_node

FIRST = 0.4


def beats(tempo: float = 140.0, count: int = 96) -> list[float]:
    return [FIRST + index * 60 / tempo for index in range(count)]


def groove(pattern: dict[str, tuple[float, ...]], length: int, tempo: float = 140.0, count: int = 96):
    """Repeat ``voice -> beats`` every ``length`` tracked beats; returns (hits, onsets)."""
    hits = []
    for start in range(0, count - length + 1, length):
        for voice, places in pattern.items():
            hits += [(FIRST + (start + place) * 60 / tempo, voice) for place in places]
    return [hit for hit in hits if hit[1] in ("low", "mid")], sorted({seconds for seconds, _voice in hits})


def halve(pattern, length, tempo: float = 140.0, **options):
    hits, onsets = groove(pattern, length, tempo)
    return halved_beats(beats(tempo), drum_hits=hits, onsets=onsets, **options)


BALLAD = {"low": (0, 5), "mid": (2, 6), "hat": tuple(range(8))}


def test_a_ballad_counted_in_eighths_keeps_the_beats_the_snare_falls_on() -> None:
    assert halve(BALLAD, 8) == pytest.approx(beats()[0::2])
    late = {voice: tuple(place + 1 for place in places) for voice, places in BALLAD.items()}
    assert halve(late, 8) == pytest.approx(beats()[1::2])


@pytest.mark.parametrize(
    ("pattern", "length"),
    [
        ({"low": (0, 2), "mid": (1, 3), "hat": (0, 1, 2, 3)}, 4),  # fast rock in quarters: snare on 2 and 4
        ({"low": (0, 2.5), "mid": (2,), "hat": (0, 0.5, 1, 1.5, 2, 2.5, 3, 3.5)}, 4),  # half-time feel with eighths
        ({"low": (0,), "mid": (1, 2), "hat": (0, 1, 2)}, 3),  # a waltz
        ({"low": (0,), "mid": (3,), "hat": tuple(range(6))}, 6),  # 6/8 tracked in eighths, handled as 6/8
        ({"low": (0, 1, 2, 3), "hat": (0, 1, 2, 3)}, 4),  # no snare to tell
    ],
)
def test_other_grooves_keep_their_tempo(pattern, length) -> None:
    assert halve(pattern, length) is None


def test_a_moderate_tempo_is_never_halved() -> None:
    assert halve(BALLAD, 8, tempo=100.0) is None
    assert halved_beats([0.0, 0.4], drum_hits=[]) is None
    assert halved_beats(None) is None


def played(progression, length: int, step: float, tempo: float = 160.0):
    """One chord every ``length`` tracked beats, struck every ``step`` beats."""
    period = 60 / tempo
    notes = []
    for index in range(int(96 / step)):
        beat = index * step
        chord = progression[int(beat // length) % len(progression)]
        notes += [(FIRST + beat * period, FIRST + (beat + step * 0.9) * period, midi, 0.8) for midi in chord]
    return notes


def test_without_drums_the_length_of_the_chords_decides() -> None:
    assert halved_beats(beats(160.0), notes=played((C, AM, F, G), 8, 1)) == pytest.approx(beats(160.0)[0::2])
    assert halved_beats(beats(160.0), notes=played((C, AM, F, G), 4, 1)) is None  # a chord every four beats
    assert halved_beats(beats(160.0), notes=played((C, AM, F, G), 8, 0.5)) is None  # eighths between the beats
    assert halved_beats(beats(120.0), notes=played((C, AM, F, G), 8, 1, 120.0)) is None  # not fast enough to say


def test_the_score_and_its_meter_use_the_halved_beats() -> None:
    hits, onsets = groove(BALLAD, 8)
    kinds = {"low": "kick", "mid": "snare"}
    by_time = {seconds: [] for seconds in onsets}
    for seconds, voice in hits:
        by_time[seconds].append({"kind": kinds[voice], "confidence": 0.9})
    raw = {
        "pitchedNoteEvents": [],
        "percussionEvents": [
            {"timeSeconds": seconds, "hits": found or [{"kind": "closed_hihat", "confidence": 0.9}]}
            for seconds, found in by_time.items()
        ],
    }
    analysis = {"timing": {"beatsSeconds": beats(), "meter": 4, "meterConfidence": 0.5}}
    assert score_meter(analysis, raw)[0] == 4
    grid = score_beat_grid(analysis, raw, beats_per_measure=4)
    assert grid is not None and grid.tempo_bpm == pytest.approx(70.0, abs=0.1)
    # The snare falls on beats 2 and 4.
    assert {round(grid.beat_at(seconds)) % 4 for seconds, voice in hits if voice == "mid"} == {1, 3}


def test_only_older_scores_tracked_fast_enough_are_flagged() -> None:
    record = {"score_version": "score-pipeline-v26", "score_note_count": 12, "tempo_bpm": 140.0}
    assert score_outdated_reason(record) == "beat-level"
    assert score_outdated_reason({**record, "tempo_bpm": 100.0}) != "beat-level"
    assert score_outdated_reason({**record, "tempo_bpm": None}) != "beat-level"
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v65"}) is None
    without_drums = {"score_version": "score-pipeline-v64", "score_note_count": 12, "percussion_event_count": 0, "tempo_bpm": 116.0}
    assert score_outdated_reason(without_drums) == "beat-level"
    for changed in (
        {"percussion_event_count": 90}, {"tempo_bpm": 90.0}, {"score_note_count": 0}, {"score_version": "score-pipeline-v65"},
        {"score_tempo_request": 116}, {"score_tapped_beats_request": json.dumps([n * 0.52 for n in range(40)])},
    ):  # fmt: skip
        assert score_outdated_reason({**without_drums, **changed}) is None
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"beat-level"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "twice the tempo you count" in result["stale"]
