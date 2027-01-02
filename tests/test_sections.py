"""Songs with drums whose parts have different time signatures (Cycle 392)."""

from __future__ import annotations

import pytest

from app import score_api
from app.sections import bars_in_sections
from test_odd_metres import BEAT, band, raw_of


def song(*parts):
    """Parts of (beats per bar, bars), one after the other: what is heard, the beats and where each bar starts."""
    voices, downs, start = ([], [], [], []), [], 0.0
    for metre, bars in parts:
        *strokes, notes = band(metre, bars=bars)
        for voice, heard in zip(voices, strokes):
            voice += [start + at for at in heard]
        voices[3].extend((start + a, start + b, midi, weight) for a, b, midi, weight in notes)
        downs += [start + bar * metre * BEAT for bar in range(bars)]
        start += bars * metre * BEAT
    return voices, [beat * BEAT for beat in range(round(start / BEAT) + 1)], downs


def cut(parts, marked=None):
    (kicks, snares, others, notes), beats, downs = song(*parts)
    odds = [2.0 if any(abs(beat - down) < 0.01 for down in downs) else -2.0 for beat in beats]
    lows = [note[0] for note in notes if note[2] < 50]
    return bars_in_sections(beats, [kicks, snares, others, lows], notes, odds, marked)


@pytest.mark.parametrize("metre", [3, 5, 7])
def test_each_part_keeps_its_own_bars(metre: int) -> None:
    lengths = [length for _beat, length in cut([(4, 12), (metre, 12), (4, 12)])]
    assert lengths[:36] == [4] * 12 + [metre] * 12 + [4] * 12


@pytest.mark.parametrize("metre", [3, 4, 5, 7])
def test_a_song_in_one_time_signature_is_left_alone(metre: int) -> None:
    assert cut([(metre, 30)]) is None


def test_one_odd_bar_is_not_a_part() -> None:
    assert cut([(4, 14), (3, 1), (4, 14)]) is None


def test_too_little_says_nothing() -> None:
    assert cut([(4, 5), (3, 5)]) is None


def test_a_bar_starts_where_it_was_marked() -> None:
    assert 50 in [beat for beat, _length in cut([(4, 12), (5, 12)], marked=50)]


@pytest.fixture
def timing_of(monkeypatch):
    parts = [(4, 12), (3, 16), (4, 12)]
    (kicks, snares, others, notes), beats, downs = song(*parts)
    raw = raw_of(kicks, snares, others, sorted(notes))
    timing = {"tempoBpm": 60 / BEAT, "beatsSeconds": beats, "downbeatsSeconds": [], "beatsPerMeasure": 4}
    monkeypatch.setattr(score_api, "_groove", lambda *_: None)
    monkeypatch.setattr(score_api, "_drummed_odds", lambda _raw: lambda at: [
        2.0 if min(abs(beat - down) for down in downs) < 0.1 else -2.0 for beat in at
    ])
    return lambda **said: (score_api._in_sections({**timing, **said}, raw), raw, downs)


def test_the_bars_of_the_score_follow_the_parts(timing_of) -> None:
    timing, raw, downs = timing_of()
    assert timing["oddMetre"][0] == 4
    grid = score_api.score_beat_grid({"timing": timing}, raw, beats_per_measure=4)
    assert grid.bar_phase_source == "drums-and-harmony" and 0 < grid.bar_phase_confidence < 1
    assert [length for _at, length in timing["sections"]][:40] == [4] * 12 + [3] * 16 + [4] * 12
    assert all(min(abs(at - down) for at, _length in timing["sections"]) < 0.05 for down in downs)


def test_a_marked_bar_line_moves_the_bars_and_keeps_the_parts(timing_of) -> None:
    timing, raw, downs = timing_of(barLineSeconds=song((4, 12))[2][5] + 2 * BEAT)
    assert any(abs(at - (downs[5] + 2 * BEAT)) < 0.05 for at, _length in timing["sections"])
    assert {length for _at, length in timing["sections"]} == {3, 4}
    grid = score_api.score_beat_grid({"timing": timing}, raw, beats_per_measure=4)
    assert (grid.bar_phase_source, grid.bar_phase_confidence) == ("musician", 1.0)


