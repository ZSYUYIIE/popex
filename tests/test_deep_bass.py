"""The lowest notes of a five-string bass are heard by their overtones (Cycle 286)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from app import deep_bass, note_model
from app.deep_bass import deep_places, placed, with_deep_notes, with_hidden_notes

RATE = note_model.SAMPLE_RATE
DEEP = (24, 24, 27, 23, 24, 26, 23, 24) * 3


def tone(midi: int, seconds: float, loud: float, fall: float) -> np.ndarray:
    time = np.arange(int(seconds * RATE)) / RATE
    wave = sum(np.sin(2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * k * time) / k**1.1 for k in range(1, 13))
    return (loud * wave * np.minimum(1, time / 0.004) * np.exp(-fall * time)).astype(np.float32)


def riff(line, *above: int) -> np.ndarray:
    """A bass in half seconds, and a guitar that plays it so many semitones above."""
    audio = np.zeros(int((len(line) / 2 + 1.5) * RATE), np.float32)
    for beat, midi in enumerate(line):
        at = int((0.5 + beat / 2) * RATE)
        for pitch, loud in ((midi, 0.14), *((midi + step, 0.08) for step in above)):
            sound = tone(pitch, 0.46, loud, 2.0)
            audio[at : at + len(sound)] += sound
    return audio


def share_right(line, played) -> float:
    return float(np.mean([any(abs(note[0] - 0.5 - beat / 2) < 0.08 and note[2] == midi for note in line) for beat, midi in enumerate(played)]))


def heard_line(audio: np.ndarray):
    _activations, notes, struck = note_model.hear_chords(audio)
    return notes, note_model.split_mix_lines(notes, struck=struck, tones=note_model.note_tones(audio, notes))["mix_bass"]


@pytest.mark.parametrize("above", [(), (12,), (12, 19, 24)])
def test_deep_notes_are_heard_under_a_guitar(above: tuple[int, ...]) -> None:
    audio = riff(DEEP, *above)
    notes, line = heard_line(audio)
    better, removed = with_deep_notes(line, notes, audio)
    assert share_right(better, DEEP) >= 0.8 and share_right(better, DEEP) >= share_right(line, DEEP)
    assert all(later[0] >= earlier[1] - 1e-6 for earlier, later in zip(better, better[1:]))  # one note at a time
    kept = [note[:1] + note[2:] for note in better]
    assert all((note[0], note[2], note[3]) not in kept for note in removed)


@pytest.mark.parametrize("above", [(), (0, 7, 12), (12, 19, 24)])
def test_the_octave_above_stays_where_it_is(above: tuple[int, ...]) -> None:
    line = [midi + 12 for midi in DEEP]
    audio = riff(line, *above)
    notes, before = heard_line(audio)
    after, _removed = with_deep_notes(before, notes, audio)
    assert sum(note[2] <= deep_bass.HIGHEST_MIDI for note in after) <= 1


def test_places_are_where_overtones_begin_together() -> None:
    notes = [(1.00, 1.5, 36, 0.5), (1.02, 1.4, 43, 0.6), (1.30, 1.5, 48, 0.4), (2.0, 2.4, 60, 0.9)]
    found = [place for place in deep_places(notes) if place[2] == 24]
    assert [(round(start, 2), end) for start, end, _midi in found] == [(1.01, 1.5), (1.3, 1.5)]
    assert deep_places([(2.0, 2.4, 60, 0.9)]) == []


def test_a_deep_note_takes_the_place_of_its_octave() -> None:
    line = [(0.0, 1.2, 33, 0.7), (1.0, 1.5, 36, 0.5), (2.0, 2.5, 24, 0.5)]
    notes = [*line, (1.01, 1.4, 43, 0.6), (4.0, 4.4, 35, 0.4), (5.0, 5.3, 35, 0.4)]
    places = [(1.0, 1.4, 24), (1.0, 1.4, 25), (2.0, 2.5, 24), (3.0, 3.5, 23), (4.0, 4.4, 23), (5.0, 5.3, 23), (5.35, 5.8, 23)]
    chances = np.array([0.95, 0.9, 0.99, 0.3, 0.9, 0.9, 0.1])
    whole, removed = placed(line, places, chances, notes)
    assert whole == [
        (0.0, 1.0, 33, 0.7), (1.0, 1.5, 24, 0.6), (2.0, 2.5, 24, 0.5),
        (4.0, 4.4, 23, 0.4), (5.0, 5.8, 23, 0.4),  # the last one rings on without a new attack
    ]
    assert removed == [(1.0, 1.5, 36, 0.5)]
    assert placed(line, places, np.zeros(7), notes) == (line, [])


def test_one_deep_note_alone_is_misheard() -> None:
    line = [(1.0, 1.5, 36, 0.5), (2.0, 2.5, 36, 0.5)]
    places = [(1.0, 1.4, 24), (2.0, 2.4, 24)]
    assert placed(line, places, np.array([0.95, 0.95]), line) == (line, [])


def test_deep_notes_need_one_that_was_heard_as_it_is(monkeypatch: pytest.MonkeyPatch) -> None:
    """Under a bass with four strings the note model hears no deep note, whatever the trees think of its octaves."""
    monkeypatch.setattr(deep_bass, "probabilities", lambda _trees, signs: np.full(len(signs), 0.95))
    audio = np.zeros(9 * RATE, np.float32)
    octaves = [(float(at), at + 0.5, 38, 0.6) for at in range(1, 7)]
    assert with_deep_notes(octaves, octaves, audio) == (octaves, [])
    one_heard = [*octaves, (7.0, 7.5, 26, 0.3)]
    line, removed = with_deep_notes(one_heard, one_heard, audio)
    assert {note[2] for note in line} == {26} and removed == octaves


def test_guitars_that_hide_a_bass(monkeypatch: pytest.MonkeyPatch) -> None:
    """The note model hears only the guitars, an octave and more above every note of the bass."""
    monkeypatch.setattr(deep_bass, "_chances", lambda places, _signs: np.array([0.9 if place[2] == 31 else 0.1 for place in places]))
    guitars = [(float(at), at + 0.5, 43, 0.6) for at in range(40)]
    audio = np.zeros(45 * RATE, np.float32)
    line, removed = with_hidden_notes(guitars[:30], guitars, audio)
    assert [(note[0], note[2]) for note in line] == [(float(at), 31) for at in range(40)] and removed == guitars[:30]


def test_a_bass_that_is_not_hidden_stays(monkeypatch: pytest.MonkeyPatch) -> None:
    audio = np.zeros(45 * RATE, np.float32)
    bass = [(float(at), at + 0.5, 31, 0.6) for at in range(40)]
    notes = [note for start, end, midi, loud in bass for note in ((start, end, midi, loud), (start, end, midi + 12, loud))]
    monkeypatch.setattr(deep_bass, "_chances", lambda places, _signs: np.full(len(places), 0.9))
    assert with_hidden_notes(bass, notes, audio) == (bass, [])  # the note model heard it by itself
    guitars = [(float(at), at + 0.5, 43, 0.6) for at in range(40)]
    monkeypatch.setattr(deep_bass, "_chances", lambda places, _signs: np.array([0.9 if place[0] < 10 else 0.1 for place in places]))
    assert with_hidden_notes(guitars, guitars, audio) == (guitars, [])  # a few doubtful places say nothing about a song
    assert with_hidden_notes([], [], audio) == ([], [])


def test_a_long_recording_is_looked_at_in_pieces(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(deep_bass, "_LOOK_SECONDS", 10.0)
    sizes: list[int] = []

    def chances(places, _signs):
        sizes.append(len(places))
        return np.array([0.9 if place[2] == 31 else 0.1 for place in places])

    monkeypatch.setattr(deep_bass, "_chances", chances)
    guitars = [(float(at), at + 0.5, 43, 0.6) for at in range(41)]
    line, _removed = with_hidden_notes(guitars, guitars, np.zeros(45 * RATE, np.float32))
    assert len(sizes) > 1 and max(sizes) < sum(sizes) / 2
    assert [(note[0], note[2]) for note in line] == [(float(at), 31) for at in range(41)]


@pytest.mark.parametrize("above", [(), (0, 7, 12), (12, 19, 24)])
def test_a_plain_bass_line_is_not_lowered(above: tuple[int, ...]) -> None:
    line = [midi + 19 for midi in DEEP]
    audio = riff(line, *above)
    notes, before = heard_line(audio)
    assert share_right(with_hidden_notes(before, notes, audio)[0], line) >= share_right(before, line)


def test_nothing_low_needs_no_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(deep_bass, "_model", lambda: pytest.fail("not needed"))
    line = [(0.0, 1.0, 45, 0.5)]
    assert with_deep_notes(line, [(0.0, 1.0, 57, 0.5)], np.zeros(RATE, np.float32)) == (line, [])


def test_the_model_matches_the_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    saved = json.loads(deep_bass._MODEL_PATH.read_text(encoding="utf-8"))
    assert saved["version"] == deep_bass.DEEP_BASS_VERSION and deep_bass._MODEL_PATH.stat().st_size < 500_000
    other = tmp_path / "old.json"
    other.write_text(json.dumps({**saved, "features": [1, 2]}))
    monkeypatch.setattr(deep_bass, "_MODEL_PATH", other)
    deep_bass._model.cache_clear()
    with pytest.raises(RuntimeError, match="does not match"):
        deep_bass._model()
    deep_bass._model.cache_clear()
