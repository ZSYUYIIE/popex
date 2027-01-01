"""Lively 6/8 without drums, whose dotted quarters are tracked as beats of four (Cycle 263)."""

from __future__ import annotations

import statistics

import pytest

from app import score_api
from app.beats_in_threes import more_on_thirds
from app.score_api import score_beat_grid, score_compound, score_evidence_warnings, score_meter
from test_three_or_six import FIRST, raw_of, rocking

EIGHTH = 60 / 255  # dotted quarters at 85


def lively(bars: int = 32) -> list[tuple[float, float, int, float]]:
    """The rocking song with quick notes between its eighths, so that thirds of the beat are not nearly all."""
    quick = [(3 * beat + at, 3 * beat + at + 0.5, midi, 0.5) for beat in range(2 * bars) for at, midi in ((0.5, 64), (0.5, 69), (2.5, 65), (2.5, 71))]
    return sorted([*rocking(bars), *quick])


def shuffle(bars: int = 24) -> list[tuple[float, float, int, float]]:
    """A song in four in thirds of a beat: bass on the beats, chords on the last thirds."""
    notes = []
    for beat in range(4 * bars):
        root, at = (48, 45, 41, 43)[beat // 4 % 4], 3 * beat
        notes += [(at, at + 2, root - 12 + 7 * (beat % 2), 0.9), (at, at + 2, root + 24, 0.8)]
        notes += [(at + 2, at + 3, root + tone, 0.6) for tone in (4, 7, 12)]
    return sorted(notes)


def written(notes: list, record: dict | None = None, **changed) -> tuple[dict, tuple, str | None, object]:
    record, raw = record or {}, {**raw_of(notes, EIGHTH), **changed}
    timing = score_api.score_timing("job", None, record, {"beatsSeconds": [], "tempoBpm": None}, raw)
    analysis, request = {"timing": timing}, record.get("score_meter_request")
    meter = score_meter(analysis, raw, request)
    compound = score_compound(analysis, raw, beats_per_measure=meter[0], meter_source=meter[1], request=request)
    return timing, meter, compound, score_beat_grid(analysis, raw, beats_per_measure=meter[0], compound=compound)


@pytest.fixture
def tracked_in_dotted_quarters(monkeypatch: pytest.MonkeyPatch) -> None:
    """The tracker takes the dotted quarters; where they lie is given exactly, since a third of one is short."""
    follow = score_api.beats_of_the_notes
    dotted = {"beatsSeconds": [FIRST + 3 * beat * EIGHTH for beat in range(64)], "tempoBpm": 85.0, "tempoStable": True}
    monkeypatch.setattr(score_api, "beats_of_the_notes", lambda notes, tempo=None: follow(notes, tempo) if tempo else dict(dotted))


@pytest.mark.usefixtures("tracked_in_dotted_quarters")
def test_a_lively_song_in_six_eight_is_written_so() -> None:
    timing, meter, compound, grid = written(lively())
    assert timing["dottedBeatsTracked"] and (meter[:2], compound) == ((3, "notes"), "eighth")
    starts = grid.times[:: grid.meter]
    assert statistics.median(b - a for a, b in zip(starts, starts[1:])) == pytest.approx(6 * EIGHTH, rel=0.02)
    true = [FIRST + 6 * bar * EIGHTH for bar in range(2, 30)]
    assert all(min(abs(start - bar) for start in starts) < 0.07 for bar in true)


@pytest.mark.usefixtures("tracked_in_dotted_quarters")
def test_a_shuffle_stays_in_four() -> None:
    timing, meter, compound, grid = written(shuffle())
    assert "dottedBeatsTracked" not in timing and (meter[0], compound, grid.meter) == (4, None, 4)


@pytest.mark.usefixtures("tracked_in_dotted_quarters")
@pytest.mark.parametrize("record", ({"score_meter_request": "4/4"}, {"score_tempo_request": 85}))
def test_what_the_musician_chose_is_kept(record: dict) -> None:
    timing, _meter, compound, _grid = written(lively(), record)
    assert "dottedBeatsTracked" not in timing and compound is None


@pytest.mark.usefixtures("tracked_in_dotted_quarters")
@pytest.mark.parametrize("eighth", (14, 15, 17, 18))  # 15 is the 4 of a bar, between two quarter notes
def test_a_bar_line_the_musician_sets_keeps_the_metre(eighth: int) -> None:
    line = FIRST + eighth * EIGHTH
    timing, _meter, compound, grid = written(lively(), {"score_bar_line_request": line})
    assert timing["barLineSeconds"] == pytest.approx(line, abs=0.001) and timing["dottedBeatsTracked"] and compound == "eighth"
    assert min(abs(start - line) for start in grid.times[:: grid.meter]) < 0.07


def test_what_counts_as_more_on_thirds() -> None:
    def said(places: tuple[float, ...], bpm: float = 85, beats: int = 20, extra: int = 0) -> bool:
        return more_on_thirds([(beat + at, 0.6) for beat in range(beats) for at in places] + [(beat + 0.5, 0.6) for beat in range(extra)], bpm)

    thirds = (0, 1 / 3, 2 / 3)
    assert said(thirds) and said(thirds, extra=39)
    assert not said(thirds, extra=41) and not said(thirds, bpm=130) and not said(thirds, beats=10)
    assert not said((0, 2 / 3), beats=40) and not said((0, 0.5)) and not more_on_thirds([], 85)


def test_a_tune_alone_and_drummed_music_are_left_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    raw, timing = raw_of(lively(), EIGHTH), {"beatsSeconds": [FIRST + 3 * beat * EIGHTH for beat in range(64)], "tempoBpm": 85.0}
    assert score_api._followed_in_eighths(timing, raw, 4) is not None
    hits = [{"timeSeconds": FIRST + 3 * beat * EIGHTH, "hits": [{"kind": "kick", "confidence": 0.9}]} for beat in range(64)]
    assert score_api._followed_in_eighths(timing, {**raw, "percussionEvents": hits}, 4) is None
    monkeypatch.setattr(score_api, "written_as_one_line", lambda _warnings: True)
    assert score_api._followed_in_eighths(timing, raw, 4) is None


def test_the_note_names_the_other_choice() -> None:
    known = {
        "beatsPerMeasure": 3, "compound": True, "beatGrid": None, "tempoBpm": 130.0, "meterSource": "notes",
        "meterConfidence": 0.9, "tempoConfidence": 0.9, "tempoStable": True, "percussionEventCount": 0,
    }  # fmt: skip

    def notes(**evidence) -> str:
        return " ".join(score_evidence_warnings({"warnings": []}, {**known, **evidence}, single_draft_part_warning=False))

    assert "choose 4/4 under Time signature" in notes(dottedBeatsTracked=True, threeOrSix=True)
    assert "choose 4/4" not in notes(threeOrSix=True) and "3/4" in notes(threeOrSix=True)
