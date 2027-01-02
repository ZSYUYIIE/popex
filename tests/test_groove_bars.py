"""Bars of songs with drums that play more than a plain beat (Cycle 139)."""

from __future__ import annotations

from dataclasses import replace
import json
import random

import numpy as np
import pytest

from app import groove_bars, score_api
from app.groove_bars import FEATURE_COUNT, Heard, find_groove_bars, groove_signs, lead_between
from app.score_api import score_beat_grid, score_evidence_warnings, score_meter
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node

CHORDS = ((48, 52, 55), (45, 48, 52), (53, 57, 60), (43, 47, 50))  # C Am F G, one per bar
BARS = 24
# Sixteenths of a bar: kicks, snares, hi-hats.
GROOVES = {
    "plain": ((0, 8), (4, 12), range(0, 16, 2)),
    "syncopated": ((0, 6, 10), (4, 12), range(16)),
    "busy": ((0, 3, 7, 10, 14), (4, 12), range(16)),
    "reggaeton": ((0, 4, 8, 12), (3, 6, 11, 14), range(0, 16, 2)),
    "dance": ((0, 4, 8, 12), (4, 12), (2, 6, 10, 14)),
}


def song(name: str) -> dict[str, list]:
    """A song in quarter notes from its first bar line."""
    kicks, snares, hats = GROOVES[name]
    pick = random.Random(name)
    places = lambda slots: [bar * 4 + slot / 4 + pick.gauss(0, 0.01) for bar in range(BARS) for slot in slots]  # noqa: E731
    notes, bass = [], []
    for bar in range(BARS):
        chord = CHORDS[bar % 4]
        for half in (0, 2):
            notes += [(bar * 4 + half, bar * 4 + half + 1.8, midi + 12, 0.6) for midi in chord]
        for at in (0, 1.5, 2.5):
            bass.append((bar * 4 + at, bar * 4 + at + 0.9, chord[0] - 12, 0.7))
        notes += [(bar * 4 + at, bar * 4 + at + 0.45, chord[k % 3] + 24, 0.7) for k, at in enumerate((0, 0.5, 1.5, 2, 3))]
    return {"notes": notes + bass, "bass": [note[0] for note in bass], "kicks": places(kicks), "snares": places(snares), "others": places(hats)}


def heard(name: str, *, per_beat: int, skipped: int, beat_seconds: float) -> Heard:
    """The song as a tracker counts it: ``per_beat`` pulses a beat, the first ``skipped`` of them lost."""
    parts = song(name)
    pulse = lambda at: at * per_beat - skipped  # noqa: E731
    kept = lambda places: [pulse(at) for at in places if pulse(at) > -0.4]  # noqa: E731
    return Heard(
        pulses=BARS * 4 * per_beat - skipped, pulse_seconds=beat_seconds / per_beat,
        notes=[(pulse(a), pulse(b), midi, weight) for a, b, midi, weight in parts["notes"]],
        **{voice: kept(parts[voice]) for voice in ("bass", "kicks", "snares", "others")},
    )


@pytest.mark.parametrize("name", GROOVES)
@pytest.mark.parametrize("skipped", [0, 1, 3])
def test_bars_start_on_beat_one_whatever_the_drummer_plays(name: str, skipped: int) -> None:
    found = find_groove_bars(heard(name, per_beat=1, skipped=skipped, beat_seconds=0.55))
    assert (found.pulses_per_beat, found.first_pulse) == (1, -skipped % 4)
    assert 0 < found.chance <= 1


@pytest.mark.parametrize("name", ["plain", "syncopated", "busy"])
def test_a_slow_song_counted_in_eighths_keeps_its_own_tempo(name: str) -> None:
    for skipped in (0, 3, 6):
        found = find_groove_bars(heard(name, per_beat=2, skipped=skipped, beat_seconds=60 / 70))
        assert (found.pulses_per_beat, found.first_pulse) == (2, -skipped % 8)


def test_a_tempo_that_is_already_decided_is_kept() -> None:
    slow = heard("syncopated", per_beat=2, skipped=0, beat_seconds=60 / 70)
    assert find_groove_bars(slow, pulses_are_beats=True).pulses_per_beat == 1


def test_too_little_music_is_left_to_the_other_rules() -> None:
    nothing = Heard(pulses=100, pulse_seconds=0.5, notes=[], bass=[], kicks=[1.0], snares=[], others=[])
    assert find_groove_bars(nothing) is None


