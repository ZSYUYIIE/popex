"""Without drums, the notes say how many beats make a bar and how fast they go (Cycle 97)."""

from __future__ import annotations

import json

import pytest

from app.bar_path import find_bars
from app.metre_from_notes import bar_chances
from app.score_api import score_beat_grid, score_compound, score_meter
from app.score_artifacts import ScoreArtifactValidationError, _validate_timing
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node

FIRST = 0.4
C, F, G, AM = (48, 52, 55), (53, 57, 60), (55, 59, 62), (57, 60, 64)


def song(beats: int, *, bars: int = 24, eighths: int = 1, pickup: int = 0, busy: bool = False):
    """Bass on beat 1, chords after it, and a tune with a long note on beat 1.

    ``eighths`` is how many tracked pulses one beat lasts. Returns notes in pulses.
    """
    notes, bar = [], beats * eighths
    for number in range(bars):
        start, chord = pickup + number * bar, (C, AM, F, G)[number % 4]
        notes.append((start, start + eighths, chord[0] - 12, 0.8))
        for beat in range(1, beats):
            notes += [(start + beat * eighths, start + (beat + 1) * eighths, midi, 0.6) for midi in chord]
        notes.append((start, start + bar - eighths, chord[2] + 24, 0.9))
        last = start + bar - eighths
        notes += [(last + step * eighths / 2, last + (step + 1) * eighths / 2, chord[step] + 24, 0.7) for step in (0, 1)]
        if busy:
            notes += [(start + step + 0.5, start + step + 1, chord[1] + 12, 0.5) for step in range(bar)]
    return notes


def recording(notes, pulses: int, bpm: float, *, drums=(), bass=False):
    """The saved analysis and transcription of ``notes`` with a tracked pulse."""
    period = 60 / bpm
    events = [
        {
            "id": f"n{index}",
            "startSeconds": FIRST + start * period,
            "endSeconds": FIRST + end * period,
            "midiNote": midi,
            "confidence": weight,
            "sourceKind": "bass" if bass and midi < 48 else "other",
        }
        for index, (start, end, midi, weight) in enumerate(sorted(notes))
    ]
    timing = {
        "tempoBpm": bpm, "tempoStable": True, "meter": 4, "meterConfidence": 0.3,
        "beatsSeconds": [FIRST + index * period for index in range(pulses)],
    }
    return {"timing": timing}, {"pitchedNoteEvents": events, "percussionEvents": list(drums)}


def bars_of(notes, pulses: int, bpm: float, **choices):
    return find_bars(notes, [index * 60 / bpm for index in range(pulses)], **choices)


@pytest.mark.parametrize("beats", [3, 4])
@pytest.mark.parametrize("pickup", [0, 1, 2])
def test_harmony_bass_and_long_notes_start_the_bar(beats: int, pickup: int) -> None:
    bars = bars_of(song(beats, pickup=pickup), 24 * beats + pickup, 90.0)
    assert bars is not None and bars.beats_per_bar == beats and not bars.halved and bars.slips == 0
    assert bars.first_bar % beats == pickup and bars.place_chance > 0.7


@pytest.mark.parametrize("beats", [3, 4])
@pytest.mark.parametrize("pickup", [0, 1])
def test_a_pulse_of_eighths_is_heard_as_one(beats: int, pickup: int) -> None:
    bars = bars_of(song(beats, eighths=2, pickup=pickup, bars=16), 16 * beats * 2 + pickup, 152.0, beats=beats)
    assert bars is not None and bars.beats_per_bar == beats and bars.halved
    assert bars.beats[bars.first_bar] == pytest.approx(pickup * 60 / 152.0)


@pytest.mark.parametrize("beats", [5, 7])
@pytest.mark.parametrize("pickup", [0, 2])
def test_five_and_seven_are_followed_when_they_are_chosen(beats: int, pickup: int) -> None:
    bars = bars_of(song(beats, pickup=pickup, bars=16), 16 * beats + pickup, 100.0, beats=beats)
    assert bars is not None and bars.beats_per_bar == beats and not bars.halved and bars.slips == 0
    assert bars.first_bar % beats == pickup


