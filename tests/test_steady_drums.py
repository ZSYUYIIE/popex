"""Where the tracked beat slips against steady drums, the bars follow the drums (Cycle 195)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from app import score_api, steady_drums
from app.samba_kick import snare_outweighs
from app.score_api import score_evidence_warnings
from app.steady_drums import backbeat_between, beats_of_the_hits, beats_of_the_triplets, drums_in_threes, steady_beats

BPM, FIRST = 125.0, 0.37
PERIOD = 60 / BPM


def drums(beats: int = 160, first: float = FIRST, period: float = PERIOD) -> tuple[list[float], list[tuple[float, str]]]:
    """Kick on 1 and 3, snare on 2 and 4, hi-hats in eighths, played a few milliseconds loosely."""
    pick = np.random.default_rng(195)
    loose = lambda beat: first + beat * period + float(pick.normal(0, 0.004))  # noqa: E731
    hits = [(loose(beat), "low" if beat % 2 == 0 else "mid") for beat in range(beats)]
    return sorted([time for time, _voice in hits] + [loose(step + 0.5) for step in range(beats)]), hits


def slipping(beats: int = 154) -> list[float]:
    """A tracker that counts 120 and jumps ahead whenever it is a third of a beat behind."""
    times, time = [], FIRST
    for _beat in range(beats):
        times.append(time)
        time += 60 / 120
        behind = (time - FIRST) / PERIOD
        if abs(behind - round(behind)) > 0.33:
            time = FIRST + round(behind) * PERIOD - 0.08
    return times


def test_the_drums_give_the_beat_when_the_tracked_one_slips() -> None:
    onsets, hits = drums()
    beats, bpm = steady_beats(slipping(), onsets, hits)
    assert bpm == pytest.approx(BPM, abs=0.05)
    places = (np.array(beats) - FIRST) / PERIOD
    assert np.abs(places - np.round(places)).max() < 0.03 and np.allclose(np.diff(beats), PERIOD, atol=1e-3)
    assert beats[0] <= slipping()[0] + PERIOD and beats[-1] >= slipping()[-1] - PERIOD


def test_a_beat_that_holds_stays_as_it_is() -> None:
    onsets, hits = drums()
    good = [FIRST + beat * PERIOD for beat in range(158)]
    assert steady_beats(good, onsets, hits) is None
    # Also when the tracker counts eighths, or wavers by a hundredth of a second.
    assert steady_beats([FIRST + step * PERIOD / 2 for step in range(316)], onsets, hits) is None
    assert steady_beats([time + 0.01 * np.sin(index) for index, time in enumerate(good)], onsets, hits) is None
    # One that wavers more gets the same beats, only steady.
    beats, _bpm = steady_beats([time + 0.03 * np.sin(index) for index, time in enumerate(good)], onsets, hits)
    assert np.abs(np.array(beats)[: len(good)] - good).max() < 0.03


def test_a_song_that_moves_keeps_its_tracked_beats() -> None:
    # The band waits for most of a beat in the middle; the tracker follows.
    first, second = drums(80), drums(80, first=FIRST + 80.6 * PERIOD)
    onsets, hits = first[0] + second[0], first[1] + second[1]
    tracked = [FIRST + beat * PERIOD for beat in range(80)] + [FIRST + (80.6 + beat) * PERIOD for beat in range(80)]
    assert steady_beats(tracked, onsets, hits) is None
    # A drummer who drifts plays on no steady grid.
    drift = lambda time: time + 0.4 * np.sin(time / 9)  # noqa: E731
    onsets, hits = drums()
    assert steady_beats(slipping(), [drift(time) for time in onsets], [(drift(time), voice) for time, voice in hits]) is None


def test_too_little_to_go_by() -> None:
    onsets, hits = drums()
    assert steady_beats([], onsets, hits) is None and steady_beats(slipping()[:10], onsets, hits) is None
    assert steady_beats(slipping(), onsets[:20], hits[:10]) is None
    # Hi-hats alone do not say which sixteenth is the beat.
    assert steady_beats(slipping(), onsets, []) is None


def _raw(onsets, hits) -> dict:
    named = dict(hits)
    kinds = {"low": "low_drum", "mid": "mid_drum"}
    return {
        "warnings": [], "pitchedNoteEvents": [],
        "percussionEvents": [
            {"timeSeconds": time, "hits": [{"kind": kinds[named[time]], "confidence": 0.9}] if time in named else []} for time in onsets
        ],
    }


def test_the_timing_says_so_and_a_chosen_tempo_is_mended_too(monkeypatch: pytest.MonkeyPatch) -> None:
    onsets, hits = drums()
    monkeypatch.setattr(score_api, "broad_voice_for_hit", lambda kind, _confidence: (kind, True))
    timing = {"beatsSeconds": slipping(), "tempoBpm": 120.2, "downbeatsSeconds": [0.4]}
    found = score_api._timing_of_the_beats("job", SimpleNamespace(), {}, timing, _raw(onsets, hits))
    assert found["slippingBeat"] and found["tempoBpm"] == pytest.approx(BPM, abs=0.05) and found["downbeatsSeconds"] is None
    assert timing["beatsSeconds"] == slipping()  # the saved analysis stays as it is

    monkeypatch.setattr(score_api, "stored_tempo_request", lambda _record: 125)
    monkeypatch.setattr(score_api, "chosen_timing", lambda *_args: {**timing, "tempoSource": "musician", "dottedBeat": False})
    chosen = score_api._timing_of_the_beats("job", SimpleNamespace(), {}, timing, _raw(onsets, hits))
    assert chosen["tempoSource"] == "musician" and np.allclose(np.diff(chosen["beatsSeconds"]), PERIOD, atol=1e-3)


def test_the_note_says_what_the_bars_follow() -> None:
    evidence = {
        "tempoConfidence": 0.9, "meterConfidence": None, "tempoStable": True, "meterSource": "drums-and-bass", "slippingBeat": True,
        "beatGrid": SimpleNamespace(tempo_bpm=125.0, mode="steady", bar_phase_source="drums", short_found=False),
        "beatsHalved": False, "percussionEventCount": 300, "beatsPerMeasure": 4, "compound": False,
    }
    warnings = score_evidence_warnings({"warnings": [], "measures": [{}]}, evidence)
    assert any("The drums keep a steady 125 per minute" in warning for warning in warnings)


def triplets(beats: int = 96, aside: float = 0.0) -> tuple[list[float], list[tuple[float, str]]]:
    """Strokes on every third of a beat, with the snare on beats 2 and 4, as places in beats that start ``aside``."""
    strokes = [third / 3 + aside for third in range(1, 3 * beats - 3)]
    return strokes, sorted([(beat + aside, "low" if beat % 2 == 0 else "mid") for beat in range(1, beats - 1)])


def test_triplets_with_a_backbeat_keep_their_tempo() -> None:
    tracked = [0.3 + 0.5 * beat for beat in range(96)]
    strokes, drums_heard = triplets()
    at = lambda place: 0.3 + 0.5 * place  # noqa: E731
    onsets = [at(place) for place in strokes]
    assert beats_of_the_hits(tracked, onsets, [(at(place), voice) for place, voice in drums_heard], onsets) is None
    # The same strokes are sixteenths of a slower song when the snare has its backbeat there.
    slower = [(at(beat * 4 / 3), "low" if beat % 2 == 0 else "mid") for beat in range(1, 70)]
    found = beats_of_the_hits(tracked, onsets, slower, onsets)
    assert found is not None and found[1] == pytest.approx(90, abs=0.2)


@pytest.mark.parametrize("aside", [1 / 3, -1 / 3])
def test_the_snare_says_which_stroke_of_a_triplet_is_the_beat(aside: float) -> None:
    found = beats_of_the_triplets(*triplets(aside=aside), 96)
    assert found is not None
    assert max(abs((place - aside + 0.5) % 1 - 0.5) for place in found) < 0.02 and len(found) >= 94
    assert beats_of_the_triplets(*triplets(), 96) is None  # they lie right
    strokes, drums_heard = triplets(aside=aside)
    assert beats_of_the_triplets(strokes, [hit for hit in drums_heard if hit[1] == "low"], 96) is None  # without a snare
    assert beats_of_the_triplets(strokes[:30], drums_heard, 96) is None and beats_of_the_triplets(strokes, drums_heard, 10) is None


def test_a_tracker_that_slips_by_a_third_is_mended() -> None:
    (strokes, hits), (later, later_hits) = triplets(), triplets(aside=1 / 3)
    strokes = [place for place in strokes if place < 47.9] + [place for place in later if place > 47.9]
    hits = [hit for hit in hits if hit[0] < 47.9] + [hit for hit in later_hits if hit[0] > 47.9]
    found = beats_of_the_triplets(strokes, hits, 96)
    assert found is not None
    assert all(abs(place - round(place)) < 0.02 for place in found if place < 47) and all(
        abs(place - 1 / 3 - round(place - 1 / 3)) < 0.02 for place in found if place > 49
    )


def test_triplets_are_written_on_their_snare(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(score_api, "broad_voice_for_hit", lambda kind, _confidence: (kind, True))
    at = lambda place: 0.3 + 0.5 * place  # noqa: E731
    strokes, hits = triplets(aside=1 / 3)
    timing = {"beatsSeconds": [at(beat) for beat in range(96)], "tempoBpm": 120.0, "downbeatsSeconds": [0.3]}
    found = score_api._at_written_speed(timing, _raw([at(place) for place in strokes], [(at(place), voice) for place, voice in hits]))
    assert found["slidOneSixteenth"] and abs((found["beatsSeconds"][5] - 0.3) / 0.5 % 1 - 1 / 3) < 0.03


def test_drums_in_threes_need_a_backbeat_and_thirds() -> None:
    strokes, hits = triplets()
    snares = [place for place, voice in hits if voice == "mid"]
    assert drums_in_threes(strokes, snares)
    assert not drums_in_threes(strokes, []) and not drums_in_threes(strokes[:20], snares)
    assert not drums_in_threes([quarter / 4 for quarter in range(4, 360)], snares)


def hip_hop(bars: int = 24, period: float = 60 / 85) -> tuple[list[float], list[tuple[float, str]]]:
    """A backbeat with swung sixteenths: every stroke lies on a sixth of the beat."""
    pick = np.random.default_rng(468)
    bar = [*((at, "low") for at in (0, 5 / 6, 2.5)), *((at, "mid") for at in (1, 11 / 6, 2, 3))]
    hits = sorted((FIRST + (4 * number + at) * period + float(pick.normal(0, 0.004)), voice) for number in range(bars) for at, voice in bar)
    hats = [FIRST + (4 * number + 1.5) * period for number in range(bars)]
    return sorted([time for time, _voice in hits] + hats), hits


def test_swung_sixteenths_are_no_tempo_half_as_fast_again() -> None:
    onsets, hits = hip_hop()
    # The tracker is drawn to the early strokes, so its beats fit none of the sixteenths.
    beats = [FIRST + (beat + (0.0, 0.03, -0.12, -0.13)[beat % 4]) * 60 / 85 for beat in range(96)]
    assert beats_of_the_hits(beats, onsets, hits, onsets) is None
    # The same hits under a tracker that follows no beat of theirs still get another one.
    assert beats_of_the_hits([FIRST + beat * 60 / 71 for beat in range(80)], onsets, hits, onsets) is not None


def test_hip_hop_that_keeps_a_steady_beat_is_followed_by_its_drums() -> None:
    onsets, hits = hip_hop()
    period = 60 / 85
    places = np.arange(96) + np.array([0.0, 0.03, -0.12, -0.13])[np.arange(96) % 4]
    places[70:] -= 0.46  # the tracker slips by half a beat towards the end
    beats, bpm = steady_beats((FIRST + places * period).tolist(), onsets, hits)
    found = (np.array(beats) - FIRST) / period
    assert bpm == pytest.approx(85, abs=0.1) and np.abs(found - np.round(found)).max() < 0.03
    # Beats that the strokes fit stay, whatever the sixteenths do.
    assert steady_beats([FIRST + beat * period for beat in range(96)], onsets, hits) is None


def test_a_slow_shuffle_counted_half_as_fast_again_gets_no_steady_beat() -> None:
    """Its strokes lie on sixths of the counted beat too, but its kicks do not lie on the beat with its snares."""
    period = 1.0
    hits = sorted((bar * 4 * period + at, voice) for bar in range(24) for at, voice in ((0, "low"), (2, "low"), (1, "mid"), (3, "mid")))
    onsets = sorted(beat * period + third for beat in range(96) for third in (0, 2 / 3))
    counted = np.arange(144) * period / 1.5
    counted[100:] -= 0.15
    assert steady_beats(counted.tolist(), onsets, hits) is None


def _metal(aside: float, *, heard: float = 1.0) -> tuple[list[float], list[float]]:
    """A backbeat and kicks in running sixteenths over 80 beats, counted in beats that lie ``aside`` the real ones."""
    pick = np.random.default_rng(7)
    snares = [beat + aside for beat in range(1, 78, 2) if pick.random() < heard]
    return snares, [place / 4 + aside for place in range(0, 310) if pick.random() < 0.6]


def test_the_backbeat_of_dense_metal_says_where_its_beats_are() -> None:
    for heard in (1.0, 0.5):
        assert backbeat_between(*_metal(0.5, heard=heard), 80)
        assert not backbeat_between(*_metal(0.0, heard=heard), 80)
    # Dance music: a kick on every beat and a clap between them, on every beat or on every other.
    kicks = [float(beat) for beat in range(80)]
    assert not backbeat_between([beat + 0.5 for beat in range(80)], kicks, 80)
    assert not backbeat_between([beat + 0.5 for beat in range(0, 80, 2)], kicks, 80)
    # A kick moved onto the beats by mistake does not outweigh a whole backbeat.
    some = [*range(0, 80, 2), *(beat + 0.5 for beat in range(0, 80, 3))]
    assert backbeat_between([beat + 0.5 for beat in range(0, 80, 2)], some, 80)
    assert not backbeat_between([beat + 0.5 for beat in range(0, 80, 4)], some, 80)
    assert not backbeat_between([1.5, 3.5], _metal(0.5)[1], 80)


def test_beats_between_the_backbeat_move_onto_it(monkeypatch: pytest.MonkeyPatch) -> None:
    beat = 0.4
    snares, kicks = _metal(0.0)
    raw = {
        "percussionEvents": sorted(
            ({"timeSeconds": 1 + at * beat, "hits": [{"kind": kind, "confidence": 0.9}]} for kind, places in (("snare", snares), ("kick", kicks)) for at in places),
            key=lambda event: event["timeSeconds"],
        ),
        "pitchedNoteEvents": [],
    }
    timing = {"beatsSeconds": [1 + (at + 0.5) * beat for at in range(78)], "tempoBpm": 150.0}
    monkeypatch.setattr(score_api, "odds_of_beats", lambda _heard: -1.0)
    moved = score_api._on_the_likeliest_sixteenth(timing, raw)
    assert moved["besideTheBeat"] and moved["beatsSeconds"][0] == pytest.approx(1 + beat)
    assert score_api._on_the_likeliest_sixteenth(moved, raw) is moved
    # Likely bars say more than the snare.
    monkeypatch.setattr(score_api, "odds_of_beats", lambda _heard: 1.0)
    assert score_api._on_the_likeliest_sixteenth(timing, raw) is timing


def _rough_metal(bpm: float, seconds: float = 60.0) -> tuple[list[float], list[tuple[float, str]]]:
    """Kicks in sixteenths that are heard roughly, and a backbeat with many fills."""
    pick, beat = np.random.default_rng(3), 60 / bpm
    beats = int(seconds / beat)
    kicks = [place / 4 * beat for place in range(4 * beats) if pick.random() < 0.6]
    snares = [number * beat for number in range(1, beats, 2)] + [place / 4 * beat for place in range(4 * beats) if pick.random() < 0.16]
    named = sorted((max(0.0, at + pick.normal(0, 0.016)), voice) for voice, places in (("low", kicks), ("mid", snares)) for at in places)
    return [at for at, _voice in named], named


def test_the_snare_chooses_the_speed_of_dense_metal() -> None:
    hits, named = _rough_metal(180)
    wrong = np.arange(0.1, 60, 60 / 122).tolist()
    found = beats_of_the_hits(wrong, hits, named, hits)
    assert found is not None
    beats, bpm = found
    assert bpm == pytest.approx(180, abs=0.5)
    assert np.median(np.abs(np.array(beats) * 3 - np.round(np.array(beats) * 3))) < 0.05
    # Without a snare nothing says which of the tempos is played.
    assert beats_of_the_hits(wrong, hits, [(at, voice) for at, voice in named if voice == "low"], hits) is None
    # Nor does it change a song whose snare has its backbeat on the tracked beats.
    tempos, sharp = np.arange(60.0, 220.0, 0.1), np.full(1600, 0.02)
    sharp[np.abs(tempos - 180) < 0.3] = 0.3
    snares = [np.arange(first, first + 8, 2 * 60 / 120) for first in range(0, 48, 8)]
    assert steady_drums._tempo_of_the_backbeat(tempos, sharp, snares, 120.0) is None
    assert steady_drums._tempo_of_the_backbeat(tempos, sharp, [part * 2 / 3 for part in snares], 120.0) == pytest.approx(180, abs=0.5)


def test_a_galloping_kick_does_not_move_beats_that_carry_the_snare() -> None:
    snares = [float(beat) for beat in range(1, 80, 2)]
    gallop = [beat + step for beat in range(80) for step in ((0.5, 0.75) if beat % 2 else (0, 0.5))]
    assert snare_outweighs(snares, gallop, 0.5)
    house = [beat + 0.5 for beat in range(80)]
    assert not snare_outweighs(snares, house, 0.5)
    assert not snare_outweighs(snares[:8], gallop, 0.5)


def test_rough_hits_mend_a_slip_where_the_snare_agrees() -> None:
    hits, named = _rough_metal(150)
    period = 60 / 150
    good = [beat * period for beat in range(149)]
    # The tracker counts a little fast and jumps back when it is half a beat ahead.
    slipped = [(beat - (beat * 0.03 % 0.5)) * period for beat in range(149)]
    beats, bpm = steady_beats(slipped, hits, named)
    assert bpm == pytest.approx(150, abs=0.2)
    places = np.array(beats) / period
    assert np.abs(places - np.round(places)).max() < 0.1
    # Beats that hold stay, and nothing is done without snares.
    assert steady_beats(good, hits, named) is None
    assert steady_beats(slipped, hits, [(at, voice) for at, voice in named if voice == "low"]) is None
    # A tempo that moves shows no steady one.
    moved = lambda time: time + 0.25 * np.sin(time / 8)  # noqa: E731
    assert steady_beats([moved(time) for time in slipped], [moved(time) for time in hits], [(moved(at), voice) for at, voice in named]) is None


def test_on_a_steady_tempo_the_kick_says_more() -> None:
    snares = [float(beat) for beat in range(1, 80, 2)]
    dance = [*(beat + 0.5 for beat in range(80)), *(float(beat) for beat in range(0, 80, 2))]
    assert snare_outweighs(snares, dance, 0.5) and not snare_outweighs(snares, dance, 0.5, steady=True)
