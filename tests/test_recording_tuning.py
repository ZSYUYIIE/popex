"""A recording that is not at A = 440 Hz is heard on its own semitones (Cycle 167)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from app import transcription_pipeline
from app.audio_chords import recognize_chords
from app.note_model import transcribe_mix_lines, transcribe_notes
from app.recording_tuning import LEAST_CENTS, at_standard_pitch, measure_tuning, pace, recording_tuning, tuning_note
from app.review_notes import to_act_on
from app.score_audio import SAMPLE_RATE, score_audio_file
from test_frontend_score import _run_node
from test_harmony_api import make_settings
from test_score_audio import note, pitch, score
from test_score_corrections import EDIT_DETAIL, EDIT_JOB, build, client_for, saved
from test_score_percussion import create_drum_job

SR = 22050
CHORDS = [(60, 64, 67), (57, 60, 64), (53, 57, 60), (55, 59, 62)] * 3


def band(cents: float, *, chords=CHORDS, seconds: float = 1.0) -> np.ndarray:
    """Chords and a bass on sines with overtones, all ``cents`` beside standard tuning."""
    time = np.arange(int(seconds * SR)) / SR
    song = []
    for chord in chords:
        sound = np.zeros_like(time)
        for midi in (*chord, chord[0] - 24):
            frequency = 440 * 2 ** ((midi - 69 + cents / 100) / 12)
            sound += sum(0.5**k * np.sin(2 * np.pi * frequency * (k + 1) * time) for k in range(4))
        song.append(sound * np.exp(-1.5 * time) * np.minimum(1, time / 0.01) * np.minimum(1, (seconds - time) / 0.03))
    return 0.12 * np.concatenate(song).astype(np.float32)


@pytest.mark.parametrize("cents", [-48, -35, -12, 0, 9, 25, 48])
def test_the_tuning_is_measured(cents: float) -> None:
    assert measure_tuning(band(cents)) == pytest.approx(cents, abs=3)


def test_drums_and_silence_have_no_tuning() -> None:
    noise = np.random.default_rng(1).standard_normal(10 * SR).astype(np.float32)
    assert measure_tuning(0.1 * noise) == 0.0
    assert measure_tuning(np.zeros(5 * SR, np.float32)) == 0.0 and measure_tuning(np.zeros(10, np.float32)) == 0.0


def test_a_file_near_standard_tuning_or_without_sound_is_left_alone(tmp_path: Path) -> None:
    for name, cents in (("near", LEAST_CENTS / 2), ("far", 30.0)):
        sf.write(tmp_path / f"{name}.wav", np.stack([band(cents)] * 2, axis=1), SR)
    assert recording_tuning(tmp_path / "near.wav") == 0.0
    assert recording_tuning(tmp_path / "far.wav") == pytest.approx(30, abs=3)
    (tmp_path / "broken.wav").write_bytes(b"no audio")
    assert recording_tuning(tmp_path / "broken.wav") == recording_tuning(tmp_path / "missing.wav") == 0.0


def test_at_standard_pitch_only_the_speed_changes() -> None:
    sharp = band(40.0)
    moved = at_standard_pitch(sharp, SR, SR, 40.0)
    assert measure_tuning(moved) == pytest.approx(0, abs=3)
    assert len(moved) / SR * pace(40.0) == pytest.approx(len(sharp) / SR, abs=0.01)
    assert at_standard_pitch(sharp, SR, SR, 0.0) is sharp


@pytest.mark.parametrize("cents", [35.0, -45.0])
def test_notes_are_heard_at_their_time_whatever_the_tuning(tmp_path: Path, cents: float) -> None:
    def heard(offset: float, told: float) -> list[tuple[float, int]]:
        path = tmp_path / f"{offset}.wav"
        sf.write(path, band(offset), SR, subtype="FLOAT")
        return sorted((event["startSeconds"], event["midiNote"]) for event in transcribe_notes(path, source_kind="other", cents=told)["events"])

    plain, moved = heard(0.0, 0.0), heard(cents, cents)
    wanted = {(second, midi) for second, chord in enumerate(CHORDS) for midi in chord}
    for events in (plain, moved):
        found = {(second, midi) for second, midi in wanted if any(abs(at - second) < 0.06 and pitch == midi for at, pitch in events)}
        assert len(found) >= 0.9 * len(wanted)


def test_the_lines_of_a_mix_end_with_the_recording(tmp_path: Path) -> None:
    sf.write(tmp_path / "mix.wav", band(-45.0), SR, subtype="FLOAT")
    lines = transcribe_mix_lines(tmp_path / "mix.wav", cents=-45.0)
    ends = [event["endSeconds"] for line in lines for event in line["events"]]
    assert ends and max(ends) <= len(CHORDS) + 0.01 and max(ends) > len(CHORDS) - 1
    assert all(line["diagnostics"]["model"]["tuningCents"] == -45.0 for line in lines)


def test_chords_get_the_names_of_the_notes() -> None:
    beats = [index * 0.5 for index in range(2 * len(CHORDS) + 1)]
    for cents in (0.0, 47.0, -47.0):
        names = [segment["symbol"] for segment in recognize_chords(beats, meter=4, mix=band(cents), cents=cents)["segments"]]
        assert names[:4] == ["C", "Am", "F", "G"]


def test_the_whole_recording_says_how_its_stems_are_tuned(tmp_path: Path, monkeypatch) -> None:
    asked = []
    monkeypatch.setattr(transcription_pipeline, "transcribe_notes", lambda path, *, source_kind, cents: asked.append((source_kind, cents)))
    transcription_pipeline.transcribe_pitched_source(tmp_path / "bass.wav", source_kind="bass", cents=-20.0)
    assert asked == [("bass", -20.0)]


def test_the_written_notes_sound_in_the_tuning_of_the_recording(tmp_path: Path) -> None:
    document = score((0.0, 2.0, [note(69, 0, 4)], [], 4))
    assert pitch(sf.read(score_audio_file(document, tmp_path, "written"))[0], 0.1, 1.5) == pytest.approx(69, abs=0.03)
    sf.write(tmp_path / "analysis.wav", band(40.0), SR)
    sound, rate = sf.read(score_audio_file(document, tmp_path, "written"))
    assert rate == SAMPLE_RATE and pitch(sound, 0.1, 1.5) == pytest.approx(69.4, abs=0.05)


def test_a_musician_is_told_to_tune_to_the_recording(tmp_path: Path) -> None:
    assert tuning_note(0.0) is None and tuning_note(12.0) is None
    assert "about 35 cents higher" in tuning_note(35.2) and "about 20 cents lower" in tuning_note(-20.4)
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    folder = settings.exports_dir / job_id
    folder.mkdir(parents=True, exist_ok=True)
    sf.write(folder / "analysis.wav", band(35.0), SR)
    with client_for(settings) as client:
        build(client, job_id)
        warnings = saved(client, job_id)["warnings"]
    assert "cents higher than standard tuning" in warnings[0]


def test_the_review_puts_the_tuning_among_the_first_notes() -> None:
    notes = [*(f"Something about bar {number}." for number in range(6)), tuning_note(35.0)]
    detail = {**EDIT_DETAIL, "warnings": notes, "notesToActOn": to_act_on(notes)}
    html = _run_node(f"""
t.setDetail("edit", {json.dumps(detail)});console.log(JSON.stringify({{html:t.renderScore({json.dumps(EDIT_JOB)})}}));
""")["html"]
    assert 0 < html.index("35 cents higher") < html.index("Show 4 more")
