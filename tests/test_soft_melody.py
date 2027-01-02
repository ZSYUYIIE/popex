"""The tune is chosen among the notes that are played, soft ones too (Cycle 193)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from app import melody_line, note_model
from app.faint_notes import SOFT_WARNING, SoftNotes
from app.melody_line import first_tune_signs, second_tune_signs, signs_along
from app.note_model import MIX_MELODY_MIN_MIDI, melody_candidates, split_mix_lines
from app.note_tones import note_tones
from test_melody_line import played, shares, song


def test_what_the_same_pitch_and_the_neighbours_say() -> None:
    #            the tune           an echo above        the same pitch later
    notes = [(0.0, 0.5, 67, 0.6), (0.5, 1.0, 69, 0.6), (0.5, 1.0, 81, 0.3), (9.0, 9.5, 69, 0.6)]
    along = signs_along(notes, [0, 1, 2, 3], np.array([0.9, 0.8, 0.1, 0.7]))
    assert along.shape == (4, melody_line.ALONG_COUNT)
    second = along[1]
    assert second[0] == pytest.approx(0.7) and second[2] == 1  # the same pitch elsewhere
    assert second[3] == pytest.approx(0.9)  # what ends where it begins, a step away
    assert second[7] == pytest.approx(0.1) and second[8] == 0  # what sounds above and below it
    assert list(along[0][:3]) == [-1, -1, 0] and along[0][4] == pytest.approx(0.8)
    assert second[12] == pytest.approx((0.1 + 0.7) / 2)  # its octaves count here


def test_signs_say_how_likely_a_note_is_played_and_whether_it_is_soft() -> None:
    notes, struck, _tune = song()
    tones = note_tones(played(notes, struck), notes)
    candidates = melody_candidates(notes)
    chances = np.linspace(0, 1, len(notes))
    signs = first_tune_signs(notes, candidates, struck, tones, MIX_MELODY_MIN_MIDI, chances, len(notes) - 3)
    assert signs.shape[1] == melody_line.TUNE_COUNTS[0]
    assert np.allclose(signs[:, -2], chances[candidates]) and signs[:, -1].sum() == sum(index >= len(notes) - 3 for index in candidates)
    again = second_tune_signs(notes, candidates, tones, signs, np.full(len(candidates), 0.5))
    assert again.shape[1] == melody_line.TUNE_COUNTS[1] and np.isfinite(again).all()


def _with_soft_ends(chance: float) -> tuple[list, dict, np.ndarray, SoftNotes, list]:
    """The song, with every eighth note of the tune heard only softly."""
    notes, struck, tune = song()
    tones = note_tones(played(notes, struck), notes)
    soft_places = {place for index, place in enumerate(tune) if index % 8 == 7}
    is_soft = np.array([(note[0], note[2]) in soft_places for note in notes])
    soft = [note for note, faint in zip(notes, is_soft) if faint]
    sure = [note for note, faint in zip(notes, is_soft) if not faint]
    return sure, struck, tones[~is_soft], SoftNotes(soft, np.full(len(soft), chance), tones[is_soft]), tune


def test_soft_notes_can_join_the_tune() -> None:
    sure, struck, tones, soft, tune = _with_soft_ends(0.8)
    without = split_mix_lines(sure, struck=struck, tones=tones)
    lines = split_mix_lines(sure, struck=struck, tones=tones, soft=soft)
    assert shares(lines["mix_melody"], tune)[1] > shares(without["mix_melody"], tune)[1]
    joined = {(note[0], note[2]) for note in lines["mix_melody"]} & {(note[0], note[2]) for note in soft.notes}
    assert len(joined) >= len(soft.notes) / 2
    # The other lines are made of the sure notes only.
    assert not {(note[0], note[2]) for line in ("mix_bass", "mix_chords") for note in lines[line]} & {(n[0], n[2]) for n in soft.notes}


def test_a_soft_note_is_written_once_and_marked(monkeypatch: pytest.MonkeyPatch) -> None:
    sure, struck, tones, soft, _tune = _with_soft_ends(0.8)
    lines = split_mix_lines(sure, struck=struck, tones=tones, played={}, soft=soft)
    in_tune = {(note[0], note[2]): None for note in lines["mix_melody"]}
    monkeypatch.setattr(note_model, "_full_mix_notes", lambda path, cents=0.0: (sure, struck, {}, lines, in_tune, soft, 30.0))
    melody, _bass, chords = note_model.transcribe_mix_lines(Path("mix.wav"))
    marked = [event for event in melody["events"] if SOFT_WARNING in event["warnings"]]
    assert marked and melody["diagnostics"]["model"]["faintNotes"] == len(marked)
    in_chords = [event for event in chords["events"] if SOFT_WARNING in event["warnings"]]
    assert len(marked) + len(in_chords) == len(soft.notes)
    places = [(round(event["startSeconds"], 3), event["midiNote"]) for event in marked + in_chords]
    assert len(set(places)) == len(places)


def test_an_unlikely_soft_note_is_in_no_line_unless_it_is_the_tune(monkeypatch: pytest.MonkeyPatch) -> None:
    sure, struck, tones, soft, _tune = _with_soft_ends(0.3)
    lines = split_mix_lines(sure, struck=struck, tones=tones, played={}, soft=soft)
    in_tune = {(note[0], note[2]): None for note in lines["mix_melody"]}
    monkeypatch.setattr(note_model, "_full_mix_notes", lambda path, cents=0.0: (sure, struck, {}, lines, in_tune, soft, 30.0))
    _melody, _bass, chords = note_model.transcribe_mix_lines(Path("mix.wav"))
    assert not any(SOFT_WARNING in event["warnings"] for event in chords["events"])