def test_every_way_to_count_is_described() -> None:
    ways, signs = groove_signs(heard("syncopated", per_beat=1, skipped=0, beat_seconds=0.55))
    assert ways == [(4, first) for first in range(4)] + [(8, first) for first in range(8)]
    assert signs.shape == (12, FEATURE_COUNT) and np.isfinite(signs).all()
    kicks = signs[0, :16]
    assert [slot for slot in range(16) if kicks[slot] > 0.5] == [0, 6, 10]
    assert np.allclose(np.roll(kicks, -4), signs[1, :16])  # counted from beat 2


def _recording(name: str, *, per_beat: int, beat_seconds: float, timing: dict | None = None) -> tuple[dict, dict]:
    parts, start = song(name), 0.4
    at = lambda beat: start + beat * beat_seconds  # noqa: E731
    kinds = {"kicks": "kick", "snares": "snare", "others": "closed_hihat"}
    events = [
        {"timeSeconds": at(beat), "hits": [{"kind": kind, "confidence": 0.9}]}
        for voice, kind in kinds.items() for beat in parts[voice] if beat >= 0
    ]
    bass = set(parts["bass"])
    raw = {
        "percussionEvents": sorted(events, key=lambda event: event["timeSeconds"]),
        "pitchedNoteEvents": [
            {"startSeconds": at(a), "endSeconds": at(b), "midiNote": midi, "confidence": weight,
             "sourceKind": "mix_bass" if a in bass and midi < 48 else "mix_chords"}
            for a, b, midi, weight in parts["notes"]
        ],
    }
    beats = [at(pulse / per_beat) for pulse in range(BARS * 4 * per_beat)]
    return {"timing": {"beatsSeconds": beats, "tempoBpm": 60 * per_beat / beat_seconds, **(timing or {})}}, raw


def test_beats_between_the_pulses_are_found_in_a_song_with_a_strange_stretch(monkeypatch) -> None:
    """The likeliest reading of a whole song can be one that no stretch of it supports."""
    halves = heard("syncopated", per_beat=2, skipped=1, beat_seconds=0.55)
    tracked = heard("syncopated", per_beat=1, skipped=0, beat_seconds=0.55)
    leads = iter([1.6, 0.4, 0.9])
    monkeypatch.setattr(groove_bars, "stretches", lambda pulses: [(0, 40), (30, 40), (pulses - 40, 40)])
    monkeypatch.setattr(groove_bars, "lead_between", lambda _stretch: next(leads))
    assert find_groove_bars(tracked, halves=halves).between
    leads = iter([1.6, -1.2, None])
    assert not find_groove_bars(tracked, halves=halves).between


def test_a_stretch_that_fits_neither_way_has_no_say(monkeypatch) -> None:
    ways = [(length, first) for length in (4, 8) for first in range(length)]
    odds = iter([(-0.4, -2.2), (-2.4, -1.4), (-2.6, -1.3)])  # as after a lost half beat: beats, then nothing clear
    monkeypatch.setattr(groove_bars, "stretches", lambda pulses: [(0, 32), (32, 32), (64, 32)])
    monkeypatch.setattr(
        groove_bars, "_odds", lambda _heard: (lambda beats, eighths: (ways, np.array([beats] * 4 + [eighths] * 8)))(*next(odds))
    )
    lead = groove_bars._lead_of_eighths(heard("plain", per_beat=1, skipped=0, beat_seconds=0.5), ways, np.zeros(12))
    assert lead == pytest.approx(-1.8)


def test_a_near_tie_is_a_slow_song(monkeypatch) -> None:
    song = heard("plain", per_beat=1, skipped=0, beat_seconds=0.5)
    for lead, per_beat in ((0.4, 2), (-0.6, 2), (-0.9, 1), (-3.0, 1)):
        monkeypatch.setattr(groove_bars, "_lead_of_eighths", lambda *_args, lead=lead: lead)
        assert find_groove_bars(song).pulses_per_beat == per_beat, lead
        assert find_groove_bars(song, pulses_are_beats=True).pulses_per_beat == 1  # a tempo that is set stays


def test_no_song_is_written_below_fifty(monkeypatch) -> None:
    monkeypatch.setattr(groove_bars, "_lead_of_eighths", lambda *_all: 2.0)
    for bpm, per_beat in ((96, 1), (104, 2)):
        found = find_groove_bars(heard("plain", per_beat=1, skipped=0, beat_seconds=60 / bpm))
        assert found is not None and found.pulses_per_beat == per_beat


