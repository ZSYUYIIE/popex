"""Overtones and echoes of a full mix are told from played notes (Cycle 122)."""

from __future__ import annotations

import json

import numpy as np
import pytest
import soundfile as sf

from app import note_model, struck_notes
from app.faint_notes import SoftNotes
from app.note_model import ECHO_WARNING, transcribe_mix_lines
from app.score_api import load_raw_transcription
from app.score_pipeline import score_outdated_reason
from app.struck_notes import FEATURE_COUNT, MIN_NOTES, STRUCK_NOTES_VERSION, echo_signs, struck_chances
from app.transcription_events import write_raw_transcription
from test_frontend_score import SUMMARY, _run_node
from test_harmony_api import create_job, make_settings, raw_payload
from test_score_corrections import build, client_for, notes_of, saved

SR = note_model.SAMPLE_RATE
NOTHING_SOFT = SoftNotes([], np.zeros(0), None)


def activations(frames: int = 400) -> tuple[dict[str, np.ndarray], np.ndarray]:
    return {"note": np.full((frames, 88), 0.1), "onset": np.full((frames, 88), 0.05)}, np.arange(frames) * 256 / SR


# -- the signs -------------------------------------------------------------------


def test_a_note_knows_what_it_may_be_an_echo_of() -> None:
    notes = [(0.0, 2.0, 40, 0.8), (0.0, 1.0, 52, 0.4), (1.02, 1.5, 52, 0.4), (3.0, 3.5, 70, 0.6)]
    struck = {(note[0], note[2]): 0.9 for note in notes}
    heard, times = activations()
    rows = echo_signs(notes, struck, heard, times)
    assert rows.shape == (4, FEATURE_COUNT) and np.isfinite(rows).all()
    octave_below = 17
    assert rows[1, octave_below] == pytest.approx(2.0)  # twice as loud, struck together
    assert rows[2, octave_below] == pytest.approx(2.0)  # still sounding
    assert rows[0, octave_below] == rows[3, octave_below] == 0.0
    since_the_same_pitch = 6
    assert rows[2, since_the_same_pitch] == pytest.approx(0.02) and rows[1, since_the_same_pitch] == 2.0


def test_the_lowest_and_highest_keys_and_the_edges_of_the_recording_are_described() -> None:
    notes = [(0.0, 0.2, 21, 0.5), (0.0, 0.2, 108, 0.5), (4.6, 4.7, 60, 0.5), (90.0, 91.0, 60, 0.5)]
    heard, times = activations()
    assert np.isfinite(echo_signs(notes, {}, heard, times)).all()


def test_a_handful_of_notes_is_not_judged() -> None:
    heard, times = activations()
    assert struck_chances([(0.0, 1.0, 60, 0.5)] * (MIN_NOTES - 1), {}, heard, times) == {}


def test_the_shipped_model_is_plain_bounded_numbers() -> None:
    saved_model = json.loads(struck_notes._MODEL_PATH.read_text(encoding="utf-8"))
    assert saved_model["version"] == STRUCK_NOTES_VERSION and saved_model["features"] == FEATURE_COUNT
    assert struck_notes._MODEL_PATH.stat().st_size < 1_000_000
    heard, times = activations()
    notes = [(index * 0.1, index * 0.1 + 0.3, 48 + index % 30, 0.5) for index in range(40)]
    for sound in struck_notes.SOUNDS:
        chances = struck_chances(notes, {}, heard, times, sound=sound)
        assert len(chances) == 40 and all(0 < chance < 1 for chance in chances.values())


# -- the chords line -------------------------------------------------------------


def lines(tmp_path, monkeypatch, notes, chances):
    monkeypatch.setattr(note_model, "_full_mix_notes", lambda path, cents=0.0: (list(notes), {}, dict(chances), None, note_model.split_mix_lines(notes)["mix_bass"], NOTHING_SOFT, 10.0))
    return {item["sourceKind"]: item["events"] for item in transcribe_mix_lines(tmp_path / "mix.wav")}


def test_a_chord_note_heard_again_while_it_sounds_goes_on(tmp_path, monkeypatch) -> None:
    # E3 to B3 lies between the bass and the melody.
    notes = [(0.0, 1.0, 54, 0.5), (1.05, 2.0, 54, 0.4), (2.05, 3.0, 54, 0.5), (5.0, 6.0, 54, 0.5)]
    chances = {(0.0, 54): 0.9, (1.05, 54): 0.1, (2.05, 54): 0.8, (5.0, 54): 0.2}
    events = lines(tmp_path, monkeypatch, notes, chances)["mix_chords"]
    assert [(event["startSeconds"], event["endSeconds"]) for event in events] == [(0.0, 2.0), (2.05, 3.0), (5.0, 6.0)]
    # The last one has nothing to belong to, so it stays, marked.
    assert [ECHO_WARNING in event["warnings"] for event in events] == [False, False, True]


def test_the_melody_and_the_bass_are_never_marked(tmp_path, monkeypatch) -> None:
    notes = [(0.0, 1.0, 40, 0.5), (0.0, 1.0, 76, 0.5)]
    heard = lines(tmp_path, monkeypatch, notes, {(0.0, 40): 0.01, (0.0, 76): 0.01})
    assert len(heard["mix_bass"]) == len(heard["mix_melody"]) == 1
    assert not any(ECHO_WARNING in event["warnings"] for events in heard.values() for event in events)


