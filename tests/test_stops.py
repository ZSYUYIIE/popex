"""A song that stops for a few seconds is counted right on both sides of the silence (Cycle 389)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from app import score_api
from app.analysis import _beats_around_stops, _stops, _track_beat
from app.beat_grid import build_beat_grid
from app.half_bars import find_bars_of_four
from app.score_api import score_evidence_warnings
from app.stops import Joined, joined_at_stops, silences
from test_half_bars import song, starts

BEAT = 0.5
RATE, HOP = 22050, 512
SNARE, KICK, HAT = (1.0, 3.0, 3.75), (0.0, 1.5, 2.5), tuple(step / 2 for step in range(8))


def played(places, bars, start=0.0):
    return [start + (4 * bar + place) * BEAT for bar in range(bars) for place in places]


def stopped(gap, bars=12):
    """Kick, snare and hi-hat with ``gap`` seconds of silence after ``bars`` bars, and when the music goes on."""
    resumes = bars * 4 * BEAT + gap
    return [[*played(voice, bars), *played(voice, bars, resumes)] for voice in (KICK, SNARE, HAT)], resumes


def tracked(resumes, bars=12, aside=0.0):
    before = [beat * BEAT for beat in range(4 * bars)]
    return [*before, *(resumes + (aside + beat) * BEAT for beat in range(4 * bars - 1))]


def test_only_real_silences_count() -> None:
    notes = [(0.0, 4.0, 60, 0.9), (4.5, 5.0, 62, 0.9), (8.0, 9.0, 60, 0.9), (9.2, 9.4, 50, 0.9)]
    assert silences([1.0, 5.2, 10.8], notes) == [(5.2, 8.0)]
    assert silences([], []) == [] and silences([3.0], []) == []


@pytest.mark.parametrize("gap", [1.8, 2.63, 3.1, 4.37])
def test_the_groove_goes_on_in_its_bars(gap: float) -> None:
    voices, resumes = stopped(gap)
    silent = silences(sorted(sum(voices, [])), [])
    assert len(silent) == 1 and silent[0][1] == resumes
    for beats_fit in (True, False):
        joined = joined_at_stops(tracked(resumes), silent, voices, beats_fit=beats_fit)
        late = (joined.closed(resumes) if joined else resumes) / (4 * BEAT)
        assert late == pytest.approx(round(late), abs=0.02)


def test_beats_followed_between_the_beats_on_one_side_do_not_mislead() -> None:
    voices, resumes = stopped(2.63)
    joined = joined_at_stops(tracked(resumes, aside=0.5), silences(sorted(sum(voices, [])), []), voices)
    late = joined.closed(resumes) / (4 * BEAT)
    assert late == pytest.approx(round(late), abs=0.02)


def test_without_a_groove_the_beats_are_put_in_a_row() -> None:
    _voices, resumes = stopped(2.63)
    joined = joined_at_stops(tracked(resumes), [(23.5, resumes)])
    assert joined.closed(resumes) / BEAT % 1 == pytest.approx(0.0, abs=0.01) or joined.closed(resumes) / BEAT % 1 > 0.99
    assert joined_at_stops(tracked(24.0), [(23.5, 24.0)]) is None  # they lie so already
    assert joined_at_stops([0.0, 0.5], [(1.0, 3.0)]) is None and joined_at_stops(None, [(1.0, 3.0)]) is None


def test_time_goes_back_and_nothing_that_sounds_changes_its_length() -> None:
    joined = Joined([(10.0, 13.0, 0.7), (20.0, 22.0, -0.4)])
    for seconds in (0.0, 9.9, 10.0, 11.3, 13.0, 15.0, 20.0, 21.0, 22.0, 40.0):
        assert joined.opened(joined.closed(seconds)) == pytest.approx(seconds)
    assert joined.closed(16.0) - joined.closed(14.0) == pytest.approx(2.0)
    assert joined.closed(30.0) == pytest.approx(30.0 - 0.7 + 0.4)
    raw = {"warnings": [], "pitchedNoteEvents": [{"startSeconds": 14.0, "endSeconds": 15.0, "midiNote": 60}],
           "percussionEvents": [{"timeSeconds": 25.0, "hits": []}]}
    moved = joined.raw(raw)
    assert moved["pitchedNoteEvents"][0]["endSeconds"] == pytest.approx(14.3)
    assert moved["percussionEvents"][0]["timeSeconds"] == pytest.approx(24.7)
    assert raw["percussionEvents"][0]["timeSeconds"] == 25.0  # what was heard stays as it is


def test_as_many_beats_as_fit_lie_in_a_silence() -> None:
    joined = Joined([(10.0, 14.3, 0.3)])
    timing = joined.timing({"beatsSeconds": [*np.arange(0, 10.1, 0.5).tolist(), *np.arange(14.3, 24, 0.5).tolist()], "barLineSeconds": 15.3})
    assert np.allclose(np.diff(timing["beatsSeconds"]), 0.5) and timing["barLineSeconds"] == pytest.approx(15.0)


def test_whole_bars_can_be_left_out() -> None:
    joined = Joined([(10.0, 19.0, 0.6)])
    short = joined.with_bars(2.0, full=False)
    assert short.spans[0][2] == pytest.approx(6.6) and joined.like(short, 2.0) and not joined.like(Joined([(10.0, 19.0, 0.9)]), 2.0)
    assert short.with_bars(2.0, full=True).spans[0][2] == pytest.approx(0.6)
    strength = np.ones(400)
    assert len(Joined([(10.0, 19.0, 6.0)]).envelope(strength, 0.1)) == 340
    assert len(Joined([(10.0, 19.0, -1.0)]).envelope(strength, 0.1)) == 410


def envelope(gap):
    """Strong onsets on the beat for 12 seconds, ``gap`` seconds of nothing, and 24 seconds more."""
    found = np.zeros(int((36 + gap) * RATE / HOP) + 1)
    times = [*np.arange(0.25, 12, BEAT), *np.arange(12 + gap, 35.5 + gap, BEAT)]
    found[np.round(np.array(times) * RATE / HOP).astype(int)] = 5.0
    return found


def test_the_beat_is_followed_anew_after_a_stop() -> None:
    strength = envelope(3.3)
    beats = np.array(_track_beat(strength, RATE, bpm=120.0)["beatsSeconds"])
    before, after = beats[beats < 11.9], beats[beats > 15.2]
    assert np.abs((before - 0.25 + 0.25) % BEAT - 0.25).max() < 0.05
    assert np.abs((after - 15.3 + 0.25) % BEAT - 0.25).max() < 0.05
    assert 0.35 < np.diff(beats).min() and np.diff(beats).max() < 0.65  # the silence has beats too


def test_long_notes_are_no_stops() -> None:
    strength = np.zeros(int(60 * RATE / HOP))
    strength[:: int(4 * RATE / HOP)] = 5.0
    assert _stops(strength, RATE) == [] and len(_stops(envelope(3.3), RATE)) == 1
    assert len(_beats_around_stops(envelope(3.3), RATE, 120.0, [])) > 40


def test_half_a_bar_costs_little_after_a_silence_only() -> None:
    lengths = [4] * 20 + [2] + [4] * 20
    notes, beats = song(lengths)
    at = starts(lengths)[20]
    unsure = [(a, b, midi, weight * 0.5) for a, b, midi, weight in notes]
    assert find_bars_of_four(unsure, beats, resumed=[at + 2]).short_bars == ((at, 2),)
    whole, count = song([4] * 40)
    assert find_bars_of_four(whole, count, resumed=[80]).short_bars == ()


@pytest.mark.parametrize("gap", [2.63, 3.4])
def test_a_song_that_stops_keeps_its_bars(gap: float, monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """From the tracked beats to the grid, without the recording."""
    monkeypatch.setattr(score_api, "broad_voice_for_hit", lambda kind, _confidence: (kind, True))
    voices, resumes = stopped(gap, 16)
    kinds = ("low_drum", "mid_drum")
    named = {time: kind for voice, kind in zip(voices, kinds) for time in voice}
    raw = {
        "warnings": [], "pitchedNoteEvents": [],
        "percussionEvents": [
            {"timeSeconds": time, "hits": [{"kind": named[time], "confidence": 0.9}] if time in named else []}
            for time in sorted({time for voice in voices for time in voice})
        ],
    }
    timing = {"beatsSeconds": tracked(resumes, 16), "tempoBpm": 120.0, "downbeatsSeconds": []}
    found = score_api._timing_of_the_beats("job", SimpleNamespace(exports_dir=tmp_path), {}, timing, raw)
    assert found["silencesMade"] and timing["beatsSeconds"] == tracked(resumes, 16)
    grid = score_api.score_beat_grid({"timing": found}, raw, beats_per_measure=4)
    bars = np.array([grid.seconds_at(4 * bar) for bar in range(len(grid.times) // 4)])
    first = np.abs(np.arange(16)[:, None] * 2.0 - bars).min(axis=1)
    again = np.abs(resumes + np.arange(15)[:, None] * 2.0 - bars).min(axis=1)
    assert first.max() < 0.05 and again.max() < 0.05
    assert all(b > a for a, b in zip(grid.times, grid.times[1:]))


def test_beats_the_musician_tapped_and_music_without_drums_stay() -> None:
    voices, resumes = stopped(2.63)
    hits = [{"timeSeconds": time, "hits": []} for time in sorted(voices[2])]
    raw = {"warnings": [], "pitchedNoteEvents": [], "percussionEvents": hits}
    assert score_api._joined({"beatsSeconds": tracked(resumes)}, raw) is None
    assert score_api._joined({"beatsSeconds": tracked(resumes), "tappedBeats": 20}, raw) is None


def test_the_grid_without_a_stop_is_the_same() -> None:
    beats = tracked(24.0)
    assert build_beat_grid(beats, meter=4, end_seconds=48.0).times == build_beat_grid(beats, meter=4, end_seconds=48.0, resumed=()).times


def test_the_notes_say_so() -> None:
    evidence = {
        "tempoConfidence": 0.9, "meterConfidence": None, "tempoStable": True, "meterSource": "drums-and-bass", "stopsAt": [75.4],
        "beatGrid": SimpleNamespace(tempo_bpm=112.0, mode="steady", bar_phase_source="drums", short_found=False),
        "beatsHalved": False, "percussionEventCount": 300, "beatsPerMeasure": 4, "compound": False,
    }
    warnings = score_evidence_warnings({"warnings": [], "measures": [{}]}, evidence)
    assert any("silent before 1:15" in warning for warning in warnings)