def test_a_bossa_nova_in_a_near_tie_is_no_slow_song(monkeypatch) -> None:
    song = replace(
        heard("plain", per_beat=1, skipped=0, beat_seconds=0.45),
        kicks=[2 * pair + place for pair in range(BARS * 2) for place in (0, 1.5)],
    )
    for lead, per_beat in ((0.4, 2), (-0.6, 1), (-0.9, 1)):
        monkeypatch.setattr(groove_bars, "_lead_of_eighths", lambda *_args, lead=lead: lead)
        assert find_groove_bars(song).pulses_per_beat == per_beat, lead


@pytest.mark.parametrize("name", GROOVES)
def test_a_stretch_says_whether_it_stands_on_the_beat(name: str) -> None:
    on_the_beat = heard(name, per_beat=2, skipped=0, beat_seconds=0.55)
    beside_it = heard(name, per_beat=2, skipped=1, beat_seconds=0.55)  # every other pulse is no beat, the first one too
    assert lead_between(on_the_beat) < -0.5 and lead_between(beside_it) > 0.5
    assert lead_between(replace(on_the_beat, pulses=38)) is None
    assert lead_between(replace(on_the_beat, notes=on_the_beat.notes[:19])) is None


def test_the_score_follows_the_groove() -> None:
    analysis, raw = _recording("syncopated", per_beat=2, beat_seconds=60 / 72)
    meter, _source, _confidence = score_meter(analysis, raw)
    grid = score_beat_grid(analysis, raw, beats_per_measure=meter)
    assert meter == 4 and grid.tempo_bpm == pytest.approx(72, abs=0.5)
    assert grid.beat_at(0.4 + 8 * 60 / 72) % 4 == pytest.approx(0, abs=0.05) or grid.beat_at(0.4 + 8 * 60 / 72) % 4 > 3.95


def test_what_the_musician_decided_stays() -> None:
    beat = 60 / 72
    analysis, raw = _recording("syncopated", per_beat=2, beat_seconds=beat, timing={"tempoSource": "musician"})
    assert score_beat_grid(analysis, raw, beats_per_measure=4).tempo_bpm == pytest.approx(144, abs=1)
    analysis, raw = _recording("syncopated", per_beat=2, beat_seconds=beat, timing={"barLineSeconds": 0.4 + 9 * beat})
    grid = score_beat_grid(analysis, raw, beats_per_measure=4)
    assert grid.bar_phase_source == "musician" and round(grid.beat_at(0.4 + 9 * beat)) % 4 == 0


def between(name: str) -> tuple[Heard, Heard]:
    """A song whose tracker follows what plays halfway between the beats, and the same in pulses twice as fast."""
    parts, beat = song(name), 0.55
    made = []
    for per_beat in (1, 2):
        pulse = lambda at: (at - 0.5) * per_beat  # noqa: E731
        made.append(Heard(
            pulses=BARS * 4 * per_beat - per_beat, pulse_seconds=beat / per_beat,
            notes=[(pulse(a), pulse(b), midi, weight) for a, b, midi, weight in parts["notes"]],
            **{voice: [pulse(at) for at in parts[voice] if pulse(at) > -0.4] for voice in ("bass", "kicks", "snares", "others")},
        ))  # fmt: skip
    return made[0], made[1]


@pytest.mark.parametrize("name", ["plain", "syncopated", "dance"])
def test_beats_followed_on_the_hi_hats_are_moved_onto_the_beat(name: str) -> None:
    tracked, halves = between(name)
    found = find_groove_bars(tracked, halves=halves)
    # Beat 1 of the second bar lies half a beat after the fourth tracked pulse.
    assert (found.between, found.pulses_per_beat, found.first_pulse) == (True, 1, 3)
    assert find_groove_bars(tracked, pulses_are_beats=True, halves=halves).between


@pytest.mark.parametrize("name", GROOVES)
@pytest.mark.parametrize("skipped", [0, 1, 3])
def test_beats_that_are_right_stay(name: str, skipped: int) -> None:
    tracked = heard(name, per_beat=1, skipped=skipped, beat_seconds=0.55)
    found = find_groove_bars(tracked, halves=heard(name, per_beat=2, skipped=2 * skipped, beat_seconds=0.55))
    assert found == find_groove_bars(tracked) and not found.between


