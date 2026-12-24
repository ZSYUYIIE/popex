"""Chords after a key change are heard in the new key, not in the old one (Cycle 119)."""

from __future__ import annotations

import numpy as np
import pytest

from app import audio_chords
from app.audio_chords import recognize_chords
from test_audio_chords import BEAT, NOTE, bar_symbols, tone

# The third is unclear: the key has to settle it.
CHORD = ((0, 0.2), (3, 0.1), (4, 0.1), (7, 0.2))
MAJOR = (0, 2, 4, 5, 7, 9, 11)
NAMES = tuple(NOTE)  # spelled with sharps; the score spells chords in the key of their bar
FLATS = {"Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#", "Bb": "A#"}


def song(*keys: int, meter: int = 4):
    """I vi IV V, one chord a bar, with both thirds sounding, and a sung scale in the key of every bar."""
    sound, bass, notes, chords = [], [], [], []
    seconds = meter * BEAT
    for bar, key in enumerate(keys):
        step = (0, 9, 5, 7)[bar % 4]
        root = (key + step) % 12
        sound.append(sum(tone(60 + (root + above) % 12, seconds, level) for above, level in CHORD))
        bass.append(tone(36 + root, seconds, level=0.3))
        for index, degree in enumerate(MAJOR):
            start = bar * seconds + index * seconds / len(MAJOR)
            notes.append((start, start + seconds / len(MAJOR), 60 + (key + degree) % 12, 0.9, "vocals"))
        chords.append(NAMES[root] + ("m" if step == 9 else ""))
    beats = [index * BEAT for index in range(len(keys) * meter + 1)]
    return np.concatenate(sound), np.concatenate(bass), beats, notes, chords


def sharp(symbols):
    """The same chords spelled with sharps."""
    return [symbol and FLATS.get(symbol.rstrip("m"), symbol.rstrip("m")) + "m" * symbol.endswith("m") for symbol in symbols]


def heard(sound, bass, beats, notes, *, meter: int = 4, **options):
    return recognize_chords(beats, meter=meter, accompaniment=sound, bass=bass, mix=sound + bass, notes=notes, **options)


def only_the_scale_decides(monkeypatch) -> None:
    """The notes tell the key and nothing else, as where they hold no thirds."""
    monkeypatch.setattr(audio_chords, "_NOTE_WEIGHT", 0.0)
    monkeypatch.setattr(audio_chords, "_SCALE_BONUS_WITH_NOTES", audio_chords._SCALE_BONUS)
    monkeypatch.setattr(audio_chords, "chord_log_chances", lambda witnesses, _loudness: np.zeros((len(witnesses), 37)))
    monkeypatch.setattr(audio_chords, "order_gains", lambda: np.zeros((37, 37)))
    monkeypatch.setattr(audio_chords, "_SHAPE_WEIGHT", 10.0)


def test_each_part_uses_its_own_scale(monkeypatch) -> None:
    only_the_scale_decides(monkeypatch)
    sound, bass, beats, notes, chords = song(*[0] * 24, *[1] * 12)
    assert sharp(bar_symbols(heard(sound, bass, beats, notes))) == chords


def test_one_scale_for_the_whole_song_pulls_the_chords_after_the_change(monkeypatch) -> None:
    sound, bass, beats, notes, chords = song(*[0] * 24, *[1] * 12)
    only_the_scale_decides(monkeypatch)
    monkeypatch.setattr(audio_chords, "_key_spans", lambda notes, edges, position: [(0, len(edges))])
    assert sharp(bar_symbols(heard(sound, bass, beats, notes))) != chords


def test_a_song_in_one_key_is_one_part() -> None:
    _sound, _bass, beats, notes, _chords = song(*[0] * 36)
    edges = list(zip(beats, beats[1:]))
    assert audio_chords._key_spans(notes, edges, np.arange(len(edges)) % 4) == [(0, 144)]
    assert audio_chords._key_spans(None, edges, np.arange(len(edges)) % 4) == [(0, 144)]


@pytest.mark.parametrize("meter", (3, 4))
def test_a_new_part_starts_on_its_bar(meter: int) -> None:
    _sound, _bass, beats, notes, _chords = song(*[0] * 24, *[1] * 12, meter=meter)
    edges = list(zip(beats, beats[1:]))
    spans = audio_chords._key_spans(notes, edges, np.arange(len(edges)) % meter)
    assert spans == [(0, 24 * meter), (24 * meter, 36 * meter)]


def test_a_song_that_starts_inside_a_bar_keeps_its_first_beats() -> None:
    _sound, _bass, beats, notes, _chords = song(*[0] * 24, *[1] * 12)
    edges = list(zip(beats, beats[1:]))[2:]
    spans = audio_chords._key_spans(notes, edges, (np.arange(len(edges)) + 2) % 4)
    assert spans == [(0, 94), (94, 142)]


def test_the_saved_scale_is_the_first_part_s() -> None:
    sound, bass, beats, notes, _chords = song(*[0] * 24, *[1] * 12)
    assert NOTE[heard(sound, bass, beats, notes)["scaleTonic"]] == 0
