"""The beat of a tune alone comes from where its notes start (Cycle 182)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from app import score_api
from app.chosen_tempo import TEMPO_SOURCE_MUSICIAN, TEMPO_SOURCE_NOTES
from app.note_model import ECHO_WARNING
from app.single_line import SINGLE_LINE_NOTE
from app.tune_beats import tune_beats

# Sixteen beats of a pop tune, by where its notes start: mostly on the beat and halfway, now and then a push.
TUNE = [0, 1, 1.5, 2, 3, 3.5, 4, 5, 5.5, 6, 7.75, 8, 9, 9.5, 10, 11, 11.5, 12, 13, 13.5, 14, 15.5]


def starts(bpm: float = 84.0, first: float = 2.0, rounds: int = 3, loose: float = 0.015, drift: float = 0.0) -> list[float]:
    rng = np.random.default_rng(1)
    beats = [place + 16 * turn for turn in range(rounds) for place in TUNE]
    return [first + beat * 60 / bpm * (1 + drift * beat / 48) + rng.normal(0, loose) for beat in beats]


def near(beats: list[float], bpm: float, first: float = 2.0, drift: float = 0.0, count: int = 46) -> float:
    true = [first + beat * 60 / bpm * (1 + drift * beat / 48) for beat in range(count)]
    return float(np.mean([min(abs(beat - moment) for beat in beats) < 0.07 for moment in true]))


@pytest.mark.parametrize("bpm", [66.0, 84.0, 101.0])
def test_the_beat_is_found(bpm: float) -> None:
    beats = tune_beats(starts(bpm))
    assert near(beats, bpm) > 0.95
    assert 60 / float(np.median(np.diff(beats))) == pytest.approx(bpm, rel=0.03)


def test_it_goes_with_a_singer_who_slows_down() -> None:
    assert near(tune_beats(starts(84, drift=0.08)), 84, drift=0.08) > 0.9


def test_what_the_tracker_heard_only_leans_and_the_musician_decides() -> None:
    assert near(tune_beats(starts(84), heard_bpm=112), 84) > 0.95  # a misheard tempo does not win
    twice = tune_beats(starts(84), chosen_bpm=166)
    assert 60 / float(np.median(np.diff(twice))) == pytest.approx(168, rel=0.04)
    assert near(twice, 84) > 0.95


def test_too_little_to_tell() -> None:
    assert tune_beats([]) is None and tune_beats([1.0, 2.0, 3.0]) is None
    assert tune_beats([1.0] * 40) is None  # one moment, however many notes
    assert all(beat >= 0 for beat in tune_beats(starts(first=0.1)))


def raw(notes: list[float], *, alone: bool = True, drums: int = 0) -> dict:
    pitched = [
        {"id": f"p{i}", "sourceKind": "mix_melody", "startSeconds": start, "endSeconds": start + 0.3, "midiNote": 67, "confidence": 0.8, "warnings": []}
        for i, start in enumerate(notes)
    ]
    echo = {"id": "e", "sourceKind": "mix_chords", "startSeconds": 0.01, "endSeconds": 0.2, "midiNote": 79, "confidence": 0.3, "warnings": [ECHO_WARNING]}
    hits = [{"timeSeconds": 2 + index * 0.5, "hits": [{"kind": "kick_like", "confidence": 0.9}]} for index in range(drums)]
    return {"pitchedNoteEvents": [*pitched, echo], "percussionEvents": hits, "warnings": [f"mix_melody: {SINGLE_LINE_NOTE}"] if alone else []}


def test_only_a_tune_alone_is_counted_this_way() -> None:
    timing = {"tempoBpm": 120.0, "beatsSeconds": [0.5, 1.0, 1.5], "downbeatsSeconds": [0.5], "meterConfidence": 0.4}
    found = score_api._timing_of_the_tune({}, timing, raw(starts()))
    assert found["tempoSource"] == TEMPO_SOURCE_NOTES and found["tempoBpm"] == pytest.approx(84, rel=0.03)
    assert found["downbeatsSeconds"] == [] and timing["beatsSeconds"] == [0.5, 1.0, 1.5]
    chosen = score_api._timing_of_the_tune({"score_tempo_request": 168}, timing, raw(starts()))
    assert chosen["tempoSource"] == TEMPO_SOURCE_MUSICIAN and chosen["tempoBpm"] == pytest.approx(168, rel=0.04)
    assert score_api._timing_of_the_tune({}, timing, raw(starts(), alone=False)) is None
    assert score_api._timing_of_the_tune({"score_meter_request": "6/8"}, timing, raw(starts())) is None
    assert score_api._timing_of_the_tune({}, timing, raw([2.0, 3.0])) is None


def test_echoes_of_a_tune_alone_are_no_notes_for_the_bars() -> None:
    assert len(score_api._grid_notes(raw([1.0, 2.0]))) == 2
    assert len(score_api._grid_notes(raw([1.0, 2.0], alone=False))) == 3


def test_the_review_says_where_the_beat_of_a_tune_comes_from() -> None:
    def said(alone: bool, from_notes: bool) -> str:
        evidence = {
            "tempoConfidence": 0.8, "meterConfidence": None, "tempoStable": True, "meterSource": "notes", "beatsHalved": False,
            "beatGrid": SimpleNamespace(tempo_bpm=84.0, mode="steady", bar_phase_source="notes", lead_in_beats=0),
            "percussionEventCount": 0, "beatsPerMeasure": 4, "beatFromNotes": from_notes, "rawTranscription": raw([1.0], alone=alone),
        }
        return " ".join(score_api.score_evidence_warnings({"warnings": []}, evidence, single_draft_part_warning=False))

    assert "how long they last" in said(True, True) and "harmony" not in said(True, True)
    assert "low and long notes begin" in said(True, False) and "harmony" not in said(True, False)
    assert "where the harmony changes" in said(False, False) and "tune alone" not in said(False, False)
