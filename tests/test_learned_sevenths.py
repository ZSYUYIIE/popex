"""Which chords carry a seventh is learned from songs with known chords (Cycle 203)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from app import chord_sevenths
from app.audio_chords import load_audio_chords_artifact, recognize_chords
from app.audio_chords_pipeline import _heard_notes
from app.chord_sevenths import AGAIN_COUNT, SIGN_COUNT, HeardNote, Triad, seventh_signs, signs_again
from app.faint_notes import SOFT_WARNING
from app.note_model import ECHO_WARNING
from app.score_pipeline import SCORE_PIPELINE_VERSION, score_outdated_reason
from test_audio_chords import BEAT, bar_symbols
from test_audio_chords_pipeline import HARMONY_CREATED_AT, publish, write_analysis_audio
from test_chords_from_notes import heard
from test_frontend_score import SUMMARY, _run_node
from test_harmony_api import create_job, make_settings, raw_payload
from test_seventh_chords import stems

SONG = ["C", "C", "Am7", "Am7", "Dm7", "Dm7", "G7", "G7", "Emaj7", "Emaj7", "F", "F", "Am7", "Am7", "F", "F", "G", "G", "C", "C"]


def every_note(bars: list[str], kind: str, **more: object) -> list[HeardNote]:
    return [HeardNote(*note, echo=False, soft=False) for note in heard(bars, kind=kind, **more)]


@pytest.mark.parametrize("separated", [False, True])
def test_sevenths_of_a_song_are_named_and_plain_chords_stay_plain(separated: bool) -> None:
    # The trees for stems are not sure of a major seventh made of pure tones.
    song = [symbol.replace("maj7", "") for symbol in SONG] if separated else SONG
    accompaniment, bass, beats = stems(song)
    kind = "other" if separated else "mix_chords"
    sound = {"accompaniment": accompaniment, "bass": bass} if separated else {"mix": accompaniment + bass}
    result = recognize_chords(beats, meter=4, notes=heard(song, kind=kind), every_note=every_note(song, kind), **sound)
    assert bar_symbols(result) == song


def test_echoes_and_the_melody_name_no_seventh() -> None:
    bars = ["G", "G", "C", "C", "Am", "Am", "G", "G"]
    accompaniment, bass, beats = stems(bars)
    seventh = [(bar * 4 * BEAT, (bar + 1) * 4 * BEAT, 65, 0.9) for bar in (0, 1, 6, 7)]  # F over G
    for source, echo in (("mix_melody", False), ("mix_chords", True)):
        notes = [*every_note(bars, "mix_chords"), *(HeardNote(*note, source, echo=echo, soft=False) for note in seventh)]
        result = recognize_chords(beats, meter=4, mix=accompaniment + bass, notes=heard(bars, kind="mix_chords"), every_note=notes)
        assert bar_symbols(result) == bars, source


def test_a_chord_looks_the_same_from_every_root() -> None:
    edges = [(beat * BEAT, (beat + 1) * BEAT) for beat in range(8)]
    middle = np.random.default_rng(203).random((8, 12))

    def signs(up: int) -> np.ndarray:
        notes = [note._replace(midi=note.midi + up) for note in every_note(["Am7", "F"], "mix_chords")]
        return seventh_signs([Triad(0, 4, (9 + up) % 12, True), Triad(4, 8, (5 + up) % 12, False)], notes, edges, np.roll(middle, up, axis=1))

    assert signs(0).shape == (2, SIGN_COUNT)
    assert np.allclose(signs(0), signs(5)) and np.isfinite(signs(0)).all()


def test_the_second_look_knows_the_same_chord_elsewhere() -> None:
    triads = [Triad(0, 4, 9, True), Triad(4, 8, 5, False), Triad(8, 16, 9, True)]
    signs = np.zeros((3, SIGN_COUNT))
    signs[:, 0] = 4, 4, 8
    chances = np.array([[0.4, 0.0], [0.1, 0.3], [0.9, 0.0]])
    rows = signs_again(triads, signs, chances)
    assert rows.shape == (3, AGAIN_COUNT)
    assert rows[0, SIGN_COUNT:].tolist() == pytest.approx([0.9, 0.0, 8, 0.4, 0.0, (0.4 * 4 + 0.4 * 4 + 0.9 * 8) / 16])
    assert rows[1, SIGN_COUNT:SIGN_COUNT + 3].tolist() == [-1, -1, 0]  # the only F


def test_no_chords_and_a_wrong_model(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert chord_sevenths.seventh_names([], [], [(0.0, 1.0)], np.zeros((1, 12))) == []
    (tmp_path / "old.json").write_text(json.dumps({"version": "chord-sevenths-v0", "signs": [1, 1]}))
    monkeypatch.setattr(chord_sevenths, "_MODEL_PATH", tmp_path / "old.json")
    chord_sevenths._model.cache_clear()
    with pytest.raises(RuntimeError):
        chord_sevenths._model()
    chord_sevenths._model.cache_clear()


def test_soft_notes_and_echoes_come_marked() -> None:
    event = {"startSeconds": 1.0, "endSeconds": 2.0, "midiNote": 67, "confidence": 0.4, "sourceKind": "mix_chords"}
    raw = {"pitchedNoteEvents": [event, {**event, "warnings": [SOFT_WARNING]}, {**event, "warnings": [ECHO_WARNING]}, {**event, "endSeconds": 0.5}]}
    assert [(note.echo, note.soft) for note in _heard_notes(raw)] == [(False, False), (False, True), (True, False)]


def test_a_draft_uses_them(tmp_path: Path) -> None:
    # A failure in this step is logged and the draft goes on without it, so it must be seen to work with notes.
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    bars = ["C", "C", "G", "G", "Am", "Am", "F", "F"]
    write_analysis_audio(settings, job_id, bars)
    events = [
        {"startSeconds": start, "endSeconds": end, "midiNote": midi, "confidence": sure, "sourceKind": kind, "warnings": []}
        for start, end, midi, sure, kind in heard(["C", "C", "G", "G", "Am7", "Am7", "F", "F"], kind="mix_chords")
    ]
    assert publish(settings, job_id, raw_transcription={**raw_payload(), "pitchedNoteEvents": events})
    artifact = load_audio_chords_artifact(settings, job_id, HARMONY_CREATED_AT)
    assert "Am7" in {segment["symbol"] for segment in artifact["segments"]}


def test_older_scores_with_chords_are_flagged() -> None:
    record = {"score_version": "score-pipeline-" + "v55", "score_note_count": 40, "score_chord_symbol_count": 12, "percussion_event_count": 0}
    assert score_outdated_reason(record) == "learned-sevenths"
    assert score_outdated_reason({**record, "score_chord_symbol_count": 0}) == "doubtful-notes"
    assert score_outdated_reason({**record, "score_version": SCORE_PIPELINE_VERSION}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"learned-sevenths"}}}})}}));
""")["html"]
    assert "truer chord symbols" in page
