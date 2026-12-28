"""Where the tracked beat slides between the beats in the middle of a song, it is put in line again (Cycle 330)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from app import score_api
from app.score_api import score_evidence_warnings
from app.slipping_beat import beat_slips, beats_in_line

PERIOD, FIRST = 0.625, 0.4


def tracked(slips: dict[int, float], beats: int = 120, loose: float = 0.006) -> list[float]:
    """Beats of a tracker that slides by a part of a beat over the four beats from each of these on."""
    pick, times, aside = np.random.default_rng(330), [], 0.0
    for beat in range(beats):
        aside += sum(slip / 4 for start, slip in slips.items() if start <= beat < start + 4)
        times.append(FIRST + (beat + aside) * PERIOD + float(pick.normal(0, loose)))
    return times


def places(line: list[float]) -> np.ndarray:
    return (np.array(line) - FIRST) / PERIOD


def test_a_slide_of_half_a_beat_is_found_where_it_is() -> None:
    ((start, end, slip),) = beat_slips(tracked({50: -0.5}))
    assert 48 <= start <= end <= 56 and abs(slip) == pytest.approx(0.5, abs=0.05)
    assert [abs(slip) > 0.4 for _start, _end, slip in beat_slips(tracked({30: 0.5, 80: 0.5}))] == [True, True]


@pytest.mark.parametrize("slips", [{50: -0.5}, {50: 0.5}, {30: 0.5, 80: -0.5}])
def test_every_side_is_offered_with_the_whole_song_on_it(slips: dict[int, float]) -> None:
    lines = beats_in_line(tracked(slips))
    asides = sorted(round(float(np.median(places(line) % 1)) * 2) % 2 for line in lines)
    assert asides == [0, 1]
    for line in lines:
        steps = np.diff(line) / PERIOD
        assert steps.min() > 0.75 and steps.max() < 1.25  # no beat is lost or doubled
        aside = (places(line) - np.median(places(line) % 1) + 0.5) % 1 - 0.5
        assert np.mean(np.abs(aside) < 0.05) > 0.95


def test_beats_that_hold_or_a_tempo_that_moves_are_left_alone() -> None:
    assert beats_in_line(tracked({})) == [] and beats_in_line(tracked({})[:12]) == [] and beats_in_line([]) == []
    assert beats_in_line(tracked({50: 0.2})) == []  # a little push
    slower = np.cumsum([FIRST, *np.linspace(0.5, 0.62, 120)]).tolist()
    assert beats_in_line(slower) == []
    sudden = np.cumsum([FIRST, *[0.5] * 60, *[0.55] * 60]).tolist()
    assert beats_in_line(sudden) == []
    lost = tracked({start: 0.5 for start in range(12, 110, 14)})
    assert len(beat_slips(lost)) > 4 and beats_in_line(lost) == []  # there was nothing to follow


def song(beats: int = 116) -> dict:
    """A plain groove with a bass and chords that change on the bar line."""
    at = lambda beat: FIRST + beat * PERIOD  # noqa: E731
    drums, notes = [], []
    for half in range(beats * 2):
        beat, hits = half / 2, [{"kind": "closed_hihat", "confidence": 0.9}]
        if half % 2 == 0:
            hits.append({"kind": "kick" if half % 4 == 0 else "snare", "confidence": 0.95})
        drums.append({"id": f"r{half:06d}", "sourceKind": "full_mix", "timeSeconds": at(beat), "strength": 0.9, "hits": hits})
    for bar in range(beats // 4):
        root = (48, 53, 55, 45)[bar % 4]
        played = [("mix_bass", root - 12, beat, 1.9) for beat in (0, 2)]
        played += [("mix_chords", root + tone, beat, 1.8) for beat in (0, 2) for tone in (12, 16, 19)]
        for kind, midi, beat, length in played:
            notes.append({
                "id": f"n{len(notes)}", "sourceKind": kind, "startSeconds": at(bar * 4 + beat), "endSeconds": at(bar * 4 + beat + length),
                "midiNote": midi, "confidence": 0.9, "strength": 0.8,
            })
    return {"percussionEvents": drums, "pitchedNoteEvents": notes}


def test_the_music_says_which_side_is_the_beat() -> None:
    for slips in ({30: 0.5}, {80: -0.5}):  # most of the beats lie beside the beat, or few of them
        line = score_api._beats_put_in_line(tracked(slips), song())
        aside = (places(line) + 0.5) % 1 - 0.5
        assert np.mean(np.abs(aside) < 0.06) > 0.95, slips
    assert score_api._beats_put_in_line(tracked({}), song()) is None
    assert score_api._beats_put_in_line(None, song()) is None
    assert score_api._beats_put_in_line(tracked({30: 0.5}), {"percussionEvents": [], "pitchedNoteEvents": []}) is None


def test_a_stretch_is_heard_with_its_own_hits() -> None:
    beats = [FIRST + beat * PERIOD for beat in range(116)]
    stretch = score_api._heard(beats[40:80], song())
    for voice in (stretch.kicks, stretch.snares, stretch.others, stretch.bass):
        assert voice and all(-0.5 < at < 39.5 for at in voice)
    assert len(stretch.kicks) == len(stretch.snares) == 20


def test_the_review_notes_say_so() -> None:
    evidence = {
        "tempoConfidence": 0.9, "meterConfidence": None, "tempoStable": True, "meterSource": "drums-and-bass",
        "beatGrid": SimpleNamespace(tempo_bpm=96.0, mode="steady", bar_phase_source="drums", short_found=False),
        "beatsHalved": False, "percussionEventCount": 300, "beatsPerMeasure": 4, "compound": False,
    }
    draft = {"warnings": [], "measures": [{}]}
    assert not any("slid" in note for note in score_evidence_warnings(draft, evidence))
    (note,) = [note for note in score_evidence_warnings(draft, {**evidence, "slidBeat": True}) if "slid" in note]
    assert "in line" in note
