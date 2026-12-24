"""Chord and bass changes help find the first beat of the bar (Cycle 81)."""

from __future__ import annotations

import json

import pytest

from app.beat_grid import build_beat_grid
from app.score_api import score_beat_grid
from app.score_artifacts import ScoreArtifactValidationError, _validate_beat_grid
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node

BEAT = 0.5
FIRST = 0.4
C, F, G, AM = (48, 52, 55), (53, 57, 60), (55, 59, 62), (57, 60, 64)


def beats(count: int = 64) -> list[float]:
    return [FIRST + index * BEAT for index in range(count)]


def chords(progression, *, first_beat: int, length: int = 4, count: int = 64):
    """One chord every ``length`` beats, the first on grid beat ``first_beat``."""
    notes = []
    for index, start in enumerate(range(first_beat - length, count, length)):
        chord = progression[index % len(progression)]
        at = FIRST + start * BEAT
        notes += [(max(0.0, at), at + length * BEAT * 0.95, midi, 0.8) for midi in chord if at + length * BEAT > 0.1]
        notes.append((max(0.0, at), at + BEAT, chord[0] - 12, 0.8))
    return notes


def drums(first_beat: int, *, kick=(0, 2), snare=(1, 3), count: int = 64):
    hits = []
    for beat in range(count):
        position = (beat - first_beat) % 4
        hits += [(FIRST + beat * BEAT, "low")] * (position in kick) + [(FIRST + beat * BEAT, "mid")] * (position in snare)
    return hits


def build(meter: int = 4, **evidence):
    grid = build_beat_grid(beats(), meter=meter, end_seconds=32.0, **evidence)
    assert grid is not None
    return grid


def starts_on(grid, beat: int, meter: int = 4) -> bool:
    return round(grid.beat_at(FIRST + beat * BEAT)) % meter == 0


@pytest.mark.parametrize("first_beat", range(4))
def test_a_kick_on_1_and_3_alike_is_settled_by_the_chords(first_beat: int) -> None:
    grid = build(drum_hits=drums(first_beat), notes=chords((C, AM, F, G), first_beat=first_beat))
    assert starts_on(grid, first_beat)
    assert grid.bar_phase_source == "drums-and-harmony" and grid.bar_phase_confidence > 0.5


@pytest.mark.parametrize("first_beat", range(4))
def test_without_drums_the_chords_alone_find_beat_1(first_beat: int) -> None:
    grid = build(notes=chords((C, G, F, G), first_beat=first_beat))
    assert starts_on(grid, first_beat) and grid.bar_phase_source == "harmony"


@pytest.mark.parametrize("first_beat", range(3))
def test_a_waltz_without_drums_starts_where_the_chord_changes(first_beat: int) -> None:
    grid = build(3, notes=chords((C, F, G), first_beat=first_beat, length=3))
    assert starts_on(grid, first_beat, 3) and grid.bar_phase_source == "harmony"


@pytest.mark.parametrize("first_beat", range(4))
def test_a_half_time_groove_starts_on_its_kick(first_beat: int) -> None:
    grid = build(drum_hits=drums(first_beat, kick=(0,), snare=(2,)), notes=chords((C, AM, F, G), first_beat=first_beat))
    assert starts_on(grid, first_beat) and grid.bar_phase_source == "drums"


def test_a_chord_pushed_an_eighth_early_keeps_its_bar() -> None:
    pushed = [(max(0.0, start - BEAT / 2), end - BEAT / 2, midi, weight) for start, end, midi, weight in chords((C, AM, F, G), first_beat=2)]
    assert starts_on(build(drum_hits=drums(2), notes=pushed), 2)


@pytest.mark.parametrize("first_beat", range(4))
def test_when_nothing_settles_it_bars_still_agree_with_the_backbeat(first_beat: int) -> None:
    # Two chords take turns on beats 1 and 3 and the kick plays both: beat 1 or 3 is a guess, 2 or 4 is wrong.
    evidence = {"drum_hits": drums(first_beat), "notes": chords((C, G), first_beat=first_beat, length=2)}
    grid = build(**evidence)
    assert grid.bar_phase_source == "none" and grid.bar_phase_confidence is None
    assert starts_on(grid, first_beat) or starts_on(grid, first_beat + 2)