def test_when_there_is_no_room_for_all_an_echo_goes_first(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(note_model, "_MAX_NOTES_PER_SOURCE", 2)
    notes = [(0.0, 1.0, 54, 0.9), (2.0, 3.0, 54, 0.5), (4.0, 5.0, 54, 0.4)]
    events = lines(tmp_path, monkeypatch, notes, {(0.0, 54): 0.1, (2.0, 54): 0.9, (4.0, 54): 0.9})["mix_chords"]
    assert [event["startSeconds"] for event in events] == [2.0, 4.0]


def band(seconds: float = 24.0, others: float = 1.0) -> tuple[np.ndarray, list[tuple[float, int]]]:
    """Held piano chords over a loud bass and steady noise drums; returns the sound and the chords played.

    With ``others`` near nothing it is the chords' own stem with faint remains of the rest.
    """
    pick = np.random.default_rng(5)
    sound, played = np.zeros(int((seconds + 2) * SR)), []

    def add(start: float, piece: np.ndarray) -> None:
        at = int(start * SR)
        sound[at : at + len(piece)] += piece[: len(sound) - at]

    def tone(midi: int, length: float, level: float, overtones: int, fade: float) -> np.ndarray:
        time = np.arange(int(length * SR)) / SR
        frequency = 440 * 2 ** ((midi - 69) / 12)
        wave = sum(np.sin(2 * np.pi * frequency * k * time) / k for k in range(1, overtones + 1))
        return level * wave * np.exp(-fade * time) * np.minimum(1, time / 0.005) * np.minimum(1, (length - time) / 0.02)

    for bar, root in enumerate([0, 9, 5, 7] * int(seconds // 8)):
        start = bar * 2.0
        third = 3 if root == 9 else 4
        for midi in (60 + root % 12, 60 + (root + third) % 12, 60 + (root + 7) % 12):
            add(start, tone(midi, 1.95, 0.10, 5, 0.6))
            played.append((start, midi))
        for half in range(2):
            add(start + half, tone(36 + root, 0.95, 0.3 * others, 6, 0.8))
        for beat in range(4):
            noise = pick.standard_normal(int(0.08 * SR)) * np.exp(-np.linspace(0, 6, int(0.08 * SR)))
            add(start + beat * 0.5, 0.25 * others * noise)
    return (0.8 * sound / np.abs(sound).max()).astype("float32"), played


def test_held_chords_over_bass_and_drums_are_written_mostly_as_played(tmp_path) -> None:
    pytest.importorskip("onnxruntime")
    sound, played = band()
    sf.write(tmp_path / "band.wav", sound, SR)
    events = [event for item in transcribe_mix_lines(tmp_path / "band.wav") for event in item["events"]]
    chords = [event for event in events if event["sourceKind"] == "mix_chords"]
    check(chords, played)


def test_an_accompaniment_stem_is_judged_too(tmp_path) -> None:
    pytest.importorskip("onnxruntime")
    sound, played = band(others=0.1)
    sf.write(tmp_path / "other.wav", sound, SR)
    result = note_model.transcribe_notes(tmp_path / "other.wav", source_kind="other")
    check(result["events"], played)
    assert any("probably overtones or echoes" in text for text in result["warnings"])
    bass = note_model.transcribe_notes(tmp_path / "other.wav", source_kind="bass")
    assert not any(ECHO_WARNING in event["warnings"] for event in bass["events"])


def check(chords: list[dict], played: list[tuple[float, int]]) -> None:
    """What is kept is truer than what was heard, and hardly any played note is marked."""
    def right(event: dict) -> bool:
        return any(abs(event["startSeconds"] - at) < 0.1 and event["midiNote"] == midi for at, midi in played)

    kept = [event for event in chords if ECHO_WARNING not in event["warnings"]]
    left_out = [event for event in chords if ECHO_WARNING in event["warnings"]]
    assert kept and left_out
    assert sum(map(right, kept)) / len(kept) > sum(map(right, chords)) / len(chords)
    assert sum(map(right, left_out)) <= 0.2 * len(left_out)


# -- the score -------------------------------------------------------------------


def test_the_score_leaves_echoes_out_and_the_transcription_keeps_them(tmp_path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    payload = raw_payload()
    marked = payload["pitchedNoteEvents"][-1]
    marked["warnings"] = [ECHO_WARNING]
    write_raw_transcription(job_id, settings, payload)
    with client_for(settings) as client:
        build(client, job_id)
        details = saved(client, job_id)
    assert marked["id"] not in {note["id"] for note in notes_of(details)}
    assert len(notes_of(details)) == len(payload["pitchedNoteEvents"]) - 1
    assert marked["id"] in {event["id"] for event in load_raw_transcription(job_id, settings)["pitchedNoteEvents"]}
    assert any(text.startswith("1 sound in the accompaniment is probably an overtone or an echo") for text in details["warnings"])


def test_older_scores_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-v53", "score_note_count": 40, "percussion_event_count": 0,
        "transcription_version": "stem-notes-onset-v11", "separation_status": "not_started",
    }
    assert score_outdated_reason(record) == "echo-notes"
    assert score_outdated_reason({**record, "transcription_version": "stem-notes-onset-v12"}) != "echo-notes"
    # The accompaniment stem followed one version later.
    from_stems = {**record, "separation_status": "completed", "transcription_version": "stem-notes-onset-v12"}
    assert score_outdated_reason(from_stems) == "echo-notes"
    assert score_outdated_reason({**from_stems, "transcription_version": "stem-notes-onset-v28"}) is None
    stale = _run_node(
        f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"echo-notes"}}}})}}));
"""
    )["html"]
    assert "overtones and echoes were written as chord notes" in stale