@pytest.mark.parametrize("said", [{"shortBars": []}, {"barLineSeconds": 0.25}])
def test_what_the_musician_said_wins(timing_of, said) -> None:
    assert timing_of(**said)[0] is None


def test_the_note_names_each_time_signature_and_its_bar() -> None:
    from app.short_bars import SHORT_BAR_KEY

    bar, shorter = {"startTick": 0}, {"startTick": 0, SHORT_BAR_KEY: 3}
    assert score_api._sections_named([bar] * 10 + [shorter] * 5 + [bar], 4) == "4/4 from bar 1, 3/4 from bar 11, 4/4 from bar 16"


def in_eighths(monkeypatch, metre: int, *, step: float, line: int | None = None, later: float = 0.0):
    """A song in 4/4 with sixteen bars of ``metre`` in the middle, each ``step`` beats long, as its timing and its downbeats.

    The musician sets the bar line ``later`` beats after that of bar ``line``.
    """
    voices, downs, start = ([], [], [], []), [], 0.0
    for count, bars, beat in ((4, 12, BEAT), (metre, 16, step * BEAT), (4, 12, BEAT)):
        *strokes, notes = band(count, bars=bars, beat=beat)
        for voice, heard in zip(voices, strokes):
            voice += [start + at for at in heard]
        voices[3].extend((start + a, start + b, midi, weight) for a, b, midi, weight in notes)
        downs += [start + bar * count * beat for bar in range(bars)]
        start += bars * count * beat
    beats = [beat * BEAT for beat in range(round(start / BEAT) + 1)]
    monkeypatch.setattr(score_api, "_groove", lambda *_: None)
    monkeypatch.setattr(score_api, "_drummed_odds", lambda _raw: lambda at: [
        2.0 if min(abs(beat - down) for down in downs) < 0.1 else -2.0 for beat in at
    ])
    timing = {"tempoBpm": 60 / BEAT, "beatsSeconds": beats, "downbeatsSeconds": [], "beatsPerMeasure": 4}
    if line is not None:
        timing["barLineSeconds"] = downs[line] + later * BEAT
    return score_api._in_sections(timing, raw_of(*voices[:3], sorted(voices[3]))), downs


@pytest.mark.parametrize("metre", [5, 7])
def test_a_part_in_eighths_gets_bars_of_eighths(monkeypatch, metre: int) -> None:
    timing, downs = in_eighths(monkeypatch, metre, step=0.5)
    assert timing["oddMetre"][0] == 4
    assert [length for _at, length in timing["sections"]][:40] == [4] * 12 + [metre / 2] * 16 + [4] * 12
    assert all(min(abs(at - down) for at, _length in timing["sections"]) < 0.05 for down in downs)


@pytest.mark.parametrize("metre", [5, 7])
def test_a_part_in_quarters_keeps_them(monkeypatch, metre: int) -> None:
    timing, _downs = in_eighths(monkeypatch, metre, step=1.0)
    assert [length for _at, length in timing["sections"]][:40] == [4] * 12 + [metre] * 16 + [4] * 12


@pytest.mark.parametrize("line", [16, 17])
def test_a_bar_line_may_lie_between_two_beats(monkeypatch, line: int) -> None:
    timing, downs = in_eighths(monkeypatch, 7, step=0.5, line=line)
    assert [length for _at, length in timing["sections"]][:40] == [4] * 12 + [3.5] * 16 + [4] * 12
    assert timing["oddMetre"] == (4, 1.0)
    assert all(min(abs(at - down) for at, _length in timing["sections"]) < 0.05 for down in downs)


def test_a_moved_bar_line_keeps_the_part_in_eighths(monkeypatch) -> None:
    timing, downs = in_eighths(monkeypatch, 7, step=0.5, line=17, later=1)
    assert any(abs(at - (downs[17] + BEAT)) < 0.05 for at, _length in timing["sections"])
    assert {3.5, 4} <= {length for _at, length in timing["sections"]} and 7 not in {length for _at, length in timing["sections"]}
