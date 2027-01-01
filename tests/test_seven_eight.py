"""Songs in 5/8 and 7/8 with drums get bars of eighths, not two of them in one bar of quarters."""

from __future__ import annotations

import pytest

from app import score_api
from app.main import _bar_line_choice, _moved_bar_line
from app.odd_metres import bars_in_one
from app.score_api import score_evidence_warnings
from app.score_pipeline import score_time_signature
from app.short_bars import shared_length
from test_odd_metres import band, followed, raw_of

EIGHTH = 0.23  # 130 quarters a minute
BARS = 48


def voices(metre: int, beat: float, bars: int = BARS):
    kicks, snares, others, notes = band(metre, beat=beat, bars=bars)
    return [kicks, snares, others, [note[0] for note in notes if note[2] < 50]], notes


def timed(monkeypatch, metre: int, beat: float, step: float, *, request: str | None = None, pickup: int = 0, stumble: float = 0.0, **more):
    raw = raw_of(*band(metre, beat=beat, bars=BARS, pickup=pickup))
    beats = followed(metre, step=step, until=(BARS * metre + pickup) * beat)
    beats[:3] = [at + stumble for at in beats[:3]]
    timing = {"beatsSeconds": beats, "tempoBpm": 60 / step, "tempoConfidence": 0.9}
    monkeypatch.setattr(score_api, "_timing_of_the_beats", lambda *_given: {**timing, **more})
    monkeypatch.setattr(score_api, "stored_meter_request", lambda _record: request)
    return raw, score_api.score_timing("job", None, {}, timing, raw)


def bar_lines(raw: dict, timing: dict) -> list[float]:
    meter = score_api.score_meter({"timing": timing}, raw)[0]
    grid = score_api.score_beat_grid({"timing": timing}, raw, beats_per_measure=meter)
    return [grid.seconds_at(bar * meter) for bar in range(len(grid.times) // meter)]


@pytest.mark.parametrize("metre", [5, 7])
def test_a_bar_of_eighths_is_told_from_one_of_quarters(metre: int) -> None:
    heard, notes = voices(metre, EIGHTH)
    length = BARS * metre * EIGHTH
    assert bars_in_one(followed(metre, step=2 * EIGHTH, until=length), metre, heard, notes) == 2
    assert bars_in_one(followed(metre, step=4 * EIGHTH, until=length), metre, heard, notes) == 4
    heard, notes = voices(metre, 0.5)
    assert bars_in_one(followed(metre, until=BARS * metre * 0.5), metre, heard, notes) == 1
    assert bars_in_one(followed(metre), metre, [], []) == 1


@pytest.mark.parametrize("metre", [5, 7])
@pytest.mark.parametrize("step", [2, 4])
@pytest.mark.parametrize("pickup, stumble", [(0, 0.0), (3, 0.0), (0, 0.08)])
def test_every_bar_has_five_or_seven_eighths(monkeypatch, metre: int, step: int, pickup: int, stumble: float) -> None:
    raw, timing = timed(monkeypatch, metre, EIGHTH, step * EIGHTH, pickup=pickup, stumble=stumble)
    assert timing["eighthsPerBar"] == metre and timing["tempoBpm"] == pytest.approx(30 / EIGHTH, rel=0.01)
    assert {beats for _seconds, beats in timing["sections"]} == {metre / 2}
    lines = [at for at in bar_lines(raw, timing) if at > pickup * EIGHTH + 0.1][: BARS - 2]
    real = [(pickup + bar * metre) * EIGHTH for bar in range(BARS + 1)]
    assert len(lines) > BARS - 4 and all(min(abs(at - line) for line in real) < 0.06 for at in lines)


def test_a_faster_bar_of_quarters_stays_one(monkeypatch) -> None:
    raw, timing = timed(monkeypatch, 7, 0.38, 0.76)
    assert "sections" not in timing and timing["oddMetre"][0] == 7 and timing["tempoBpm"] == pytest.approx(158, abs=1)
    assert bar_lines(raw, timing)[5] - bar_lines(raw, timing)[4] == pytest.approx(7 * 0.38, abs=0.05)


def test_what_the_musician_chose_stays(monkeypatch) -> None:
    for more in ({"request": "7/4"}, {"tempoSource": "musician"}):
        _raw, timing = timed(monkeypatch, 7, EIGHTH, 2 * EIGHTH, **more)
        assert "sections" not in timing and timing["oddMetre"][0] == 7
    raw, timing = timed(monkeypatch, 7, EIGHTH, 2 * EIGHTH, barLineSeconds=EIGHTH * 30)
    assert any(abs(at - EIGHTH * 30) < 0.05 for at in bar_lines(raw, timing))


def document(beats: list[float | None], meter: int = 4) -> dict:
    measures = [
        {"startSeconds": 1.6 * bar, "endSeconds": 1.6 * (bar + 1), **({} if length is None else {"beats": length})} for bar, length in enumerate(beats)
    ]
    return {"timing": {"beatsPerMeasure": meter, "compound": False}, "measures": measures}


def test_the_score_says_seven_eight() -> None:
    assert score_time_signature(document([3.5] * 8)) == score_time_signature(document([None, *[3.5] * 6, None])) == "7/8"
    assert score_time_signature(document([2.5] * 8, 3)) == "5/8" and score_time_signature(document([None] * 8)) == "4/4"
    assert score_time_signature(document([3.5, 3.5, None, 3.5, 3.5])) == "7/8" and score_time_signature(document([3.5, None, None, 3.5])) == "4/4"
    assert shared_length([], 4) is None and shared_length(document([3.5, 3.5])["measures"], 4) is None


def test_bar_lines_move_by_eighths() -> None:
    choice = _bar_line_choice("job", {"score_time_signature": "7/8", "score_status": "completed"})
    assert choice["moves"] == [1, 2, 3, 4, 5, 6] and choice["eighthsPerBeat"] == 1
    saved = document([3.5] * 9)
    assert _moved_bar_line(saved, 2) - _moved_bar_line(saved, 0) == pytest.approx(1.6 * 2 / 7)


def test_the_note_names_the_bars(monkeypatch) -> None:
    raw, timing = timed(monkeypatch, 7, EIGHTH, 2 * EIGHTH)
    grid = score_api.score_beat_grid({"timing": timing}, raw, beats_per_measure=4)
    evidence = {
        "tempoConfidence": 0.9, "meterConfidence": None, "tempoStable": True, "meterSource": "drums-and-bass", "beatGrid": grid,
        "beatsHalved": score_api._was_halved(timing, raw, 4, None, None), "percussionEventCount": 300, "beatsPerMeasure": 4, "compound": False,
        "sections": True, "eighthsPerBar": 7,
    }
    notes = score_evidence_warnings({"warnings": [], "measures": [{"beats": 3.5}] * 9}, evidence)
    assert any("repeats every 7 eighths" in note for note in notes)
    assert not any("time signature changes" in note or "twice as fast" in note for note in notes)
