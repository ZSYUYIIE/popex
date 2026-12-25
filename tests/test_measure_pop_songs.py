"""The numbers of the contributor script that measures whole drafts (Cycle 225). No song and no audio is needed."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from measure_pop_songs import _fifths, _known_chord, compare, found_and_right  # noqa: E402

BEATS = [0.5 + index * 0.5 for index in range(17)]
SONG = {
    "beats": BEATS, "downbeats": BEATS[::4], "end": BEATS[-1], "key": "G:maj",
    "chords": [(0.5, 4.5, "G:maj"), (4.5, 6.5, "E:min7/G"), (6.5, 8.5, "C:sus4")],
    "melody": [(0.5, 0.9, 79, 90), (1.0, 1.4, 81, 90), (1.25, 1.4, 83, 90)],
    "bass": [(0.5, 2.0, 43, 88)], "accompaniment": [(0.5, 2.4, 59, 70), (0.5, 2.4, 62, 70)],
    "drums": [(0.5, 36, 100), (0.5, 42, 80), (1.0, 38, 100), (1.0, 42, 80)],
}


def note(kind: str, start: float, midi: int, beat: float) -> dict:
    return {"sourceKind": kind, "startSeconds": start, "midiNote": midi, "quantizedBeat": beat}


def hit(voice: str, start: float) -> dict:
    return {"broadVoice": voice, "rawTimeSeconds": start}


def score(shift: float = 0.0, tempo: float = 120.0) -> dict:
    first = [
        note("mix_melody", 0.51, 79, 0), note("mix_melody", 1.01, 81, 1), note("mix_melody", 1.26, 83, 2),
        note("mix_bass", 0.5, 43, 0), note("mix_bass", 1.5, 43, 2), note("mix_chords", 0.52, 59, 0),
    ]
    symbols = ["G", "G", "Em", "C"]
    return {
        "timing": {"tempoBpm": tempo, "beatsPerMeasure": 4}, "tonality": {"keySignature": {"fifths": 1}},
        "measures": [
            {"measureIndex": bar, "startSeconds": 0.5 + 2 * bar + shift, "endSeconds": 2.5 + 2 * bar + shift,
             "chordSymbol": symbols[bar], "chordChanges": [], "notes": first if bar == 0 else [],
             "percussionHits": [hit("low_drum", 0.51), hit("mid_drum", 0.5), hit("closed_high_frequency", 1.02)] if bar == 0 else []}
            for bar in range(4)
        ],
    }


def test_a_draft_is_compared_with_what_was_played() -> None:
    found = compare(score(), SONG)
    assert (found["tempo"], found["bars"], found["key"], found["chords"]) == (100, 100, 100, 100)
    assert (found["melody right"], found["melody found"]) == (100, 100)
    assert (found["bass right"], found["bass found"]) == (50, 100)
    assert (found["accompaniment right"], found["accompaniment found"]) == (100, 50)
    # The bass drum and one hi-hat are right; the snare is written where the bass drum played.
    assert (found["drums right"], found["drums found"]) == (pytest.approx(200 / 3), 50)
    assert found["rhythm"] == pytest.approx(80)  # the third melody note is written half a beat late


def test_bars_half_a_beat_off_and_a_double_tempo_count_as_wrong() -> None:
    found = compare(score(shift=0.25, tempo=240), SONG)
    assert (found["tempo"], found["bars"], found["rhythm"]) == (0, 0, 0)


def test_the_written_place_follows_the_metre_of_the_score() -> None:
    in_two = score()
    in_two["timing"]["beatsPerMeasure"] = 2
    in_two["measures"] = [
        {**in_two["measures"][0], "measureIndex": bar, "startSeconds": 0.5 + bar, "endSeconds": 1.5 + bar,
         "notes": [note("mix_bass", 0.5, 43, 2)] if bar == 1 else []}
        for bar in range(4)
    ]
    assert compare(in_two, SONG)["rhythm"] == 0
    in_two["measures"][1]["notes"] = [note("mix_melody", 1.01, 81, 1)]
    assert compare(in_two, SONG)["rhythm"] == 100


def test_keys_chords_and_matches() -> None:
    assert [_fifths(key) for key in ("C:maj", "A:min", "Gb:maj", "F#:maj", "F:maj", "E:min", None)] == [0, 0, -6, -6, -1, 1, None]
    assert _known_chord("Bb:min7") == _known_chord("A#:min") and _known_chord("C:sus4") is None and _known_chord("N") is None
    assert found_and_right([1.0, 2.0, 2.02], [1.05, 2.0], 0.07) == pytest.approx(80)
