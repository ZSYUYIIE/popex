"""Work done faster, or with less memory, gives the same result (Cycles 171, 209 and 387)."""

from __future__ import annotations

from pathlib import Path

import librosa
import numpy as np
import pytest
import soundfile as sf

from app import analysis, audio_chords, bass_strikes, chosen_tempo, drum_voices, melody_line, mono_audio, note_model, percussion_transcription
from app.audio_chords import ANALYSIS_SAMPLE_RATE, _harmonic_and_percussive
from app.event_alignment import align_raw_events_to_timing
from test_recording_tuning import band


def beaten(seconds: float = 12.0, rate: int = ANALYSIS_SAMPLE_RATE) -> np.ndarray:
    """Chords with a short noise on every beat of 100 per minute."""
    song = band(0.0)[: int(seconds * rate)]
    noise = np.random.default_rng(2).standard_normal(1_500).astype(np.float32) * np.linspace(0.3, 0, 1_500, dtype=np.float32)
    for beat in range(int(seconds / 0.6) - 1):
        first = int((0.1 + beat * 0.6) * rate)
        song[first : first + 1_500] += noise
    return song


@pytest.mark.parametrize(("cores", "block"), [(1, 1024), (4, 100), (64, 7)])
def test_harmony_is_told_from_noise_as_before(monkeypatch, cores: int, block: int) -> None:
    monkeypatch.setattr(audio_chords, "_HPSS_BLOCK_FRAMES", block)
    monkeypatch.setattr("os.cpu_count", lambda: cores)
    song = beaten()
    for before, now in zip(librosa.effects.hpss(song, margin=3.0), _harmonic_and_percussive(song)):
        assert np.array_equal(before, now) and before.dtype == now.dtype


def test_a_recording_of_a_moment_is_told_apart_too() -> None:
    song = beaten()[:3_000]
    for before, now in zip(librosa.effects.hpss(song, margin=3.0), _harmonic_and_percussive(song)):
        assert np.array_equal(before, now)


def test_tempos_are_tried_on_one_reading_of_the_recording(tmp_path: Path, monkeypatch) -> None:
    path = tmp_path / "analysis.wav"
    sf.write(path, np.stack([beaten()] * 2, axis=1), ANALYSIS_SAMPLE_RATE, subtype="FLOAT")
    state = path.stat()
    read = []
    original = chosen_tempo._read_wav
    monkeypatch.setattr(chosen_tempo, "_read_wav", lambda file: read.append(file) or original(file))
    chosen_tempo._timing_at.cache_clear()
    chosen_tempo._envelope_of.cache_clear()
    found = {bpm: chosen_tempo._timing_at(str(path), state.st_mtime_ns, state.st_size, bpm) for bpm in (50.0, 100.0, 150.0)}
    assert len(read) == 1
    # The same as following the beat from the audio each time.
    audio, rate = original(path)
    mono = np.mean(audio, axis=1, dtype=np.float64)
    first = analysis._track_beat(analysis._onset_envelope(mono, rate), rate, bpm=100.0)
    beats = first["beatsSeconds"]
    again = analysis._track_beat(analysis._onset_envelope(mono, rate), rate, bpm=60.0 * (len(beats) - 1) / (beats[-1] - beats[0]))
    assert found[100.0] == again and found[100.0]["tempoBpm"] == pytest.approx(100, abs=3)
    # Nobody can change what the next tempo is tried on.
    with pytest.raises(ValueError):
        chosen_tempo._envelope_of(str(path), state.st_mtime_ns, state.st_size)[0][0] = 1.0


@pytest.mark.parametrize("block", [97, 4096])
def test_a_recording_read_in_stretches_is_heard_as_a_whole(monkeypatch, block: int) -> None:
    monkeypatch.setattr(analysis, "_BLOCK_FRAMES", block)
    song, rate = beaten().astype(np.float64), ANALYSIS_SAMPLE_RATE
    for n_fft, hop in ((2048, 512), (4096, 2048)):
        whole = np.abs(librosa.stft(song, n_fft=n_fft, hop_length=hop))
        # On a Mac the last digits depend on where a stretch begins in memory.
        assert np.allclose(np.concatenate(list(analysis._magnitudes(song, n_fft, hop)), axis=1), whole, rtol=1e-9, atol=1e-9)
    envelope = analysis._onset_envelope(song, rate)
    assert np.allclose(envelope, librosa.onset.onset_strength(y=song, sr=rate, hop_length=512), rtol=1e-9, atol=1e-9)
    assert analysis._likely_tempo(envelope, rate) == librosa.feature.tempo(onset_envelope=envelope, sr=rate)[0]
    assert analysis._tuning(song, rate) == librosa.estimate_tuning(y=song, sr=rate)


def test_silence_and_a_moment_can_be_read_in_stretches() -> None:
    assert analysis._tuning(np.zeros(5_000), 22_050) == 0.0
    short = beaten()[:700].astype(np.float64)
    assert analysis._onset_envelope(short, 22_050).shape == (2,)


