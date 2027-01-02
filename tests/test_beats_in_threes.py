"""A song in four whose beats divide in three is written in 12/8 (Cycle 184)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app import score_api
from app.beat_grid import BeatGrid
from app.beats_in_threes import grid_in_threes, in_threes
from app.score_artifacts import ScoreArtifactValidationError, _validate_chord_changes
from app.score_pipeline import _map_harmony

BEAT = 0.9  # about 67 dotted quarters per minute
CHORDS = ((0, 4, 7), (9, 0, 4), (5, 9, 0), (7, 11, 2))


def ballad(places: tuple[float, ...], bars: int = 16, meter: int = 4) -> dict:
    """Broken chords with a bass and a backbeat; ``places`` are where notes start in every beat."""
    notes, hits = [], []
    for beat in range(bars * meter):
        root, third, fifth = CHORDS[beat // meter % 4]
        at = 1.0 + beat * BEAT
        hits.append({"timeSeconds": at, "hits": [{"kind": "kick" if beat % 2 == 0 else "snare", "confidence": 0.9}]})
        if beat % meter == 0:
            notes.append((at, at + 2 * BEAT, 36 + root, "mix_bass"))
        for number, place in enumerate(places):
            notes.append((at + place * BEAT, at + place * BEAT + 0.25, 60 + (root, third, fifth)[number % 3], "mix_chords"))
    return {
        "pitchedNoteEvents": [
            {"id": f"p{i}", "sourceKind": kind, "startSeconds": start, "endSeconds": end, "midiNote": midi, "confidence": 0.7, "warnings": []}
            for i, (start, end, midi, kind) in enumerate(sorted(notes))
        ],
        "percussionEvents": hits, "warnings": [],
    }


def tracked(bars: int = 16, meter: int = 4) -> dict:
    return {"tempoBpm": 60 / BEAT, "beatsSeconds": [1.0 + beat * BEAT for beat in range(bars * meter)], "tempoStable": True}


@pytest.fixture(autouse=True)
def tempo_as_tracked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(score_api, "timing_the_drums_support", lambda _job, _settings, timing, **_kinds: dict(timing))


def written(record: dict, raw: dict) -> tuple[dict, tuple, str | None, BeatGrid | None]:
    timing = score_api.score_timing("job", None, record, tracked(), raw)
    analysis, request = {"timing": timing}, record.get("score_meter_request")
    meter = score_api.score_meter(analysis, raw, request)
    compound = score_api.score_compound(analysis, raw, beats_per_measure=meter[0], meter_source=meter[1], request=request)
    grid = score_api.score_beat_grid(analysis, raw, beats_per_measure=meter[0], compound=compound)
    return timing, meter, compound, grid


THIRDS, SHUFFLE, STRAIGHT = (0, 1 / 3, 2 / 3), (0, 2 / 3), (0, 0.5)


def test_a_ballad_in_threes_is_written_in_twelve_eight() -> None:
    timing, (meter, source, _confidence), compound, grid = written({}, ballad(THIRDS))
    assert (meter, compound) == (6, "quarter") and source != "fallback-4/4"
    assert grid is timing["barsInThrees"] and grid.meter == 6 and grid.tempo_bpm == pytest.approx(1.5 * 60 / BEAT, rel=0.01)
    # The three notes of a beat are three eighths, half a quarter apart, and bars start where they did.
    places = [grid.beat_at(1.0 + 8 * BEAT + third * BEAT / 3) % 6 for third in range(3)]
    assert [place - places[0] for place in places] == pytest.approx([0, 0.5, 1.0], abs=0.02)
    assert places[0] % 6 == pytest.approx(0, abs=0.05) or places[0] % 3 == pytest.approx(0, abs=0.05)


@pytest.mark.parametrize("places", [SHUFFLE, STRAIGHT, (0,)])
def test_a_shuffle_and_straight_eighths_stay_in_four(places: tuple[float, ...]) -> None:
    timing, (meter, _source, _confidence), compound, grid = written({}, ballad(places))
    assert "barsInThrees" not in timing and (meter, compound) == (4, None) and grid.meter == 4


def test_triplets_over_a_cymbal_that_swings_stay_in_four(monkeypatch: pytest.MonkeyPatch) -> None:
    followed = score_api._at_written_speed
    monkeypatch.setattr(score_api, "_at_written_speed", lambda *given: {**followed(*given), "swings": True})
    timing, (meter, _source, _confidence), compound, _grid = written({}, ballad(THIRDS))
    assert "barsInThrees" not in timing and (meter, compound) == (4, None)


def test_the_musicians_time_signature_decides() -> None:
    timing, meter, compound, grid = written({"score_meter_request": "4/4"}, ballad(THIRDS))
    assert "barsInThrees" not in timing and meter[:2] == (4, "musician") and compound is None and grid.meter == 4


def test_thirds_have_to_be_common_on_both_sides_and_the_beat_slow() -> None:
    both = [beat + place for beat in range(20) for place in THIRDS]
    assert in_threes(both, 70) and in_threes(both, 140) and not in_threes(both, 150)
    half = [*both, *(beat + 0.5 for beat in range(36))]  # half of the other notes are on thirds
    assert in_threes(half, 130, drummed=True) and not in_threes(half, 130) and not in_threes(half, 110, drummed=True)
    swing = [*(beat + 2 / 3 for beat in range(60)), *(beat + 1 / 3 for beat in range(4))]
    assert not in_threes(swing, 130, drummed=True)
    assert not in_threes([beat + place for beat in range(20) for place in SHUFFLE], 70)
    assert not in_threes(both[:30], 70)  # too few to tell
    assert not in_threes([*both, *(beat + 0.5 for beat in range(60))], 70)  # a few triplets in a straight song
    # A shuffle with a triplet now and then is still a shuffle.
    assert not in_threes([*(beat + 2 / 3 for beat in range(60)), *(beat + 1 / 3 for beat in range(4))], 70)


def grid_of(beats: int, meter: int = 4, short: dict[int, int] | None = None, early: float = 0.0) -> BeatGrid:
    times = [beat * BEAT - early for beat in range(beats)]
    for bar, count in (short or {}).items():  # missing beats last no time
        for lost in range(count, meter):
            times[bar * meter + lost] = times[(bar + 1) * meter] - (meter - lost) * 1e-6
    return BeatGrid(
        times, meter=meter, mode="steady", tempo_bpm=60 / BEAT, bar_phase_source="harmony", bar_phase_confidence=0.9,
        onset_shift_seconds=0.0, tracked_beats=beats, short=short,
    )


def test_every_beat_becomes_a_dotted_quarter() -> None:
    grid = grid_in_threes(grid_of(17))
    assert grid.meter == 6 and (len(grid.times) - 1) % 6 == 0 and grid.times[3] == pytest.approx(2 * BEAT)
    assert grid.bar_phase_source == "harmony" and grid.bar_phase_confidence == 0.9
    assert grid_in_threes(grid_of(9, meter=2)).meter == 3


def test_a_song_with_bars_of_two_beats_is_written_in_six_eight() -> None:
    grid = grid_in_threes(grid_of(17, short={1: 2}))
    assert grid.meter == 3 and not grid.short and (len(grid.times) - 1) % 3 == 0
    assert grid_in_threes(grid_of(17, short={1: 3})) is None  # three beats fill no bar of 6/8


def test_half_a_bar_before_the_recording_is_left_out() -> None:
    """Its bar lines would both be written at 0, and a bar without a length stops the whole score."""
    for early, left_out in ((2 * BEAT + 0.02, True), (2 * BEAT - 0.02, True), (1 * BEAT, False), (0, False)):
        grid = grid_in_threes(grid_of(17, short={1: 2}, early=early))
        assert grid.seconds_at(3) > 0.1 and grid.times[0] == pytest.approx(-early + (2 * BEAT if left_out else 0), abs=0.001)


def test_the_review_says_why(tmp_path: Path) -> None:
    evidence = {
        "tempoConfidence": 0.8, "meterConfidence": None, "tempoStable": True, "meterSource": "drums-and-bass", "beatsHalved": False,
        "beatGrid": grid_in_threes(grid_of(17)), "percussionEventCount": 9, "beatsPerMeasure": 6, "compound": True, "beatsInThrees": True,
        "tempoRequest": 67,
    }
    said = " ".join(score_api.score_evidence_warnings({"warnings": []}, evidence, percussion_notated=True))
    assert "12/8, four beats in a bar" in said and "choose 4/4" in said and "half a bar" not in said
    assert "followed at the tempo you chose (67 per minute)" in said  # counted in the beats the musician counts


def heard(*chords: str | None) -> list[dict]:
    """One chord on every dotted quarter of a bar of six seconds."""
    return [
        {"id": f"c{i}", "rawStartSeconds": 1.5 * i, "rawEndSeconds": 1.5 * (i + 1), "unresolved": chord is None,
         "primaryCandidate": None if chord is None else {"symbol": chord, "confidence": 0.8}}
        for i, chord in enumerate(chords)
    ]


def mapped(*chords: str | None, beats: int = 6) -> dict:
    measure = {"startSeconds": 0.0, "endSeconds": float(beats), "notes": []}
    _map_harmony([measure], heard(*chords), seconds_per_beat=1.0, beats_per_measure=beats, compound=True)
    return measure


def test_a_twelve_eight_bar_changes_chord_on_any_beat() -> None:
    bar = mapped("Ebm", "Ab", "Bbm", "Bbm")
    assert [(change["beat"], change["symbol"]) for change in bar["chordChanges"]] == [(0.0, "Ebm"), (1.5, "Ab"), (3.0, "Bbm")]
    halves = mapped("Gb", "Gb", "Ab", "Ab")
    assert [(change["beat"], change["symbol"]) for change in halves["chordChanges"]] == [(0.0, "Gb"), (3.0, "Ab")]
    assert mapped("Ebm", None, "Bbm", "Ab")["chordChanges"] == []  # an unclear beat is not guessed
    assert mapped("C", "C", "C", "C")["chordSymbol"] == "C"
    assert [change["beat"] for change in mapped("C", "G", beats=3)["chordChanges"]] == [0.0, 1.5]


def test_saved_scores_accept_it_from_schema_26() -> None:
    bar = mapped("Ebm", "Ab", "Bbm", "Bbm")

    def check(changes: list[dict], schema: int = 26) -> None:
        _validate_chord_changes(
            {"chordChanges": changes}, bar["harmony"], 6, "bar", compound=True, on_beats=True, on_dotted_beats=schema >= 26
        )

    check(bar["chordChanges"])
    check([])
    with pytest.raises(ScoreArtifactValidationError):
        check(bar["chordChanges"], schema=25)
    with pytest.raises(ScoreArtifactValidationError, match="move on whole beats"):
        check([{"beat": 0.0, "symbol": "Ebm"}, {"beat": 2.0, "symbol": "Ab"}])
