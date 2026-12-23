"""A bass line that walks between root and fifth is not a chord change (cycle 51)."""

from __future__ import annotations

import numpy as np
import pytest

from app.audio_chords import recognize_chords
from test_audio_chords import BEAT, SR, drums, tone
from test_seventh_chords import QUALITIES, split


def song(halves: list[tuple[str, int]], *, bass_level: float = 0.5, chord_level: float = 0.1):
    """Two beats per entry: ``(chord, bass offset from the chord's root in semitones)``."""
    parts, basses = [], []
    for symbol, offset in halves:
        root, quality = split(symbol)
        for _ in range(2):
            parts.append(
                sum(tone(60 + (root + step) % 12, BEAT, level=chord_level) for step in QUALITIES[quality]).astype(
                    "float32"
                )
            )
            basses.append(tone(36 + root + offset, BEAT, level=bass_level))
    beats = [index * BEAT for index in range(len(halves) * 2 + 1)]
    return np.concatenate(parts), np.concatenate(basses), beats


def half_symbols(result: dict) -> list[str]:
    per_beat: list[str | None] = []
    for segment in result["segments"]:
        per_beat += [segment["symbol"]] * segment["beats"]
    return [
        "/".join(sorted({str(symbol) for symbol in per_beat[index : index + 2]}))
        for index in range(0, len(per_beat) - 1, 2)
    ]


def root_fifth(bars: list[str]) -> list[tuple[str, int]]:
    return [half for symbol in bars for half in ((symbol, 0), (symbol, 7))]


@pytest.mark.parametrize("source", ["stems", "mix"])
def test_a_root_fifth_bass_keeps_one_chord_per_bar(source):
    bars = ["D", "Bm", "G", "A", "D", "Bm", "G", "A"]
    accompaniment, bass, beats = song(root_fifth(bars))
    if source == "stems":
        result = recognize_chords(beats, meter=4, accompaniment=accompaniment, bass=bass)
    else:
        result = recognize_chords(beats, meter=4, mix=accompaniment + bass + drums(len(accompaniment) / SR))
    assert half_symbols(result) == [symbol for symbol in bars for _ in range(2)]


@pytest.mark.parametrize("source", ["stems", "mix"])
def test_a_real_change_to_the_chord_on_the_fifth_is_still_heard(source):
    # C then G inside each bar: the treble changes with the bass.
    halves = [("C", 0), ("G", 0), ("Am", 0), ("F", 0), ("C", 0), ("G", 0), ("F", 0), ("C", 0)]
    accompaniment, bass, beats = song(halves, bass_level=0.3, chord_level=0.2)
    if source == "stems":
        result = recognize_chords(beats, meter=4, accompaniment=accompaniment, bass=bass)
    else:
        result = recognize_chords(beats, meter=4, mix=accompaniment + bass + drums(len(accompaniment) / SR))
    assert half_symbols(result) == [symbol for symbol, _ in halves]


def test_a_chord_over_its_fifth_for_a_whole_bar_is_still_that_chord():
    # G over a D bass (a second-inversion G) for whole bars, between plain bars.
    halves = [("C", 0), ("C", 0), ("G", 7), ("G", 7), ("C", 0), ("C", 0), ("G", 7), ("G", 7)]
    accompaniment, bass, beats = song(halves, bass_level=0.3, chord_level=0.2)
    result = recognize_chords(beats, meter=4, accompaniment=accompaniment, bass=bass)
    assert half_symbols(result) == [symbol for symbol, _ in halves]


def test_older_scores_with_chords_are_offered_a_redraft():
    from app.score_pipeline import score_outdated_reason

    old = {"score_version": "score-pipeline-v12", "score_chord_symbol_count": 8}
    assert score_outdated_reason(old) == "bass-fifth"
    assert score_outdated_reason({**old, "score_chord_symbol_count": 0}) is None
    assert score_outdated_reason({**old, "score_version": "score-pipeline-v13"}) == "home-note"  # a later reason
