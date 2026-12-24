"""Soft notes of the accompaniment are heard and judged (Cycle 183)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from app import faint_notes, note_model, score_api
from app.audio_chords_pipeline import _chord_notes
from app.faint_notes import SOFT_WARNING, among, not_heard_before, played_ones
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
    return played_ones(heard["faint"], given, heard["struck"], heard["activations"], heard["times"], heard["audio"])


def test_what_is_added_is_mostly_played(heard: dict) -> None:
    added = judged(heard)
    assert len(added) < len(heard["faint"])  # most of what is heard this faintly is not played
    played = {(round(0.5 + beat, 1), midi) for beat in range(16) for midi in CHORDS[beat // 4]}
    right = [any(abs(start - at) < 0.08 and midi == pitch for at, pitch in played) for start, _end, midi, _strength in added]
    assert not added or np.mean(right) >= 0.5


def test_too_few_notes_to_compare(heard: dict) -> None:
    assert judged(heard, heard["notes"][:10]) == []
    assert played_ones([], heard["notes"], heard["struck"], heard["activations"], heard["times"], heard["audio"]) == []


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
    monkeypatch.setattr(note_model, "_full_mix_notes", lambda path, cents=0.0: (notes, {}, {}, None, lines["mix_bass"], faint, 13.0))
    melody, bass, chords = note_model.transcribe_mix_lines(Path("mix.wav"))
    assert [event["midiNote"] for event in chords["events"]].count(60) == 12
    assert not any(event["midiNote"] == 60 for result in (melody, bass) for event in result["events"])
    assert chords["diagnostics"]["model"]["faintNotes"] == 12 and melody["diagnostics"]["model"]["faintNotes"] == 0
    soft = [event for event in chords["events"] if event["midiNote"] == 60]
    assert all(event["warnings"] == [SOFT_WARNING] for event in soft)
    assert len(_chord_notes({"pitchedNoteEvents": chords["events"]})) == len(chords["events"]) - 12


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


def test_the_model_matches_the_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    saved = json.loads(faint_notes._MODEL_PATH.read_text())
    assert saved["version"] == faint_notes.FAINT_NOTES_VERSION and saved["features"] == faint_notes.FEATURE_COUNT
    other = tmp_path / "old.json"
    other.write_text(json.dumps({**saved, "features": 3}))
    monkeypatch.setattr(faint_notes, "_MODEL_PATH", other)
    faint_notes._model.cache_clear()
    with pytest.raises(RuntimeError, match="does not match"):
        faint_notes._model()
    faint_notes._model.cache_clear()
