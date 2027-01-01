"""Single bars marked in a song whose parts have different time signatures (Cycle 443)."""

from __future__ import annotations

from itertools import groupby
from types import SimpleNamespace

import pytest

from app import score_api
from app.main import _current_short_bars, _with_short_bar
from app.score_sources import encode_short_bars_request, encode_tapped_beats_request, validate_short_bars_request
from app.sections import bars_with_marks
from test_odd_metres import BEAT, raw_of
from test_sections import song


def bars_of(*parts) -> list[tuple[int, int]]:
    bars, start = [], 0
    for length, count in parts:
        for _bar in range(count):
            bars.append((start, length))
            start += length
    return bars


SONG = bars_of((4, 4), (5, 4), (3, 4))


@pytest.mark.parametrize(
    ("mark", "lengths"),
    [
        ((4, 2), [4, 2, 4, 4, 2, 5, 5, 5, 5, 3, 3, 3, 3]),  # the bars after it are counted from its end
        ((18, 3), [4, 4, 4, 4, 2, 3, 5, 5, 5, 3, 3, 3, 3]),  # it ends at a bar line, so the bars before it are
        ((12, 2), [4, 4, 4, 2, 5, 5, 5, 5, 2, 3, 3, 3, 3]),  # the next part starts right after the last bar of this one
        ((36, 2), [4, 4, 4, 4, 5, 5, 5, 5, 2, 3, 3, 3, 3]),
        ((5, 2), [4, 4, 2, 4, 2, 5, 5, 5, 5, 3, 3, 3, 3]),  # on no bar line any more: it goes along to the next
        ((400, 2), [length for _start, length in SONG]),
    ],
)
def test_a_mark_counts_for_its_own_part(mark, lengths) -> None:
    assert [length for _start, length in bars_with_marks(SONG, [mark])] == lengths


def test_marks_never_leave_a_gap_or_half_a_beat() -> None:
    for first in range(0, 46):
        for beats in (1, 1.5, 2, 2.5, 3, 4):
            bars = bars_with_marks(SONG, [(first, beats), (min(first + 9, 44), 2)])
            assert all(start + length == after for (start, length), (after, _length) in zip(bars, bars[1:]))
            assert min(length for _start, length in bars) >= 1


def test_each_part_of_a_song_that_starts_late_can_be_put_right() -> None:
    true = bars_of((4, 8), (5, 8), (4, 8))
    late = [(0, 4)] + [(start + 2, length) for start, length in true[1:]]  # as drafted, two beats late from bar 2 on
    late = [(0, 2), (2, 4)] + late[1:]
    first = bars_with_marks(late, [(2, 2)])
    assert [bar for bar in first if bar[0] < 32] == [(0, 2), (2, 2), *true[1:8]]
    both = bars_with_marks(late, [(2, 2), (34, 3)])
    assert {start for start, _length in true if start < 72} - {start for start, _length in both} == set()


@pytest.fixture
def drafted(monkeypatch):
    (kicks, snares, others, notes), beats, downs = song((4, 12), (5, 16), (4, 12))
    raw = raw_of(kicks, snares, others, sorted(notes))
    timing = {"tempoBpm": 60 / BEAT, "beatsSeconds": beats, "downbeatsSeconds": [], "beatsPerMeasure": 4}
    monkeypatch.setattr(score_api, "_groove", lambda *_: None)
    monkeypatch.setattr(score_api, "_drummed_odds", lambda _raw: lambda at: [
        2.0 if min(abs(beat - down) for down in downs) < 0.1 else -2.0 for beat in at
    ])

    def draft(**record):
        found = score_api.score_timing("song", SimpleNamespace(), record, timing, raw)
        meter = score_api.score_meter({"timing": found}, raw, None)[0]
        grid = score_api.score_beat_grid({"timing": found}, raw, beats_per_measure=meter)
        measures = []
        for bar in range(38):
            beats = grid.short.get(bar, meter)
            start = grid.seconds_at(bar * meter)
            measures.append({"startSeconds": start, "endSeconds": start + beats * BEAT, **({"beats": beats} if beats != meter else {})})
        return {"measures": measures, "timing": {"beatsPerMeasure": meter}, "warnings": [f"{score_api.PARTS_WARNING} 4/4 from bar 1."]}

    return draft


def lengths(document) -> list[tuple[float, int]]:
    meter = document["timing"]["beatsPerMeasure"]
    return [(beats, len(list(same))) for beats, same in groupby(bar.get("beats", meter) for bar in document["measures"])]


def test_a_shorter_bar_keeps_the_parts(drafted) -> None:
    document = drafted()
    assert lengths(document) == [(4, 12), (5, 16), (4, 10)]
    request = _with_short_bar(_current_short_bars({}, document), document, 20, 3, "before")
    assert request["inParts"] is True and [bar["beats"] for bar in request["bars"]] == [3]
    marked = drafted(score_short_bars_request=encode_short_bars_request(request))
    assert lengths(marked) == [(4, 12), (5, 8), (3, 1), (5, 7), (2, 1), (4, 9)]


def test_a_chosen_time_signature_keeps_the_mark(drafted) -> None:
    document = drafted()
    request = encode_short_bars_request(_with_short_bar(_current_short_bars({}, document), document, 5, 2, "before"))
    whole = drafted(score_short_bars_request=request, score_meter_request="4/4")
    assert [index for index, bar in enumerate(whole["measures"]) if bar.get("beats") == 2] == [5]


def test_the_saved_choice_says_parts_only_when_it_is_so() -> None:
    plain = {"bars": [], "barLine": None}
    assert validate_short_bars_request(plain) == plain
    assert validate_short_bars_request({**plain, "inParts": True}) == {**plain, "inParts": True}
    for wrong in ({**plain, "inParts": False}, {**plain, "inParts": None}, {**plain, "parts": True}, {"bars": [], "inParts": True}):
        with pytest.raises(ValueError):
            validate_short_bars_request(wrong)


def test_tapped_beats_keep_the_parts(monkeypatch) -> None:
    (kicks, snares, others, notes), beats, downs = song((4, 12), (5, 16), (4, 12))
    raw = raw_of(kicks, snares, others, sorted(notes))
    timing = {"tempoBpm": 97.0, "beatsSeconds": [beat * 1.3 for beat in beats], "downbeatsSeconds": [], "beatsPerMeasure": 4}
    taps = [beat + (0.02 if number % 3 else -0.01) for number, beat in enumerate(beats)][1:]
    record = {"score_tapped_beats_request": encode_tapped_beats_request([0.0, *taps])}
    found = score_api.score_timing("song", SimpleNamespace(), record, timing, raw)
    assert [length for _at, length in found["sections"]][:38] == [4] * 12 + [5] * 16 + [4] * 10
    assert max(min(abs(at - down) for at, _length in found["sections"]) for down in downs) < 0.05
    whole = score_api.score_timing("song", SimpleNamespace(), {**record, "score_meter_request": "4/4"}, timing, raw)
    assert "sections" not in whole