def _loop(loop, first_beat: int):
    # The helper starts one chord early, so the loop's first chord falls on `first_beat` when it comes second.
    grid = build(drum_hits=drums(first_beat), notes=chords((loop[-1], *loop[:-1]), first_beat=first_beat, length=2))
    return grid, starts_on(grid, first_beat), starts_on(grid, first_beat + 2)


@pytest.mark.parametrize("first_beat", range(4))
@pytest.mark.parametrize("loop", [(C, G, AM, F), (AM, F, C, G)])
def test_a_loop_with_two_chords_a_bar_starts_where_the_harmony_moves_further(loop, first_beat: int) -> None:
    _grid, on_the_first_chord, _half_a_bar_off = _loop(loop, first_beat)
    assert on_the_first_chord


@pytest.mark.parametrize("first_beat", range(4))
@pytest.mark.parametrize("loop", [(C, AM, F, G), (C, F, AM, G)])
def test_a_loop_that_moves_further_inside_the_bar_is_never_called_sure(loop, first_beat: int) -> None:
    grid, on_the_first_chord, half_a_bar_off = _loop(loop, first_beat)
    assert on_the_first_chord or half_a_bar_off
    assert grid.bar_phase_source == "none" and grid.bar_phase_confidence is None


@pytest.mark.parametrize("missed", range(0, 64, 9))
def test_a_kick_heard_a_little_unevenly_does_not_outvote_the_chords(missed: int) -> None:
    hits = [hit for hit in drums(0) if not (hit[1] == "low" and round((hit[0] - FIRST) / BEAT) % 8 == 0)]
    hits = hits[missed % 3 :]
    grid = build(drum_hits=hits, notes=chords((C, AM, F, G), first_beat=0))
    assert starts_on(grid, 0)


def test_one_chord_throughout_says_nothing() -> None:
    held = [(FIRST + beat * BEAT, FIRST + (beat + 0.9) * BEAT, midi, 0.8) for beat in range(64) for midi in C]
    grid = build(notes=held)
    assert grid.bar_phase_source == "none" and grid.bar_phase_confidence is None


def test_a_clear_kick_and_snare_outweigh_a_faint_change() -> None:
    # The top note of one chord moves on beat 3 of every bar.
    notes = []
    for beat in range(64):
        top = 55 if (beat % 8) < 2 or (beat % 8) >= 6 else 57
        notes += [(FIRST + beat * BEAT, FIRST + (beat + 0.95) * BEAT, midi, 0.8) for midi in (36, 48, 52, 60, top)]
    grid = build(drum_hits=drums(0, kick=(0,)), notes=notes)
    assert starts_on(grid, 0) and grid.bar_phase_source == "drums-and-harmony"


def test_broken_notes_are_ignored() -> None:
    notes = chords((C, AM, F, G), first_beat=1)
    odd = [(float("nan"), 1.0, 60, 0.5), (2.0, 1.0, 60, 0.5), (900.0, 901.0, 60, 0.5)]
    assert starts_on(build(notes=notes + odd), 1)
    raw = {
        "pitchedNoteEvents": [
            {"startSeconds": start, "endSeconds": end, "midiNote": midi, "confidence": weight} for start, end, midi, weight in notes
        ]
        + ["x", {"startSeconds": True, "endSeconds": 1, "midiNote": 60, "confidence": 1}, {}],
        "percussionEvents": [],
    }
    grid = score_beat_grid({"timing": {"beatsSeconds": beats()}}, raw, beats_per_measure=4)
    assert grid is not None and starts_on(grid, 1) and grid.bar_phase_source == "harmony"


def test_the_new_sources_need_schema_18() -> None:
    summary = build(notes=chords((C, G, F, G), first_beat=1)).summary()
    _validate_beat_grid(summary, 18)
    with pytest.raises(ScoreArtifactValidationError):
        _validate_beat_grid(summary, 17)
    _validate_beat_grid({**summary, "barPhaseSource": "drums"}, 17)


def test_older_scores_are_flagged_and_the_page_says_why() -> None:
    record = {"score_version": "score-pipeline-v24", "score_note_count": 12}
    assert score_outdated_reason(record) == "bar-start"
    assert score_outdated_reason({**record, "score_note_count": 0}) is None
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v55"}) is None
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"bar-start"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "chord and bass changes helped find beat 1" in result["stale"]
