"""Transcribed notes settle thirds and minor sevenths the sound leaves open (Cycle 91)."""

from __future__ import annotations

import numpy as np
import pytest

from app import audio_chords_pipeline
from app.audio_chords import _note_profile, _notes_hold_minor_seventh, recognize_chords
from app.audio_chords_pipeline import _chord_notes
from app.faint_notes import SOFT_WARNING
from app.note_model import PLAYED_CHANCE
from test_audio_chords import BEAT, bar_symbols, drums
from test_seventh_chords import QUALITIES, split, stems


def heard(bars: list[str], *, meter: int = 4, kind: str = "other", seventh: float = 0.7) -> list[tuple]:
    """The notes of one chord per bar, struck on every beat, with a bass on the root."""
    notes = []
    for bar, symbol in enumerate(bars):
        root, quality = split(symbol)
        for beat in range(meter):
            start = (bar * meter + beat) * BEAT
            for step in QUALITIES[quality]:
                notes.append((start, start + 0.9 * BEAT, 60 + (root + step) % 12, seventh if step >= 10 else 0.7, kind))
            notes.append((start, start + 0.9 * BEAT, 36 + root, 0.8, "bass" if kind == "other" else "mix_bass"))
    return notes


def test_a_chord_outside_the_key_keeps_its_own_third():
    # Where the third is too faint to hear, a borrowed minor chord reads as major; the notes know better.
    bars = ["G", "G", "Cm", "Cm", "D", "D", "G", "G"]
    beats = [index * BEAT for index in range(len(bars) * 4 + 1)]
    fifths = [symbol[0] + "5" for symbol in bars]
    QUALITIES["5"] = (0, 7)
    try:
        accompaniment, bass, _beats = stems(fifths)
    finally:
        del QUALITIES["5"]
    mix = accompaniment + bass + 0.3 * drums(len(accompaniment) / 22050)
    alone = bar_symbols(recognize_chords(beats, meter=4, mix=mix))
    assert alone[2:4] != ["Cm", "Cm"]
    assert bar_symbols(recognize_chords(beats, meter=4, mix=mix, notes=heard(bars, kind="mix_chords"))) == bars


def test_minor_sevenths_are_named_from_the_notes_of_a_full_mix():
    bars = ["C", "C", "Am7", "Am7", "Dm7", "Dm7", "G7", "G7", "C", "C"]
    accompaniment, bass, beats = stems(bars)
    mix = accompaniment + bass
    assert bar_symbols(recognize_chords(beats, meter=4, mix=mix)) == ["C", "C", "Am", "Am", "Dm", "Dm", "G", "G", "C", "C"]
    assert bar_symbols(recognize_chords(beats, meter=4, mix=mix, notes=heard(bars, kind="mix_chords"))) == bars


@pytest.mark.parametrize("line", ["vocals", "mix_melody", "full_mix"])
def test_a_melody_on_the_seventh_names_no_seventh(line: str):
    bars = ["G", "G", "C", "C", "G", "G", "C", "C"]
    accompaniment, bass, beats = stems(bars)
    sung = [(bar * 4 * BEAT, (bar + 1) * 4 * BEAT, 77, 0.9, line) for bar in (0, 1, 4, 5)]  # F over G
    result = recognize_chords(beats, meter=4, mix=accompaniment + bass, notes=[*heard(bars), *sung])
    assert bar_symbols(result) == bars


def test_a_seventh_must_be_held_and_stand_out():
    profile = np.zeros(12)
    profile[[7, 11, 2, 5]] = 4.0, 3.0, 3.5, 1.5  # G B D and F
    assert _notes_hold_minor_seventh(profile, 7, "maj")
    assert not _notes_hold_minor_seventh(np.where(np.arange(12) == 5, 1.0, profile), 7, "maj")  # too little of it
    crowded = profile.copy()
    crowded[9] = 1.2  # an added A as strong as the seventh says something else
    assert not _notes_hold_minor_seventh(crowded, 7, "maj")
    assert not _notes_hold_minor_seventh(np.zeros(12), 7, "maj")


def test_the_note_profile_shares_notes_among_beats_and_skips_overtones():
    edges = [(0.0, 0.5), (0.5, 1.0), (1.0, 1.5)]
    notes = [
        (0.25, 1.0, 60, 0.8, "other"),
        (0.26, 1.0, 79, 0.4, "other"),  # the third harmonic of that C
        (1.0, 1.5, 40, 1.0, "bass"),
        (1.0, 1.5, 74, 1.0, "vocals"),
        (2.0, 3.0, 65, 1.0, "other"),  # after the last beat
    ]
    profile = _note_profile(notes, edges, melody=0.2)
    assert profile[:, 0].tolist() == pytest.approx([0.4, 0.8, 0.0])
    assert profile[2, 4] == pytest.approx(1.0) and profile[2, 2] == pytest.approx(0.2)
    assert profile[:, 7].sum() == 0 and profile[:, 5].sum() == 0


def test_only_usable_notes_reach_the_chords():
    good = {"startSeconds": 1.0, "endSeconds": 1.5, "midiNote": 60, "confidence": 0.7, "sourceKind": "other"}
    bad = [{**good, "endSeconds": 1.0}, {**good, "midiNote": None}, {**good, "confidence": True}, {**good, "sourceKind": 3}, "x"]
    assert _chord_notes({"pitchedNoteEvents": [good, *bad]}) == [(1.0, 1.5, 60, 0.7, "other")]
    assert _chord_notes({}) == []


def test_a_note_counts_as_much_as_it_is_likely_to_have_been_played() -> None:
    def event(midi: int, chance: object, *warnings: str) -> dict:
        return {
            "sourceKind": "mix_chords", "startSeconds": 0.0, "endSeconds": 1.0, "midiNote": midi, "confidence": 0.4,
            "rawFeatureSummary": {} if chance is None else {PLAYED_CHANCE: chance}, "warnings": list(warnings),
        }

    events = [event(60, 0.9), event(61, 0.05), event(64, None), event(67, 0.7, SOFT_WARNING), event(70, None, SOFT_WARNING), event(72, True), event(74, float("nan"))]
    counted = {note[2]: note[3] for note in _chord_notes({"pitchedNoteEvents": events})}
    # Without a chance the confidence counts, and a soft note does not.
    assert counted == {60: 0.9, 61: 0.05, 64: 0.4, 67: 0.7, 72: 0.4, 74: 0.4}


def test_the_harmony_step_passes_the_notes_on(tmp_path, monkeypatch):
    from test_audio_chords_pipeline import publish, raw_payload, write_analysis_audio
    from test_harmony_api import create_job, make_settings

    seen = {}
    real = audio_chords_pipeline.recognize_chords
    monkeypatch.setattr(
        audio_chords_pipeline, "recognize_chords", lambda beats, **options: (seen.update(options), real(beats, **options))[1]
    )
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    assert publish(settings, job_id) is not None
    assert seen["notes"] == _chord_notes(raw_payload())
