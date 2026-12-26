"""Soft notes of the accompaniment are heard and judged (Cycle 183)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from app import faint_notes, note_model, score_api
from app.audio_chords_pipeline import _chord_notes
from app.faint_notes import SOFT_WARNING, SoftNotes, among, not_heard_before
from app.played_notes import SOFT_CHANCE, played_chances
from app.tonal_context import build_tonal_context

RATE = note_model.SAMPLE_RATE
CHORDS = ((48, 64, 67, 72), (45, 60, 64, 69), (41, 60, 65, 69), (43, 59, 62, 67))


def tone(midi: int, seconds: float, loud: float) -> np.ndarray:
    time = np.arange(int(seconds * RATE)) / RATE
    wave = sum(np.sin(2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * k * time) / k**1.6 for k in range(1, 7))
    return (loud * wave * np.minimum(1, time / 0.004) * np.exp(-2.2 * time)).astype(np.float32)


@pytest.fixture(scope="module")
def heard() -> dict[str, object]:
    """Sixteen chords, each with its third note played softly."""
    audio, soft = np.zeros(int(18 * RATE), np.float32), []
    for beat in range(16):
        for place, midi in enumerate(CHORDS[beat // 4]):
            at = int((0.5 + beat) * RATE)
            sound = tone(midi, 0.95, 0.018 if place == 2 else 0.12)
            audio[at : at + len(sound)] += sound
            if place == 2:
                soft.append((0.5 + beat, midi))
    activations, notes, struck = note_model.hear_chords(audio)
    faint = not_heard_before(note_model._decoded(activations, faint_notes.FAINT_SETTINGS, audio), notes)
    struck = {**struck, **note_model.struck_strengths(faint, activations)}
    times = note_model._frame_times(len(activations["onset"]))
    return {"notes": notes, "faint": faint, "struck": struck, "activations": activations, "times": times, "audio": audio, "soft": soft}


def judged(heard: dict, notes: list | None = None) -> list:
    given = heard["notes"] if notes is None else notes
    _sure, likely = played_chances(given, heard["faint"], heard["struck"], heard["activations"], heard["times"], heard["audio"])
    return [note for note, chance in zip(heard["faint"], likely) if chance >= SOFT_CHANCE]


def test_what_is_added_is_mostly_played(heard: dict) -> None:
    added = judged(heard)
    assert len(added) < len(heard["faint"])  # most of what is heard this faintly is not played
    played = {(round(0.5 + beat, 1), midi) for beat in range(16) for midi in CHORDS[beat // 4]}
    right = [any(abs(start - at) < 0.08 and midi == pitch for at, pitch in played) for start, _end, midi, _strength in added]
    assert not added or np.mean(right) >= 0.5


def test_too_few_notes_to_compare(heard: dict) -> None:
    assert judged(heard, heard["notes"][:10]) == []


def test_the_same_note_is_not_heard_twice() -> None:
    notes = [(1.0, 2.0, 60, 0.6)]
    assert not_heard_before([(1.05, 1.5, 60, 0.3), (1.5, 1.9, 60, 0.3), (1.0, 2.0, 64, 0.3)], notes) == [
        (1.5, 1.9, 60, 0.3), (1.0, 2.0, 64, 0.3),
    ]


def test_a_held_note_ends_where_it_is_struck_again() -> None:
    notes = [(1.0, 2.0, 60, 0.6), (1.0, 2.0, 64, 0.6)]
    assert among(notes, [(1.5, 1.9, 60, 0.3)]) == [(1.0, 1.5, 60, 0.6), (1.0, 2.0, 64, 0.6), (1.5, 1.9, 60, 0.3)]
    assert among(notes, []) == notes


def test_faint_notes_join_the_chords_and_no_other_line(monkeypatch: pytest.MonkeyPatch) -> None:
    notes = [(beat, beat + 0.9, midi, 0.6) for beat in range(12) for midi in (40, 64, 67, 79)]
    faint = [(float(beat), beat + 0.8, 60, 0.3) for beat in range(12)]
    lines = note_model.split_mix_lines(notes)
    monkeypatch.setattr(note_model, "_full_mix_notes", lambda path, cents=0.0: (notes, {}, {}, None, lines["mix_bass"], SoftNotes(faint, np.ones(len(faint)), None), 13.0))
    melody, bass, chords = note_model.transcribe_mix_lines(Path("mix.wav"))
    assert [event["midiNote"] for event in chords["events"]].count(60) == 12
    assert not any(event["midiNote"] == 60 for result in (melody, bass) for event in result["events"])
    assert chords["diagnostics"]["model"]["faintNotes"] == 12 and melody["diagnostics"]["model"]["faintNotes"] == 0
    soft = [event for event in chords["events"] if event["midiNote"] == 60]
    assert all(event["warnings"] == [SOFT_WARNING] for event in soft)
    # For the chord symbols a soft note counts as much as it is likely to have been played.
    counted = _chord_notes({"pitchedNoteEvents": chords["events"]})
    assert len(counted) == len(chords["events"]) and {note[3] for note in counted if note[2] == 60} == {1.0}


def test_beat_chords_and_key_are_told_without_them() -> None:
    def event(beat: int, midi: int, *warnings: str) -> dict:
        return {
            "id": f"{beat}{midi}", "sourceKind": "mix_chords", "startSeconds": beat / 2, "endSeconds": beat / 2 + 0.4, "midiNote": midi,
            "confidence": 0.5, "warnings": list(warnings),
        }

    plain = [event(beat, midi) for beat in range(16) for midi in (60, 62, 64, 65, 67, 69, 71)[beat % 7 :: 3]]
    soft = [event(beat, 66, SOFT_WARNING) for beat in range(16)]
    with_soft, without = {"pitchedNoteEvents": plain + soft}, {"pitchedNoteEvents": plain}
    assert _chord_notes(with_soft) == _chord_notes(without) and score_api._grid_notes(with_soft) == score_api._grid_notes(without)

    def key(events: list[dict]) -> dict:
        notes = [
            {**item, "sourceWarnings": item["warnings"], "quantizedBeat": float(item["startSeconds"] * 2), "quantizedDurationBeats": 1.0}
            for item in events
        ]
        bars = [
            {"index": bar, "chordSymbol": None, "notes": [note for note in notes if bar * 4 <= note["quantizedBeat"] < bar * 4 + 4]}
            for bar in range(4)
        ]
        return build_tonal_context(bars)

    assert key(plain + soft) == key(plain)


def test_a_note_struck_clearly_and_then_covered_is_heard_in_a_mix_only() -> None:
    frames, pitches = 172, 88
    activations = {"onset": np.zeros((frames, pitches), np.float32), "note": np.zeros((frames, pitches), np.float32), "contour": np.zeros((frames, 264), np.float32)}
    activations["onset"][40, 60 - note_model.MIDI_OFFSET] = 0.46
    activations["note"][40:80, 60 - note_model.MIDI_OFFSET] = 0.17
    silence = np.zeros(2 * RATE, np.float32)
    in_a_mix, in_a_stem = (note_model._decoded(activations, asked, silence) for asked in (faint_notes.FAINT_IN_A_MIX, faint_notes.FAINT_SETTINGS))
    assert [note[2] for note in in_a_mix] == [60] and in_a_stem == []


def test_each_sound_is_asked_as_its_judge_learned_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, heard: dict) -> None:
    import soundfile as sf

    asked, decode = [], note_model._decoded
    monkeypatch.setattr(note_model, "_decoded", lambda activations, settings, audio: asked.append(settings["frame"]) or decode(activations, settings, audio))
    monkeypatch.setattr(note_model, "_mix_cache", None)
    sf.write(tmp_path / "song.wav", heard["audio"], RATE)
    note_model.transcribe_mix_lines(tmp_path / "song.wav")
    of_the_mix = asked.copy()
    asked.clear()
    note_model.transcribe_notes(tmp_path / "song.wav", source_kind="other")
    assert of_the_mix[-1] == faint_notes.FAINT_IN_A_MIX["frame"] and faint_notes.FAINT_IN_A_MIX["frame"] not in asked
    assert faint_notes.FAINT_SETTINGS["frame"] in asked