@pytest.mark.parametrize("name", ["plain", "syncopated", "busy"])
@pytest.mark.parametrize("aside", [0.25, 0.75])
def test_beats_on_another_sixteenth_move_to_where_the_bars_are(name: str, aside: float) -> None:
    beat = 60 / 104
    analysis, raw = _recording(name, per_beat=1, beat_seconds=beat)
    right = analysis["timing"]
    assert score_api._on_the_likeliest_sixteenth(right, raw) is right
    tracked = {**right, "beatsSeconds": [time + aside * beat for time in right["beatsSeconds"]]}
    moved = score_api._on_the_likeliest_sixteenth(tracked, raw)
    assert moved["besideTheBeat"]
    places = [((time - 0.4) / beat + 0.5) % 1 - 0.5 for time in moved["beatsSeconds"]]
    assert max(map(abs, places)) < 0.01
    # A bar line the musician set on a tracked beat says that this is a beat, and swing has its own rules.
    marked = {**tracked, "barLineSeconds": tracked["beatsSeconds"][8]}
    assert score_api._on_the_likeliest_sixteenth(marked, raw) is marked
    swung = {**tracked, "swings": True}
    assert score_api._on_the_likeliest_sixteenth(swung, raw) is swung
    evidence = {"besideTheBeat": True, "beatGrid": score_beat_grid({"timing": moved}, raw, beats_per_measure=4), "meterConfidence": None, "meterSource": "drums-and-bass",
                "beatsPerMeasure": 4, "compound": False, "tempoConfidence": 0.8, "tempoStable": True, "percussionEventCount": 0}
    assert any("on strokes beside it" in item for item in score_evidence_warnings({"warnings": []}, evidence))


def test_the_score_stands_on_the_beats_between_and_says_so() -> None:
    beat = 60 / 104
    analysis, raw = _recording("syncopated", per_beat=1, beat_seconds=beat)
    timing = analysis["timing"]
    timing["beatsSeconds"] = [time + beat / 2 for time in timing["beatsSeconds"]]
    distance = lambda grid: min(grid.beat_at(0.4 + 8 * beat) % 4, -grid.beat_at(0.4 + 8 * beat) % 4)  # noqa: E731
    assert distance(score_beat_grid(analysis, raw, beats_per_measure=4)) < 0.06
    # A bar line on a tracked beat says that this is a beat.
    marked = {"timing": {**timing, "barLineSeconds": timing["beatsSeconds"][8]}}
    grid = score_beat_grid(marked, raw, beats_per_measure=4)
    assert grid.bar_phase_source == "musician" and distance(grid) == pytest.approx(0.5, abs=0.06)
    # One half a beat later is where the score stands anyway.
    marked = {"timing": {**timing, "barLineSeconds": 0.4 + 9 * beat}}
    assert distance(score_beat_grid(marked, raw, beats_per_measure=4)) == pytest.approx(1, abs=0.06)
    # Tapped beats stay as they are.
    tapped = {"timing": {**timing, "tappedBeats": len(timing["beatsSeconds"]), "barLineSeconds": timing["beatsSeconds"][0]}}
    assert distance(score_beat_grid(tapped, raw, beats_per_measure=4)) == pytest.approx(0.5, abs=0.06)
    evidence = {
        "tempoConfidence": 0.8, "meterConfidence": None, "tempoStable": True, "meterSource": "drums-and-bass",
        "beatsBetween": True, "beatGrid": grid, "beatsHalved": False, "percussionEventCount": 0, "beatsPerMeasure": 4, "compound": False,
    }
    assert any("half a beat off" in item for item in score_evidence_warnings({"warnings": []}, evidence))


def test_the_shipped_model_is_plain_bounded_numbers() -> None:
    saved = json.loads(groove_bars._MODEL_PATH.read_text(encoding="utf-8"))
    assert saved["version"] == groove_bars.GROOVE_BARS_VERSION and saved["features"] == FEATURE_COUNT
    assert groove_bars._MODEL_PATH.stat().st_size < 100_000
    for feature, _threshold, left, right, _value in saved["trees"]:
        assert all(0 <= item < FEATURE_COUNT for item in feature)
        assert all(a == b == -1 or node < a < len(feature) > b > node for node, (a, b) in enumerate(zip(left, right)))


def test_older_scores_in_four_with_drums_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-" + "v43", "score_note_count": 40, "score_measure_count": 20, "percussion_event_count": 90,
        "transcription_version": "stem-notes-onset-v31", "separation_status": "completed", "score_time_signature": "4/4",
    }
    assert score_outdated_reason(record) == "groove-bars"
    assert score_outdated_reason({**record, "score_time_signature": "3/4"}) == "first-bar"  # a later reason
    assert score_outdated_reason({**record, "percussion_event_count": 3}) == "first-bar"
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v76"}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"groove-bars"}}}})}}));
""")["html"]
    assert "drums that play more than a plain beat" in page
