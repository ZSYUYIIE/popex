"""Songs with drums in 5/4 and 7/4 are heard as such (Cycle 390)."""

from __future__ import annotations

import json
import random

import pytest

from app import score_api
from app.beat_grid import build_beat_grid, odd_bar_beats
from app.odd_metres import odd_metre

BEAT = 0.5
CHORDS = ((48, 64, 67, 72), (45, 60, 64, 69), (41, 60, 65, 69), (43, 59, 62, 67))
#: Kick, snare and other hits of a bar, in beats.
GROOVES = {
    3: ((0.0,), (1.0, 2.0), (0.0, 1.0, 1.5, 2.0)),
    4: ((0.0, 1.5, 2.5), (1.0, 3.0), tuple(step / 2 for step in range(8))),
    5: ((0.0, 1.5, 3.0), (2.0, 4.0), (0.0, 1.0, 2.0, 2.5, 3.0, 4.0)),
    7: ((0.0, 2.5, 4.0), (2.0, 6.0), (0.0, 1.0, 2.0, 3.0, 4.0, 4.5, 5.0, 6.0)),
}


def band(metre, *, bars=24, beat=BEAT, pickup=0):
    """What is heard of a song in this metre, whose first bar starts after ``pickup`` beats."""
    pick = random.Random(390)
    at = lambda bar, place: (pickup + bar * metre + place) * beat + pick.gauss(0, 0.008)  # noqa: E731
    kicks, snares, others = ([max(0.0, at(bar, place)) for bar in range(bars) for place in voice] for voice in GROOVES[metre])
    notes = []
    for bar in range(bars):
        low, *chord = CHORDS[bar % 4]
        start, end = at(bar, 0), (pickup + (bar + 1) * metre - 0.1) * beat
        notes += [(max(0.0, start), end, midi, 0.8) for midi in (low, *chord)]
        notes += [(at(bar, place), at(bar, place) + 0.2, pick.choice(chord) + 12, 0.7) for place in range(1, metre)]
    return kicks, snares, others, sorted(notes)


def raw_of(kicks, snares, others, notes):
    hit = lambda seconds, drum: {"timeSeconds": seconds, "hits": [{"kind": drum, "confidence": 0.9}]}  # noqa: E731
    return {
        "warnings": [],
        "pitchedNoteEvents": [
            {"startSeconds": start, "endSeconds": end, "midiNote": midi, "confidence": weight} for start, end, midi, weight in notes
        ],
        "percussionEvents": sorted(
            [*(hit(at, "kick") for at in kicks), *(hit(at, "snare") for at in snares), *(hit(at, "hi_hat") for at in others)],
            key=lambda event: event["timeSeconds"],
        ),
    }


def followed(metre, *, bars=24, step=BEAT, until=None, first=0.0):
    until = until or bars * metre * BEAT
    return [first + number * step for number in range(int((until - first) / step) + 1)]


def heard(metre, beats, **options):
    kicks, snares, others, notes = band(metre, **options)
    return odd_metre(beats, [kicks, snares, others, [note[0] for note in notes if note[2] < 50]], notes)


@pytest.mark.parametrize("metre", [5, 7])
@pytest.mark.parametrize("pickup", [0, 2])
def test_five_and_seven_are_heard(metre: int, pickup: int) -> None:
    found = heard(metre, followed(metre), pickup=pickup)
    assert found is not None and found[:1] + found[2:] == (metre, 1) and 0.05 <= found.confidence <= 1


@pytest.mark.parametrize("metre", [3, 4])
def test_three_and_four_are_not_taken_for_them(metre: int) -> None:
    assert heard(metre, followed(metre, bars=40), bars=40) is None


@pytest.mark.parametrize("metre", [5, 7])
def test_a_slow_song_followed_in_eighths(metre: int) -> None:
    beats = followed(metre, step=0.5, until=24 * metre * 1.0)
    found = heard(metre, beats, beat=1.0)
    assert found is not None and (found.beats_per_bar, found.followed_per_beat) == (metre, 2)
    kicks, snares, others, notes = band(metre, beat=1.0)
    assert odd_metre(beats, [kicks, snares, others], notes, pulses_are_beats=True) is None  # they said how fast it is