def test_the_strongest_note_still_comes_first(monkeypatch) -> None:
    """Notes without a clear start, against a plain search for the strongest frame left each time."""
    chance = np.random.default_rng(5)
    level = chance.uniform(0, 0.25, (400, 88))
    for _ in range(60):
        start, pitch = chance.integers(0, 370), chance.integers(0, 88)
        level[start : start + chance.integers(5, 30), pitch] = np.round(chance.uniform(0.3, 1), 1)  # with ties
    silent = np.zeros_like(level)
    monkeypatch.setattr(note_model, "_infer_onsets", lambda onsets, frames: onsets)
    notes = note_model.activations_to_notes(
        {"note": level, "onset": silent}, onset_threshold=0.5, frame_threshold=0.3, min_note_frames=5, min_hz=None, max_hz=None
    )
    left, found = level.copy(), []
    while left.max() > 0.3:
        middle, pitch = np.unravel_index(np.argmax(left), left.shape)
        left[middle, pitch] = 0
        ends = []
        for step in (1, -1):
            at, below = middle + step, 0
            while (at < 399 if step > 0 else at > 0) and below < note_model._ENERGY_TOLERANCE:
                below = below + 1 if left[at, pitch] < 0.3 else 0
                left[at, max(0, pitch - 1) : pitch + 2] = 0
                at += step
            ends.append(at - step * (1 + below))
        if ends[0] - ends[1] > 5:
            found.append((ends[1], pitch + note_model.MIDI_OFFSET))
    times = note_model._frame_times(400)
    assert len(notes) > 30 and [(note[0], note[2]) for note in notes] == sorted((max(0.0, float(times[a])), b) for a, b in found)


def test_an_event_finds_the_nearest_beat_wherever_it_lies() -> None:
    beats = [round(0.3 + 0.5 * index, 6) for index in range(200)]
    events = [{"id": f"e{index}", "startSeconds": beat + shift} for index, (beat, shift) in enumerate(zip(beats, [0.0, 0.08, -0.08, 0.02] * 50))]
    timing = {"beatsSeconds": beats, "tempoBpm": 120.0, "tempoStable": True, "beatConfidence": 0.9}
    aligned = align_raw_events_to_timing(events, [], timing, max_subdivision=1)["candidates"]
    assert [(item["eventId"], item["beatIndex"]) for item in aligned] == [(f"e{index}", index) for index in range(200)]


def test_the_sound_of_the_chords_is_as_librosa_measures_it() -> None:
    song = beaten()
    for lowest, octaves, now in zip(("C2", "C1"), (5, 2), audio_chords._features(song, song)):
        before = librosa.feature.chroma_cqt(
            y=song, sr=ANALYSIS_SAMPLE_RATE, hop_length=2048, fmin=librosa.note_to_hz(lowest), n_octaves=octaves, bins_per_octave=36
        )
        assert np.array_equal(before, now)


def test_a_recording_read_in_pieces_is_the_same(tmp_path: Path, monkeypatch) -> None:
    path, rng = tmp_path / "analysis.wav", np.random.default_rng(5)
    sf.write(path, rng.uniform(-0.5, 0.5, (30_000, 2)), 22_050, subtype="PCM_16")
    whole = sf.read(path, dtype="float32")[0]
    monkeypatch.setattr(mono_audio, "READ_BLOCK", 7_001)
    assert np.array_equal(audio_chords.load_audio(path), whole.mean(axis=1))
    drums, rate, channels, seconds = percussion_transcription._read_mono(path)
    assert np.array_equal(drums, whole.mean(axis=1, dtype=np.float64).astype(np.float32))
    assert (rate, channels, seconds) == (22_050, 2, pytest.approx(30_000 / 22_050))


def test_the_level_of_a_recording_does_not_depend_on_the_pieces(monkeypatch) -> None:
    song = beaten()
    before = drum_voices.levelled(song, 44_100)
    monkeypatch.setattr(drum_voices, "_LEVEL_BLOCK", 9_973)
    assert np.allclose(before, drum_voices.levelled(song, 44_100), rtol=1e-6, atol=0)
    assert np.sqrt(np.mean(before.astype(float) ** 2)) == pytest.approx(drum_voices._LOUDNESS, rel=1e-4)


def test_notes_are_compared_in_blocks_of_any_size(monkeypatch) -> None:
    rng = np.random.default_rng(3)
    notes = [(at * 0.11, at * 0.11 + rng.uniform(0.05, 0.6), int(rng.integers(45, 80)), 0.5) for at in range(300)]
    chances, found = rng.uniform(0, 1, 300), []
    for block in (512, 64, 7):
        monkeypatch.setattr(melody_line, "_BLOCK", block)
        found.append(melody_line.neighbour_signs(notes, range(300), chances))
    assert np.array_equal(found[0], found[1]) and np.array_equal(found[0], found[2])


def test_the_spectrum_of_a_bass_note_is_read_once_per_pitch(monkeypatch) -> None:
    asked, read = [], bass_strikes._curves
    monkeypatch.setattr(bass_strikes, "_curves", lambda levels, midi, long: asked.append(midi) or read(levels, midi, long))
    times = np.arange(0, 12, 0.0116)
    heard = {"onset": np.full((len(times), 88), 0.01), "note": np.full((len(times), 88), 0.5)}
    held = [(at, at + 1.8, 33 + 2 * (number % 2), 0.5, [at + 0.9]) for number, at in enumerate(np.arange(0, 12, 2.0))]
    moments, _signs = bass_strikes.first_signs(held, [note[:4] for note in held], heard, times, beaten())
    assert len(moments) >= 6 and sorted(asked) == [33, 35]


def test_rising_notes_are_found_without_copies() -> None:
    rng = np.random.default_rng(4)
    onsets, frames = rng.random((400, 88)), rng.random((400, 88))
    # As Basic Pitch does it: the least rise over one and over two frames, scaled to the surest onset.
    rises = [frames - np.concatenate([np.zeros((lag, 88)), frames[:-lag]]) for lag in (1, 2)]
    rise = np.maximum(np.min(rises, axis=0), 0)
    rise[:2] = 0
    assert np.array_equal(note_model._infer_onsets(onsets, frames), np.maximum(onsets, np.max(onsets) * rise / np.max(rise)))