def test_the_notes_may_not_say() -> None:
    assert bars_of(song(4, bars=3), 12, 90.0) is None  # too short
    assert bars_of([], 96, 90.0) is None
    assert bars_of(song(3), 72, 90.0, beats=6) is None
    alike = [(pulse, pulse + 0.9, 60, 0.8) for pulse in range(96)]
    assert sum(bar_chances(alike, 96).values()) == pytest.approx(1.0)


def test_a_waltz_without_drums_is_drafted_in_three_at_its_own_tempo() -> None:
    analysis, raw = recording(song(3, eighths=2, bars=16), 96, 152.0)
    beats, source, chance = score_meter(analysis, raw)
    assert (beats, source) == (3, "notes") and chance > 0.5
    grid = score_beat_grid(analysis, raw, beats_per_measure=beats)
    assert grid.tempo_bpm == pytest.approx(76.0, abs=0.5)
    assert round(grid.beat_at(FIRST)) % 3 == 0


def test_the_drums_and_the_musician_come_first() -> None:
    analysis, raw = recording(song(3), 72, 90.0)
    assert score_meter(analysis, raw)[:2] == (3, "notes")
    assert score_meter(analysis, raw, "4/4")[:2] == (4, "musician")
    hits = [
        {"timeSeconds": FIRST + beat * 60 / 90, "hits": [{"kind": "kick" if beat % 2 == 0 else "snare", "confidence": 0.9}]}
        for beat in range(72)
    ]
    assert score_meter(*recording(song(3), 72, 90.0, drums=hits))[1] != "notes"
    tapped = {"timing": {**analysis["timing"], "tempoSource": "musician"}}
    assert score_beat_grid(tapped, raw, beats_per_measure=3).tempo_bpm == pytest.approx(90.0, abs=0.5)
    quick, quick_raw = recording(song(4, eighths=2, bars=16), 128, 152.0)
    counted = {"timing": {**quick["timing"], "tempoSource": "musician"}}
    assert score_beat_grid(counted, quick_raw, beats_per_measure=4).tempo_bpm == pytest.approx(152.0, abs=0.5)
    # A chosen 4/4 keeps four beats while the notes still place the beat.
    fast, fast_raw = recording(song(4, eighths=2, bars=16), 128, 152.0)
    assert score_beat_grid(fast, fast_raw, beats_per_measure=4).tempo_bpm == pytest.approx(76.0, abs=0.5)


def test_six_eight_from_a_bass_without_drums_still_works() -> None:
    notes = []
    for bar in range(32):
        chord = (C, AM, F, G)[bar % 4]
        notes += [(bar * 3, bar * 3 + 1.4, chord[0] - 12, 0.8), (bar * 3 + 1.5, bar * 3 + 2.9, chord[0] - 5, 0.8)]
        notes += [(bar * 3 + step / 2, bar * 3 + step / 2 + 0.45, chord[step % 3] + 12, 0.6) for step in range(6)]
    analysis, raw = recording(notes, 96, 90.0, bass=True)
    beats, source, _chance = score_meter(analysis, raw)
    assert beats == 3
    assert score_compound(analysis, raw, beats_per_measure=beats, meter_source=source) == "quarter"


def test_only_new_documents_may_name_the_notes() -> None:
    timing = {
        "tempoBpm": 76.0, "beatsPerMeasure": 3, "divisions": 4, "meterSource": "notes", "tempoConfidence": 0.5,
        "meterConfidence": 0.9, "tempoStable": True, "beatGrid": None, "swing": None, "compound": False,
    }
    assert _validate_timing(timing, 21) == (76.0, 3)
    with pytest.raises(ScoreArtifactValidationError):
        _validate_timing(timing, 20)


def test_older_scores_without_drums_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-v31", "score_note_count": 40, "score_measure_count": 12,
        "percussion_event_count": 0, "transcription_version": "stem-notes-onset-v31",
    }
    assert score_outdated_reason(record) == "note-metre"
    assert score_outdated_reason({**record, "percussion_event_count": 30}) != "note-metre"
    assert score_outdated_reason({**record, "score_meter_request": "3/4"}) != "note-metre"
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v69"}) is None
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"note-metre"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "in music without drums" in result["stale"]