@pytest.mark.parametrize("metre", (3, 4, 5, 7))
def test_tapped_beats_get_bars_of_five_and_seven_too(metre: int) -> None:
    raw, pick = raw_of(*band(metre, bars=30)), random.Random(419)
    taps = [round(0.03 + number * BEAT + pick.gauss(0, 0.02), 3) for number in range(metre, 30 * metre)]  # from the second bar on
    taps[0] = max(0.0, taps[0])
    record = {"score_tapped_beats_request": json.dumps(taps)}
    timing = score_api.score_timing("job", None, record, {"beatsSeconds": [0.0, 1.0], "tempoBpm": 60.0}, raw)
    assert score_api.score_meter({"timing": timing}, raw)[0] == metre and timing["tappedBeats"] == len(taps)
    grid = score_api.score_beat_grid({"timing": timing}, raw, beats_per_measure=metre)
    lines = [grid.seconds_at(metre * bar) for bar in range(1, 25)]
    assert all(min(line / BEAT % metre, metre - line / BEAT % metre) < 0.1 for line in lines)
    chosen = score_api.score_timing("job", None, {**record, "score_meter_request": "4/4"}, {"beatsSeconds": [], "tempoBpm": 60.0}, raw)
    assert "oddMetre" not in chosen  # the musician's own time signature


def test_too_little_says_nothing() -> None:
    kicks, snares, others, notes = band(5)
    assert odd_metre(None, [kicks], notes) is None
    assert odd_metre(followed(5)[:30], [kicks, snares, others], notes) is None
    assert odd_metre(followed(5), [[], []], []) is None
    assert odd_metre([1.0] * 60, [kicks], notes) is None


@pytest.mark.parametrize("metre", [5, 7])
def test_beats_followed_halfway_between_are_moved(metre: int) -> None:
    kicks, snares, _others, notes = band(metre)
    hits = [*((at, "low") for at in kicks), *((at, "mid") for at in snares)]
    beside = followed(metre, first=BEAT / 2)
    moved = odd_bar_beats(beside, metre, 1, notes, hits)
    assert moved is not None and all(abs((beat / BEAT + 0.5) % 1 - 0.5) < 0.05 for beat in moved)
    assert odd_bar_beats(followed(metre), metre, 1, notes, hits) is None
    assert odd_bar_beats(beside, metre, 1, notes, []) is None  # the harmony alone is not enough
    assert odd_bar_beats(beside, metre, 1, notes, hits, bar_line_seconds=beside[3]) is None  # the musician's own bar line


@pytest.mark.parametrize("metre", [5, 7])
@pytest.mark.parametrize("pickup", [0, 1, 3])
def test_bars_start_where_the_harmony_changes(metre: int, pickup: int) -> None:
    kicks, snares, _others, notes = band(metre, pickup=pickup)
    # The kick is heard mostly on a beat inside the bar.
    kicks = [at + 2 * BEAT for at in kicks]
    grid = build_beat_grid(
        followed(metre), meter=metre, end_seconds=24 * metre * BEAT, notes=notes,
        drum_hits=[*((at, "low") for at in kicks), *((at, "mid") for at in snares)],
    )
    assert (grid.seconds_at(metre) / BEAT - pickup) % metre == pytest.approx(0, abs=0.1) or (
        (grid.seconds_at(metre) / BEAT - pickup) % metre == pytest.approx(metre, abs=0.1)
    )


@pytest.mark.parametrize("request_, metre, source", [(None, 5, "drums-and-bass"), ("5/4", 5, "musician"), ("4/4", 4, "musician")])
def test_the_score_follows_it_and_a_choice_wins(monkeypatch, request_, metre, source) -> None:
    raw, beats = raw_of(*band(5, beat=1.0)), followed(5, until=24 * 5 * 1.0)
    timing = {"tempoBpm": 120.0, "beatsSeconds": beats, "tempoStable": True}
    monkeypatch.setattr(score_api, "_timing_of_the_beats", lambda _job, _settings, _record, timing, _raw: dict(timing))
    monkeypatch.setattr(score_api, "stored_meter_request", lambda _record: request_)
    found = score_api.score_timing("job", None, {}, timing, raw)
    assert score_api.score_meter({"timing": found}, raw, request_)[:2] == (metre, source)
    if metre == 5:
        assert found["tempoBpm"] == pytest.approx(60.0) and score_api._beats(found, raw) == (found["beatsSeconds"], True)
    else:
        assert found == timing
