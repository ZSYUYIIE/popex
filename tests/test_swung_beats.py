"""The beats of swing, whatever the tracker followed, and running sixteenths that are no eighths."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from app import score_api
from app.groove_bars import running_sixteenths
from app.score_api import score_evidence_warnings
from app.swung_beats import swung_beats
from test_steady_drums import _raw

BARS = 32
BEATS = 4 * BARS
RIDE = [bar * 4 + place for bar in range(BARS) for place in (0, 1, 5 / 3, 2, 3, 11 / 3)]
WALK = [float(place) for place in range(BEATS)]


def counted(places: list[float], ratio: float, shift: float = 0.0) -> list[float]:
    """The same places in beats of which there are ``1 / ratio`` for every played one."""
    return [place for place in (np.asarray(places) / ratio + shift).tolist() if place >= 0]


@pytest.mark.parametrize("ratio, bpm", [(1, 160), (2, 98), (4 / 3, 142), (3 / 2, 127)])
def test_the_played_beats_are_found(ratio: float, bpm: float) -> None:
    beats = int(BEATS / ratio)
    found = swung_beats(counted(RIDE, ratio), counted(WALK, ratio), beats, bpm)
    assert found is not None and found.for_each == ratio and not found.moved
    places = np.asarray(found.places) * ratio
    assert np.abs(places - np.round(places)).max() < 0.02 and np.diff(places) == pytest.approx(1)


@pytest.mark.parametrize("ratio, bpm", [(1, 60), (2 / 3, 90), (1 / 3, 180)])
def test_the_beats_of_a_ballad_are_found(ratio: float, bpm: float) -> None:
    half_notes = [float(place) for place in range(0, BEATS, 2)]
    beats = round(BEATS / ratio)
    found = swung_beats(counted(RIDE, ratio), counted(half_notes, ratio), beats, bpm)
    assert found is not None and found.for_each == ratio and not found.moved
    places = np.asarray(found.places) * ratio
    assert np.abs(places - np.round(places)).max() < 0.02 and np.diff(places) == pytest.approx(1)


def test_a_busy_drummer_still_swings() -> None:
    fills = [place + 1 / 6 for place in range(BEATS) if place % 5 < 3]
    assert 0.65 < len(RIDE) / len([*RIDE, *fills]) < 0.75
    assert swung_beats([*RIDE, *fills], WALK, BEATS, 170) is not None
    fewer = [place for place in WALK if place % 2 or place % 4 == 0]
    assert swung_beats([*RIDE, *fills], fewer, BEATS, 170) is None  # the bass has to walk clearly then
    thirds = [place + 1 / 3 for place in range(0, BEATS, 8)]
    assert swung_beats([*RIDE, *fills, *thirds], WALK, BEATS, 170) is None  # and the first third to stay empty


def test_a_bass_that_is_heard_on_few_of_every_other_beat_walks_when_the_cymbal_is_clear() -> None:
    odd = [place for place in WALK if place % 2]
    assert swung_beats(RIDE, sorted([*odd, *WALK[::8]]), BEATS, 150) is not None
    assert swung_beats(RIDE, sorted([*odd, *WALK[::16]]), BEATS, 150) is None
    fills = [place + 1 / 6 for place in range(0, BEATS, 4)]
    assert swung_beats([*RIDE, *fills], sorted([*odd, *WALK[::8]]), BEATS, 150) is None


def test_other_slow_songs_are_no_ballads_in_swing() -> None:
    half_notes = [float(place) for place in range(0, BEATS, 2)]
    triplets, eighths = ([place / parts for place in range(parts * BEATS)] for parts in (3, 2))
    for strokes in (triplets, eighths, WALK, [*RIDE, *(place + 1 / 3 for place in range(0, BEATS, 8))]):
        assert swung_beats(strokes, half_notes, BEATS, 60) is None
    assert swung_beats(RIDE, half_notes[::4], BEATS, 60) is None  # the bass says too little


def test_beats_on_the_short_strokes_are_moved() -> None:
    found = swung_beats(counted(RIDE, 1, 1 / 3), counted(WALK, 1, 1 / 3), BEATS, 140)
    assert found is not None and found.for_each == 1 and found.moved
    assert np.abs((np.asarray(found.places) - 1 / 3 + 0.5) % 1 - 0.5).max() < 0.02


def test_beats_that_slip_to_the_short_strokes_are_followed() -> None:
    half = BEATS / 2
    slip = lambda places: [place if place < half else place + 1 / 3 for place in places]  # noqa: E731
    found = swung_beats(slip(RIDE), slip(WALK), BEATS, 160)
    assert found is not None and found.moved
    places = np.asarray(found.places)
    assert np.abs(places - np.round(places))[places < half - 12].max() < 0.02 and places[places > half + 12] % 1 == pytest.approx(1 / 3, abs=0.02)
    assert np.diff(places).min() > 0.8 and np.diff(places).max() < 1.2


def test_other_music_does_not_swing() -> None:
    eighths, sixteenths = [place / 2 for place in range(2 * BEATS)], [place / 4 for place in range(4 * BEATS)]
    triplets = [place / 3 for place in range(3 * BEATS)]
    for strokes in (WALK, eighths, sixteenths, triplets):
        assert swung_beats(strokes, WALK, BEATS, 110) is None and swung_beats(strokes, eighths, BEATS, 110) is None
    assert swung_beats(RIDE, [float(place) for place in range(0, BEATS, 2)], BEATS, 130) is None  # a shuffle whose bass does not walk
    assert swung_beats(counted(RIDE, 2), counted(WALK, 2), BEATS // 2, 130) is None  # 260 is no tempo to write
    assert swung_beats(RIDE[:20], WALK, BEATS, 130) is None and swung_beats([], [], 0, 130) is None


def test_running_sixteenths_are_no_thirty_seconds() -> None:
    sixteenths, eighths = [place / 4 for place in range(4 * BEATS)], [place / 2 for place in range(2 * BEATS)]
    assert running_sixteenths(sixteenths, 144)
    assert not running_sixteenths(sixteenths, 84)  # nobody would halve it
    assert not running_sixteenths(eighths, 144)  # a slow song tracked in eighths looks like this
    assert not running_sixteenths(sixteenths[:20], 144)


def _timing(monkeypatch: pytest.MonkeyPatch, strokes: list[float], bass: list[float], beats: int, bpm: float) -> dict:
    monkeypatch.setattr(score_api, "broad_voice_for_hit", lambda kind, _confidence: (kind, True))
    at = lambda place: 0.5 + place * 60 / bpm  # noqa: E731
    monkeypatch.setattr(score_api, "_bass_onsets", lambda _raw: [at(place) for place in bass])
    hits = [(at(place), "low" if index % 4 == 0 else "mid") for index, place in enumerate(strokes) if abs(place - round(place)) < 1e-6]
    timing = {"beatsSeconds": [at(place) for place in range(beats + 1)], "tempoBpm": bpm, "downbeatsSeconds": [0.5]}
    return score_api._timing_of_the_beats("job", SimpleNamespace(), {}, timing, _raw([at(place) for place in strokes], hits))


def test_the_timing_follows(monkeypatch: pytest.MonkeyPatch) -> None:
    found = _timing(monkeypatch, counted(RIDE, 2), counted(WALK, 2), BEATS // 2, 98.0)
    assert found["tempoBpm"] == pytest.approx(196, abs=0.5) and found["swungBpm"] == pytest.approx(98, abs=0.2)
    assert np.diff(found["beatsSeconds"]) == pytest.approx(60 / 196, abs=0.01) and found["downbeatsSeconds"] is None
    moved = _timing(monkeypatch, counted(RIDE, 1, 1 / 3), counted(WALK, 1, 1 / 3), BEATS, 140.0)
    assert moved["shortStrokes"] and "swungBpm" not in moved
    for strokes, bass in ((RIDE, WALK), ([place / 4 for place in range(4 * BEATS)], [])):
        kept = _timing(monkeypatch, strokes, bass, BEATS, 144.0)
        assert kept["writtenSpeed"] and kept["downbeatsSeconds"] == [0.5] and kept["tempoBpm"] == pytest.approx(144, abs=0.5)
    straight = _timing(monkeypatch, [place / 2 for place in range(2 * BEATS)], WALK, BEATS, 144.0)
    assert "writtenSpeed" not in straight


def jazz_waltz(first: int = 0) -> dict:
    """What is heard of a jazz waltz at 160: chords and a low root on beat 1, and drums that say nothing of the bars."""
    at = lambda place: 0.5 + place * 60 / 160  # noqa: E731
    notes = []
    for bar in range(40):
        root = (38, 43, 36, 41)[bar % 4]
        played = [("mix_bass", root + tone, beat, 0.9) for beat, tone in ((0, 0), (1, 7), (2, 4))]
        played += [("mix_chords", root + tone, 0, 2.8) for tone in (12, 16, 19, 23)]
        for kind, midi, beat, length in played:
            start = first + 3 * bar + beat
            notes.append({
                "id": f"n{len(notes)}", "sourceKind": kind, "startSeconds": at(start), "endSeconds": at(start + length),
                "midiNote": midi, "confidence": 0.9, "strength": 0.8,
            })
    drums = [
        {"id": f"r{place:06d}", "sourceKind": "full_mix", "timeSeconds": at(place), "strength": 0.9,
         "hits": [{"kind": "ride", "confidence": 0.9}, {"kind": "kick", "confidence": 0.95}]}
        for place in range(120)
    ]
    timing = {"beatsSeconds": [at(place) for place in range(122)], "tempoBpm": 160.0, "downbeatsSeconds": None, "writtenSpeed": True, "swings": True}
    return {"timing": timing, "raw": {"percussionEvents": drums, "pitchedNoteEvents": notes}}


@pytest.mark.parametrize("first", [0, 1, 2])
def test_the_harmony_says_the_bars_of_a_jazz_waltz(first: int) -> None:
    song = jazz_waltz(first)
    meter, source, _chance = score_api.score_meter({"timing": song["timing"]}, song["raw"])
    assert (meter, source) == (3, "notes")
    grid = score_api.score_beat_grid({"timing": song["timing"]}, song["raw"], beats_per_measure=3)
    bars = [grid.seconds_at(bar * 3) for bar in range(5, 30)]
    places = (np.array(bars) - 0.5) * 160 / 60 - first
    assert np.abs(places - 3 * np.round(places / 3)).max() < 0.1
    tapped = {**song["timing"], "tappedBeats": 122}
    assert score_api._bars_without_drums(tapped, song["raw"], 3, None) is None  # the musician counts
    assert score_api._bars_without_drums(song["timing"], song["raw"], 4, None) is None


def test_the_notes_say_so() -> None:
    evidence = {
        "tempoConfidence": 0.9, "meterConfidence": None, "tempoStable": True, "meterSource": "drums-and-bass",
        "swungBpm": 98.3, "shortStrokes": True,
        "beatGrid": SimpleNamespace(tempo_bpm=196.6, mode="steady", bar_phase_source="drums", short_found=False),
        "beatsHalved": False, "percussionEventCount": 300, "beatsPerMeasure": 4, "compound": False,
    }
    warnings = score_evidence_warnings({"warnings": [], "measures": [{}]}, evidence)
    assert any("first followed at 98 per minute" in warning and "plays at 197" in warning for warning in warnings)
    assert any("short strokes" in warning for warning in warnings)
