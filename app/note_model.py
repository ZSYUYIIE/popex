"""Note detection with a small neural network (Basic Pitch, ICASSP 2022).

The first note detector, a pYIN pitch tracker, follows one pitch at a time. On
a bass stem it missed most notes, and on the accompaniment stem it turned each
chord into one note. This module runs Spotify's Basic Pitch model, which hears
several notes at once, on the separated stems:

- bass and vocals are reduced to one line (the strongest note wherever notes
  overlap), because each is one voice;
- the accompaniment keeps its chords;
- every note keeps the model's own activation as its confidence.

The model (``app/models/basic_pitch/nmp.onnx``, 230 KB) and the inference and
note-creation steps below come from https://github.com/spotify/basic-pitch,
Copyright 2022 Spotify AB, licensed under the Apache License 2.0; see
``app/models/basic_pitch/LICENSE`` and ``NOTICE``. The code here is a reduced
port of ``basic_pitch/inference.py`` and ``basic_pitch/note_creation.py``
(version 0.4.0): pitch bends and MIDI writing are left out. It runs with
ONNX Runtime on the CPU and downloads nothing.
"""

from __future__ import annotations

import bisect
from collections.abc import Collection, Mapping, Sequence
import hashlib
import math
import threading
from pathlib import Path
from typing import Any

import numpy as np

from app import tune_again, tune_repeats
from app.bass_line import is_walking, likeliest_bass
from app.both_sides import one_channel
from app.bass_strikes import struck_line
from app.deep_bass import with_deep_notes, with_hidden_notes
from app.faint_notes import FAINT_IN_A_MIX, FAINT_SETTINGS, SOFT_WARNING, SoftNotes, among, not_heard_before
from app.melody_line import MIN_CANDIDATES, full_enough_line, likeliest_line, tune_chances
from app.missing_notes import missing_notes
from app.note_tones import note_tones
from app.played_again import played_again
from app.played_notes import LEAST_CHANCE as LEAST_PLAYED, POSSIBLE_CHANCE, SOFT_CHANCE, played_chances
from app.recording_tuning import at_standard_pitch, pace
from app.second_view import heard_twice
from app.score_limits import MAX_HEARD_NOTES, MAX_LINE_NOTES
from app.single_line import SINGLE_LINE_NOTE, is_bass, is_single_line, line_over_a_bass, single_line
from app.tune_again import tune_chances_again
from app.tune_strikes import struck_tune

NOTE_MODEL_VERSION = "basic-pitch-icassp2022-v1"
MODEL_PATH = Path(__file__).resolve().parent / "models" / "basic_pitch" / "nmp.onnx"
MODEL_SHA256 = "2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec"

# Constants from basic_pitch/constants.py.
SAMPLE_RATE = 22050
FFT_HOP = 256
AUDIO_WINDOW_LENGTH = 2
ANNOTATIONS_FPS = SAMPLE_RATE // FFT_HOP
ANNOT_N_FRAMES = ANNOTATIONS_FPS * AUDIO_WINDOW_LENGTH
AUDIO_N_SAMPLES = SAMPLE_RATE * AUDIO_WINDOW_LENGTH - FFT_HOP
MIDI_OFFSET = 21
MAX_FREQ_IDX = 87
_N_OVERLAPPING_FRAMES = 30
_OVERLAP_LEN = _N_OVERLAPPING_FRAMES * FFT_HOP
_SURELY_BESIDE = 0.9  # a second string may sound with a line that plays alone
_HOP_SIZE = AUDIO_N_SAMPLES - _OVERLAP_LEN
_ENERGY_TOLERANCE = 11

# Per-stem settings: frequency range, thresholds, shortest note, one line or chords.
_SOURCE_SETTINGS: dict[str, dict[str, Any]] = {
    "bass": {"min_hz": 30.0, "max_hz": 400.0, "onset": 0.5, "frame": 0.3, "min_ms": 80.0, "one_line": True, "struck_again": 0.55},
    "vocals": {"min_hz": 80.0, "max_hz": 1200.0, "onset": 0.5, "frame": 0.3, "min_ms": 100.0, "one_line": True, "struck_again": 0.65},
    "other": {"min_hz": 60.0, "max_hz": 2100.0, "onset": 0.5, "frame": 0.3, "min_ms": 80.0, "one_line": False, "struck_again": 0.55},
}
MODEL_SOURCE_KINDS = frozenset(_SOURCE_SETTINGS)
#: The stems whose notes are judged by :mod:`app.played_notes`, and as what.
_JUDGED_AS = {"vocals": "voice", "other": "stem"}
#: In log odds, how unlikely a note of a voice stem may be and still be written. Zero would be half a point better on
#: test songs, but real voices differ more from those the trees know, and a hesitant one would lose half its notes.
_VOICE_LENIENCE = 1.5
# When an overlapping note is the next one of the same line; see ``one_line``.
_LEGATO_LEAD_SECONDS = 0.060
_LEGATO_OUTLASTS_SECONDS = 0.050
# A weaker one is mostly the overtone of a long bass note.
_LEGATO_STRENGTH_SHARE = 0.75
_LEGATO_OVERLAP_SHARE = 0.25
_LEGATO_AFTER_SHARE = 0.3
# Pinning a note's start to its attack: how far around the reported start to
# look, how much nearer moments are preferred, and how its harmonics are read.
_ATTACK_BEFORE_SECONDS = 0.150
_ATTACK_AFTER_SECONDS = 0.080
_ATTACK_NEAR_SECONDS = 0.100
_ATTACK_WINDOW = 1024
_ATTACK_FFT = 2048
_ATTACK_HOP = 128
_ATTACK_LAG_FRAMES = 2
_ATTACK_HARMONICS = 6
_ATTACK_MAX_HZ = 5000.0
_ATTACK_MIN_RISE = 0.2  # per harmonic, in log level
_ATTACK_BLOCK_FRAMES = 4096
# A voice or a string swells, and it rises the most when it has long begun. The note starts where the rise to its
# attack has come this far, from the softest moment within so long before it to the loudest just after it.
_SWELL_SHARE = 0.3
_SWELL_BEFORE_SECONDS, _SWELL_AFTER_SECONDS = 0.150, 0.060
_SAME_ATTACK_SECONDS = 0.050
# A note that follows one of its own pitch within this gap continues it unless
# the model's onset activation near its start reaches the line's limit. Sung
# lines waver most; plucked and hammered notes really are repeated.
_HELD_GAP_SECONDS = 0.120
_STRUCK_NEAR_SECONDS = 0.090
MIX_STRUCK_AGAIN = {"mix_melody": 0.65}
# The second to sixth harmonics of a note, in semitones above it.
_HARMONIC_INTERVALS = frozenset({12, 19, 24, 28, 31})
MIX_OVERTONE_STRENGTH_SHARE = 0.75

# Notes this far below the median of six notes on either side, at most this many
# in a row, are no part of a vocal line.
_STRAY_SEMITONES = 14
_STRAY_AROUND = 6
_STRAY_LONGEST_RUN = 3

# Without stems, the full mix is heard once and split by register into three
# estimated lines. They are labelled as lines of the mix, never as stems.
MIX_LINE_KINDS = ("mix_melody", "mix_bass", "mix_chords")
_MIX_SETTINGS = {"min_hz": 30.0, "max_hz": 2100.0, "onset": 0.5, "frame": 0.3, "min_ms": 80.0}
MIX_BASS_MAX_MIDI = 52  # E3: the lowest line is taken from notes at or below it
MIX_MELODY_MIN_MIDI = 43  # G2: the melody is taken from notes at or above it, as a low voice sings
_HIGHEST_MIN_MIDI = 55  # G3: where too few notes are heard to tell a tune, the highest from here on is taken for it
MIX_LINE_MIN_SECONDS = 0.100
MIX_MELODY_MIN_SECONDS = 0.060
# Two notes clash in a line when they overlap by more than a quarter of the shorter one.
MIX_LINE_OVERLAP_SHARE = 0.25
# A note inside a stronger one (starting 20 ms or more later, under 60% of its
# strength) is not a line candidate; it stays in the chords line.
MIX_GHOST_LEAD_SECONDS = 0.020
MIX_GHOST_STRENGTH_SHARE = 0.6
_mix_cache_lock = threading.Lock()
_mix_cache: tuple[tuple[str, int, int, float], tuple[Any, ...]] | None = None
# A dense accompaniment of a very long recording keeps its strongest notes, and
# all three full-mix lines together stay within the limit too.
_MAX_NOTES_PER_SOURCE = MAX_LINE_NOTES
_MAX_MIX_NOTES = MAX_HEARD_NOTES
_MAX_DURATION_SECONDS = 1800.0
_NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

_session_lock = threading.Lock()
_session: Any = None


class NoteModelError(RuntimeError):
    """The note model is unavailable or could not process the audio."""


def note_model_available() -> bool:
    """True when ONNX Runtime imports and the bundled model is intact."""
    try:
        _get_session()
    except NoteModelError:
        return False
    return True


def _get_session() -> Any:
    global _session
    with _session_lock:
        if _session is not None:
            return _session
        try:
            import onnxruntime as ort
        except Exception as exc:
            raise NoteModelError("ONNX Runtime is not installed.") from exc
        try:
            data = MODEL_PATH.read_bytes()
        except OSError as exc:
            raise NoteModelError("The bundled note model is missing.") from exc
        if hashlib.sha256(data).hexdigest() != MODEL_SHA256:
            raise NoteModelError("The bundled note model failed its integrity check.")
        options = ort.SessionOptions()
        options.log_severity_level = 3
        try:
            _session = ort.InferenceSession(data, sess_options=options, providers=["CPUExecutionProvider"])
        except Exception as exc:
            raise NoteModelError("The note model could not be loaded.") from exc
        return _session


# ---------------------------------------------------------------------------
# Model inference (port of basic_pitch.inference)


def model_activations(audio: np.ndarray) -> dict[str, np.ndarray]:
    """Frame-level ``note``, ``onset`` and ``contour`` activations for mono 22050 Hz audio."""
    session = _get_session()
    audio = np.asarray(audio, dtype=np.float32).reshape(-1)
    original_length = audio.shape[0]
    padded = np.concatenate([np.zeros(_OVERLAP_LEN // 2, dtype=np.float32), audio])
    outputs: dict[str, list[np.ndarray]] = {"note": [], "onset": [], "contour": []}
    for start in range(0, padded.shape[0], _HOP_SIZE):
        window = padded[start : start + AUDIO_N_SAMPLES]
        if window.shape[0] < AUDIO_N_SAMPLES:
            window = np.pad(window, (0, AUDIO_N_SAMPLES - window.shape[0]))
        batch = window.reshape(1, AUDIO_N_SAMPLES, 1)
        contour, note, onset = session.run(
            ["StatefulPartitionedCall:0", "StatefulPartitionedCall:1", "StatefulPartitionedCall:2"],
            {"serving_default_input_2:0": batch},
        )
        outputs["note"].append(note)
        outputs["onset"].append(onset)
        outputs["contour"].append(contour)
    trim = _N_OVERLAPPING_FRAMES // 2
    frames = int(math.floor(original_length * (ANNOTATIONS_FPS / SAMPLE_RATE)))
    result = {}
    for key, chunks in outputs.items():
        stacked = np.concatenate(chunks)[:, trim:-trim, :]
        result[key] = stacked.reshape(-1, stacked.shape[-1])[:frames, :]
    return result


# ---------------------------------------------------------------------------
# Note creation (port of basic_pitch.note_creation, without pitch bends)


def _hz_to_midi(hz: float) -> float:
    return 12.0 * math.log2(hz / 440.0) + 69.0


def _infer_onsets(onsets: np.ndarray, frames: np.ndarray, n_diff: int = 2) -> np.ndarray:
    # In place, as half an hour has 100 MB of frames.
    frame_diff = frames.copy()
    frame_diff[1:] -= frames[:-1]
    for n in range(2, n_diff + 1):
        np.minimum(frame_diff[n:], frames[n:] - frames[:-n], out=frame_diff[n:])
    np.maximum(frame_diff, 0, out=frame_diff)
    frame_diff[:n_diff, :] = 0
    peak = np.max(frame_diff)
    if peak > 0:
        frame_diff *= np.max(onsets)
        frame_diff /= peak
    return np.maximum(onsets, frame_diff, out=frame_diff)


def _frame_times(n_frames: int) -> np.ndarray:
    original = np.arange(n_frames) * FFT_HOP / SAMPLE_RATE
    window_numbers = np.floor(np.arange(n_frames) / ANNOT_N_FRAMES)
    window_offset = (FFT_HOP / SAMPLE_RATE) * (ANNOT_N_FRAMES - (AUDIO_N_SAMPLES / FFT_HOP)) + 0.0018
    return original - window_offset * window_numbers


def activations_to_notes(
    activations: dict[str, np.ndarray],
    *,
    onset_threshold: float,
    frame_threshold: float,
    min_note_frames: int,
    min_hz: float | None,
    max_hz: float | None,
) -> list[tuple[float, float, int, float]]:
    """Decode activations into ``(start_s, end_s, midi, amplitude)`` notes."""
    import scipy.signal

    frames = np.array(activations["note"], dtype=np.float64)
    onsets = np.array(activations["onset"], dtype=np.float64)
    n_frames = frames.shape[0]
    if n_frames < 3:
        return []
    if max_hz is not None:
        index = int(round(_hz_to_midi(max_hz) - MIDI_OFFSET))
        onsets[:, max(0, index):] = 0
        frames[:, max(0, index):] = 0
    if min_hz is not None:
        index = int(round(_hz_to_midi(min_hz) - MIDI_OFFSET))
        onsets[:, : max(0, index)] = 0
        frames[:, : max(0, index)] = 0
    onsets = _infer_onsets(onsets, frames)

    peak_matrix = np.zeros(onsets.shape)
    peaks = scipy.signal.argrelmax(onsets, axis=0)
    peak_matrix[peaks] = onsets[peaks]
    onset_time, onset_freq = np.where(peak_matrix >= onset_threshold)
    remaining = frames.copy()
    found: list[tuple[int, int, int, float]] = []
    for start, freq in zip(onset_time[::-1], onset_freq[::-1]):
        if start >= n_frames - 1:
            continue
        i, below = start + 1, 0
        while i < n_frames - 1 and below < _ENERGY_TOLERANCE:
            below = below + 1 if remaining[i, freq] < frame_threshold else 0
            i += 1
        i -= below
        if i - start <= min_note_frames:
            continue
        remaining[start:i, freq] = 0
        if freq < MAX_FREQ_IDX:
            remaining[start:i, freq + 1] = 0
        if freq > 0:
            remaining[start:i, freq - 1] = 0
        found.append((int(start), int(i), int(freq) + MIDI_OFFSET, float(np.mean(frames[start:i, freq]))))

    # "Melodia trick": notes that sustain without a clear onset.
    # The strongest frame left comes next. Frames are only ever used up, so their
    # order is known from the start and a long song need not be searched each time.
    strong = np.flatnonzero(remaining > frame_threshold)
    for place in strong[np.argsort(-remaining.flat[strong], kind="stable")]:
        middle, freq = divmod(int(place), remaining.shape[1])
        if remaining[middle, freq] == 0:
            continue
        remaining[middle, freq] = 0
        i, below = middle + 1, 0
        while i < n_frames - 1 and below < _ENERGY_TOLERANCE:
            below = below + 1 if remaining[i, freq] < frame_threshold else 0
            remaining[i, freq] = 0
            if freq < MAX_FREQ_IDX:
                remaining[i, freq + 1] = 0
            if freq > 0:
                remaining[i, freq - 1] = 0
            i += 1
        end = i - 1 - below
        i, below = middle - 1, 0
        while i > 0 and below < _ENERGY_TOLERANCE:
            below = below + 1 if remaining[i, freq] < frame_threshold else 0
            remaining[i, freq] = 0
            if freq < MAX_FREQ_IDX:
                remaining[i, freq + 1] = 0
            if freq > 0:
                remaining[i, freq - 1] = 0
            i -= 1
        start = i + 1 + below
        if end - start <= min_note_frames:
            continue
        found.append((int(start), int(end), int(freq) + MIDI_OFFSET, float(np.mean(frames[start:end, freq]))))

    times = _frame_times(n_frames)
    notes = []
    for start, end, midi, amplitude in found:
        start_s, end_s = float(times[start]), float(times[min(end, n_frames - 1)])
        if end_s > start_s and math.isfinite(amplitude):
            notes.append((max(0.0, start_s), end_s, midi, float(min(1.0, max(0.0, amplitude)))))
    notes.sort(key=lambda note: (note[0], note[2]))
    return notes


def pin_to_attacks(
    notes: list[tuple[float, float, int, float]], audio: np.ndarray
) -> list[tuple[float, float, int, float]]:
    """Move each note's start to where its own pitch is struck.

    The model often reports a start up to 150 ms late or early, most of all for
    low notes. Around each reported start, this looks for the moment the note's
    first harmonics rise the most, preferring moments near the reported one, and
    then goes back to where that rise begins, unless the same pitch has sounded
    until then: it wavers or is struck again. A start without a clear rise stays
    where it is.
    """
    import scipy.fft

    if not notes or audio.size < _ATTACK_WINDOW:
        return list(notes)
    half, hop, lag = _ATTACK_WINDOW // 2, _ATTACK_HOP, _ATTACK_LAG_FRAMES
    window = np.hanning(_ATTACK_WINDOW + 1)[:-1].astype(np.float32)
    n_frames = audio.size // hop + 1
    before, after = (int(round(value * SAMPLE_RATE / hop)) for value in (_ATTACK_BEFORE_SECONDS, _ATTACK_AFTER_SECONDS))
    swell_before, swell_after = (int(round(value * SAMPLE_RATE / hop)) for value in (_SWELL_BEFORE_SECONDS, _SWELL_AFTER_SECONDS))
    margin = before + max(swell_before, lag) + after + max(swell_after, lag) + 2
    bin_hz = SAMPLE_RATE / _ATTACK_FFT
    block, levels = -1, np.empty((0, 0), dtype=np.float32)
    moved: list[tuple[float, float, int, float]] = []
    sounded: dict[int, float] = {}  # until when each pitch was heard so far
    for start, end, midi, amplitude in sorted(notes):
        goes_on = start - sounded.get(midi, -math.inf) <= _HELD_GAP_SECONDS
        sounded[midi] = max(end, sounded.get(midi, 0.0))
        reported = start * SAMPLE_RATE / hop
        index = max(0, int(reported)) // _ATTACK_BLOCK_FRAMES
        if index != block:
            # One block of the recording at a time, so its length does not matter.
            block = index
            first = max(0, block * _ATTACK_BLOCK_FRAMES - margin)
            last = min(n_frames, (block + 1) * _ATTACK_BLOCK_FRAMES + margin)
            piece = np.zeros((last - first - 1) * hop + _ATTACK_WINDOW, dtype=np.float32)
            low = first * hop - half
            source = audio[max(0, low) : max(0, low + piece.size)]
            offset = max(0, -low)
            piece[offset : offset + source.size] = source
            frames = np.lib.stride_tricks.sliding_window_view(piece, _ATTACK_WINDOW)[::hop] * window
            spectrum = np.abs(scipy.fft.rfft(frames, _ATTACK_FFT, axis=1)[:, : int(_ATTACK_MAX_HZ / bin_hz) + 2])
            levels = np.log1p(spectrum * (4000.0 / _ATTACK_WINDOW))
        pitch = 440.0 * 2 ** ((midi - 69) / 12)
        bins = sorted({round(pitch * k / bin_hz) for k in range(1, _ATTACK_HARMONICS + 1) if pitch * k <= _ATTACK_MAX_HZ})
        centre = int(round(reported)) - first
        times = np.arange(max(lag, centre - before), min(levels.shape[0] - lag, centre + after + 1))
        if bins and times.size:
            harmonics = levels[:, bins]
            rise = np.maximum(0.0, harmonics[times + lag] - harmonics[times - lag]).sum(axis=1)
            away = (times + first - reported) * hop / SAMPLE_RATE / _ATTACK_NEAR_SECONDS
            best = int(np.argmax(rise * np.exp(-0.5 * away**2)))
            if rise[best] >= _ATTACK_MIN_RISE * len(bins):
                attack = int(times[best])
                begins = attack if goes_on else _rise_begins(harmonics.sum(axis=1), attack, swell_before, swell_after)
                start = min(float((begins + first) * hop / SAMPLE_RATE), end - 0.02)
        moved.append((max(0.0, start), end, midi, amplitude))
    return _one_note_per_attack(moved)


def _rise_begins(level: np.ndarray, attack: int, before: int, after: int) -> int:
    """The last moment before the ``attack`` at which the rise that leads to it has hardly begun."""
    first = max(0, attack - before)
    softest = first + int(np.argmin(level[first : attack + 1]))
    begun = level[softest] + _SWELL_SHARE * (float(level[attack : attack + after + 1].max()) - level[softest])
    while attack > softest and level[attack] > begun:
        attack -= 1
    return attack


def _one_note_per_attack(notes: list[tuple[float, float, int, float]]) -> list[tuple[float, float, int, float]]:
    """Join two notes of one pitch pinned to the same attack, and end each before the next of its pitch."""
    latest: dict[int, int] = {}
    kept: list[tuple[float, float, int, float]] = []
    for note in sorted(notes, key=lambda note: (note[0], note[2])):
        start, end, midi, amplitude = note
        index = latest.get(midi)
        if index is not None:
            previous = kept[index]
            if start - previous[0] < _SAME_ATTACK_SECONDS:
                kept[index] = (previous[0], max(end, previous[1]), midi, max(amplitude, previous[3]))
                continue
            if previous[1] > start:
                kept[index] = (previous[0], start, midi, previous[3])
        latest[midi] = len(kept)
        kept.append(note)
    return kept


def struck_strengths(
    notes: list[tuple[float, float, int, float]], activations: dict[str, np.ndarray]
) -> dict[tuple[float, int], float]:
    """How surely the model hears each note being struck, keyed by its start and pitch."""
    onsets = activations["onset"]
    times = _frame_times(onsets.shape[0])
    strengths = {}
    for start, _end, midi, _amplitude in notes:
        first, last = np.searchsorted(times, (start - _STRUCK_NEAR_SECONDS, start + _STRUCK_NEAR_SECONDS))
        heard = onsets[first : max(last, first + 1), midi - MIDI_OFFSET]
        strengths[start, midi] = float(heard.max()) if heard.size else 0.0
    return strengths


def join_held_notes(
    notes: list[tuple[float, float, int, float]], struck: dict[tuple[float, int], float], surely: float
) -> list[tuple[float, float, int, float]]:
    """Join a note to the one before it on the same pitch unless it is surely struck again.

    Vibrato and a swelling voice break one held note into several. The model's
    note activation dips there, but it hears no new attack.
    """
    latest: dict[int, int] = {}
    kept: list[tuple[float, float, int, float]] = []
    for note in sorted(notes, key=lambda note: (note[0], note[2])):
        start, end, midi, amplitude = note
        index = latest.get(midi)
        if index is not None and start - kept[index][1] <= _HELD_GAP_SECONDS and struck.get((start, midi), 1.0) < surely:
            held = kept[index]
            kept[index] = (held[0], max(end, held[1]), midi, max(amplitude, held[3]))
            continue
        latest[midi] = len(kept)
        kept.append(note)
    return kept


def one_line(notes: list[tuple[float, float, int, float]], *, tolerance: float = 0.03) -> list[tuple[float, float, int, float]]:
    """Reduce overlapping notes to one line, keeping the next note of a legato line.

    A sung or bowed note, or one with reverb, still rings when the next begins.
    Such a note is the next one of the line and not a rival: it starts clearly
    after the earlier note, is about as strong and outlasts it, or is stronger
    and comes well into it, or shares only a little of the shorter one. Both stay, and the earlier note
    ends where the next begins.
    Any other two overlapping notes compete, and the stronger is kept.
    """

    def compete(first: tuple[float, float, int, float], second: tuple[float, float, int, float]) -> bool:
        if second[0] < first[0]:
            first, second = second, first
        overlap = min(first[1], second[1]) - second[0]
        if overlap <= tolerance:
            return False
        lead, length = second[0] - first[0], first[1] - first[0]
        if lead < _LEGATO_LEAD_SECONDS:
            return True
        if second[1] >= first[1] + _LEGATO_OUTLASTS_SECONDS and second[3] >= _LEGATO_STRENGTH_SHARE * first[3]:
            return False
        if second[3] >= first[3] and lead >= _LEGATO_AFTER_SHARE * length:
            return False
        return overlap > _LEGATO_OVERLAP_SHARE * min(length, second[1] - second[0])

    kept: list[tuple[float, float, int, float]] = []
    for note in sorted(notes, key=lambda item: (-item[3], item[0], item[2])):
        if not any(compete(note, other) for other in kept):
            kept.append(note)
    line = sorted(kept, key=lambda item: (item[0], item[2]))
    for position, following in enumerate(line[1:]):
        start, end, midi, amplitude = line[position]
        if end > following[0]:
            line[position] = (start, max(start + 0.02, following[0]), midi, amplitude)
    return line


def sung_line(
    notes: list[tuple[float, float, int, float]], chances: dict[tuple[float, int], float]
) -> list[tuple[float, float, int, float]]:
    """The notes of a voice stem that are together the likeliest line, one at a time.

    ``chances`` say how likely each is sung. Below about one in five a note is left out, even where nothing else
    sounds: in a stem a gap is a rest.
    """
    notes = join_held_notes(notes, chances, LEAST_PLAYED)
    likely = np.array([chances[(note[0], note[2])] for note in notes])
    line = [notes[index] for index in likeliest_line(notes, range(len(notes)), likely, lenience=_VOICE_LENIENCE)]
    for position, following in enumerate(line[1:]):
        start, end, midi, amplitude = line[position]
        if end > following[0]:
            line[position] = (start, max(start + 0.02, following[0]), midi, amplitude)
    return line


def far_below_the_voice(notes: list[tuple[float, float, int, float]]) -> set[tuple[float, int]]:
    """The start and pitch of the notes of a vocal stem that lie more than an octave below the ones around them.

    A few such notes in a row are the bass or an undertone heard in the stem. A
    longer low passage may be another singer, so it stays.
    """
    line = sorted(notes, key=lambda note: (note[0], note[2]))
    pitches = [note[2] for note in line]
    found: set[tuple[float, int]] = set()
    for index, midi in enumerate(pitches):
        around = pitches[max(0, index - _STRAY_AROUND) : index] + pitches[index + 1 : index + 1 + _STRAY_AROUND]
        if len(around) < _STRAY_AROUND or float(np.median(around)) - midi < _STRAY_SEMITONES:
            continue
        # The passage it belongs to: its neighbours nearer to it than half the drop.
        first = last = index
        while first > 0 and abs(pitches[first - 1] - midi) < _STRAY_SEMITONES / 2:
            first -= 1
        while last + 1 < len(pitches) and abs(pitches[last + 1] - midi) < _STRAY_SEMITONES / 2:
            last += 1
        if last - first < _STRAY_LONGEST_RUN:
            found.add((line[index][0], midi))
    return found


def _struck_overtones(notes: list[tuple[float, float, int, float]]) -> list[bool]:
    """For every note: is it struck together with a stronger note, exactly on one of its harmonics?"""
    by_start = sorted(range(len(notes)), key=lambda index: notes[index][0])
    starts = [notes[index][0] for index in by_start]

    def overtone(index: int) -> bool:
        start, _end, midi, amplitude = notes[index]
        together = by_start[
            bisect.bisect_left(starts, start - _SAME_ATTACK_SECONDS) : bisect.bisect_right(starts, start + _SAME_ATTACK_SECONDS)
        ]
        return any(
            midi - notes[other][2] in _HARMONIC_INTERVALS
            and amplitude < MIX_OVERTONE_STRENGTH_SHARE * notes[other][3]
            for other in together
        )

    return [overtone(index) for index in range(len(notes))]


def melody_candidates(notes: list[tuple[float, float, int, float]]) -> list[int]:
    """The notes of a mix that may be the tune: at or above G2 and at least 60 ms.

    A tune an octave above its accompaniment looks like the overtones of it, so what
    may be an overtone is judged with the others (:mod:`app.melody_line`).
    """
    return [
        index
        for index, note in enumerate(notes)
        if note[1] - note[0] >= MIX_MELODY_MIN_SECONDS and note[2] >= MIX_MELODY_MIN_MIDI
    ]


def split_mix_lines(
    notes: list[tuple[float, float, int, float]],
    *,
    struck: Mapping[tuple[float, int], float] | None = None,
    tones: np.ndarray | None = None,
    played: Mapping[tuple[float, int], float] | None = None,
    soft: SoftNotes | None = None,
    covered: bool = False,
    belongs: dict[tuple[float, int], float] | None = None,
    tolerance: float = 0.03,
) -> dict[str, list[tuple[float, float, int, float]]]:
    """Split full-mix notes into a lowest line, the melody and the chords between.

    ``played`` says how likely each note is played, by start and pitch. The bass and the melody may also hold some of the
    ``soft`` notes; what they do not take of them is in no line. Where loud guitars have ``covered`` the band, how likely
    a note is played counts more for the melody. How likely each note of the bass and the melody belongs to its line is
    written into ``belongs`` where all looks chose the line.

    With ``struck`` (how surely the model heard each note being struck), ``tones``
    (what each note sounds like, :mod:`app.note_tones`) and enough notes, the lowest line is the likeliest
    bass (:mod:`app.bass_line`) and the melody the likeliest tune (:mod:`app.melody_line`), also by what it was
    where the same music is played (:mod:`app.tune_repeats`).
    Otherwise the lowest line keeps the lowest note wherever notes at or below E3
    overlap (the loudest low note is often the bass's octave overtone), and the melody
    the highest note wherever the remaining notes at or above G2 overlap. Notes overlap when they share more than a quarter of the
    shorter note; a smaller legato overlap keeps both, and the earlier note is
    shortened to end where the next begins. These rules ignore notes shorter
    than 100 ms and weak notes that start inside a much stronger note (often
    its overtone or undertone), and notes struck together with a stronger note
    on one of its harmonics. Every other note stays in the chords line, so
    no detected note is dropped.
    """

    def clash(first: tuple[float, float, int, float], second: tuple[float, float, int, float]) -> bool:
        overlap = min(first[1], second[1]) - max(first[0], second[0])
        shorter = min(first[1] - first[0], second[1] - second[0])
        return overlap > max(tolerance, MIX_LINE_OVERLAP_SHARE * shorter)

    def ghost(index: int, candidates: list[int]) -> bool:
        # A weak note that starts inside a much stronger note and ends with it
        # is usually that note's overtone or undertone, not a line of its own.
        note = notes[index]
        return any(
            other != index
            and notes[other][0] <= note[0] - MIX_GHOST_LEAD_SECONDS
            and notes[other][1] >= note[1] - tolerance
            and note[3] < MIX_GHOST_STRENGTH_SHARE * notes[other][3]
            for other in candidates
        )

    overtones = _struck_overtones(notes)

    def single_line(candidates: list[int], key) -> list[int]:
        candidates = [index for index in candidates if not ghost(index, candidates)]
        kept: list[int] = []
        for index in sorted(candidates, key=key):
            if not any(clash(notes[index], notes[other]) for other in kept):
                kept.append(index)
        return kept

    def trimmed(chosen: list[tuple[float, float, int, float]]) -> list[tuple[float, float, int, float]]:
        # A legato line keeps both notes; the earlier one ends where the next begins.
        line = sorted(chosen, key=lambda note: (note[0], note[2]))
        for position in range(len(line) - 1):
            start, end, midi, amplitude = line[position]
            following = line[position + 1][0]
            if end > following:
                line[position] = (start, max(start + 0.02, following), midi, amplitude)
        return line

    long_enough = [
        index
        for index, note in enumerate(notes)
        if note[1] - note[0] >= MIX_LINE_MIN_SECONDS and not overtones[index]
    ]
    everything, sure, chances = notes, len(notes), np.ones(len(notes))
    bass: list[int] | None = None
    if struck is not None and tones is not None:
        chances = np.array([(played or {}).get((note[0], note[2]), 1.0) for note in notes])
        if soft is not None and soft.notes:
            everything = [*notes, *soft.notes]
            tones, chances = np.vstack([tones, soft.tones]), np.concatenate([chances, soft.chances])
        if played and soft is not None:
            likely = {(note[0], note[2]): chance for note, chance in zip(everything, chances)}
            bass = likeliest_bass(everything, struck, tones, likely, sure, belongs)
        else:
            bass = likeliest_bass(notes, struck, tones[:sure], played)
    if bass is None:
        bass = single_line(
            [index for index in long_enough if notes[index][2] <= MIX_BASS_MAX_MIDI],
            key=lambda index: (notes[index][2], -notes[index][3], notes[index][0], index),
        )
    taken = set(bass)
    melody: list[int] = []
    if struck is not None and tones is not None:
        candidates = melody_candidates(everything)
        if len(candidates) >= MIN_CANDIDATES:
            again = False  # whether the trees that know more styles were asked
            if line_over_a_bass(notes, played or {}, [everything[index] for index in bass]):
                of_tune = chances[candidates]  # nothing else plays there, so what is played is the tune
            elif played and soft is not None:
                again = True
                of_tune = tune_chances_again(everything, candidates, struck, tones, MIX_MELODY_MIN_MIDI, chances, sure, bass)
            else:
                of_tune = tune_chances(everything, candidates, struck, tones, MIX_MELODY_MIN_MIDI, chances, sure)
                of_tune = tune_repeats.chances_with_repeats(everything, candidates, of_tune)
            # The ranges of a low voice and of a bass overlap, but nobody plays a note for both.
            of_tune = np.where([index in taken for index in candidates], 0.0, of_tune)
            by_looks = of_tune  # before what is set for a style
            swing = is_walking([everything[index] for index in bass])
            looks = tune_again if again else tune_repeats
            lenience = looks.SWING_LENIENCE if swing else looks.LENIENCE
            if covered:
                of_tune, lenience = tune_repeats.also_played(of_tune, chances[candidates]), tune_repeats.COVERED_LENIENCE
            elif swing:
                of_tune = tune_repeats.also_played(of_tune, chances[candidates], tune_repeats.SWING_PLAYED_WEIGHT)
            melody = full_enough_line(everything, candidates, of_tune, lenience=lenience)
            if belongs is not None and again:
                of_note = dict(zip(candidates, by_looks))
                belongs.update({(everything[index][0], everything[index][2]): float(of_note[index]) for index in melody})
    if not melody:
        melody = single_line(
            [index for index in long_enough if notes[index][2] >= _HIGHEST_MIN_MIDI],
            key=lambda index: (-notes[index][2], -notes[index][3], notes[index][0], index),
        )
    taken.update(melody)
    chords = [index for index in range(len(notes)) if index not in taken]
    order = lambda note: (note[0], note[2])  # noqa: E731
    return {
        "mix_melody": trimmed([everything[index] for index in melody]),
        "mix_bass": trimmed([everything[index] for index in bass]),
        "mix_chords": sorted((notes[index] for index in chords), key=order),
    }


def hear_chords(
    audio: np.ndarray, sound: str = "mix"
) -> tuple[dict[str, np.ndarray], list[tuple[float, float, int, float]], dict[tuple[float, int], float]]:
    """What the model hears in a full ``mix``, in one voice or instrument ``alone``, or in the accompaniment ``stem``.

    Returns its activations, the notes, and how surely each is struck.
    """
    settings = _SOURCE_SETTINGS["other"] if sound == "stem" else _MIX_SETTINGS
    activations = heard_twice(audio, model_activations) if sound == "mix" else model_activations(audio)
    notes = _decoded(activations, settings, audio)
    return activations, notes, struck_strengths(notes, activations)


def _decoded(
    activations: dict[str, np.ndarray], settings: Mapping[str, Any], audio: np.ndarray
) -> list[tuple[float, float, int, float]]:
    """The notes of a line's settings, each starting on its attack."""
    notes = activations_to_notes(
        activations,
        onset_threshold=settings["onset"],
        frame_threshold=settings["frame"],
        min_note_frames=int(round(settings["min_ms"] / 1000.0 * (SAMPLE_RATE / FFT_HOP))),
        min_hz=settings["min_hz"],
        max_hz=settings["max_hz"],
    )
    return pin_to_attacks(notes, audio)


def notes_of_a_mix(audio: np.ndarray, sound: str = "mix") -> tuple[Any, ...]:
    """What is heard before it is split into lines, with ``sound`` as in :func:`hear_chords`.

    Returns the activations, the notes, how surely each is struck, what each sounds like, how likely each is played, and the
    soft notes that may be played as well.
    """
    activations, notes, struck = hear_chords(audio, sound)
    times = _frame_times(activations["onset"].shape[0])
    tones = note_tones(audio, notes)
    faint = not_heard_before(_decoded(activations, FAINT_IN_A_MIX, audio), notes)
    both = {**struck, **struck_strengths(faint, activations)}
    chances, likely = played_chances(notes, faint, both, activations, times, audio, tones=tones)
    possible = [index for index, chance in enumerate(likely) if chance >= POSSIBLE_CHANCE]
    faint = [faint[index] for index in possible]
    return activations, notes, both, tones, chances, SoftNotes(faint, likely[possible], note_tones(audio, faint))


def _places(lines: Mapping[str, Sequence[tuple[float, float, int, float]]]) -> dict[tuple[float, int], float | None]:
    """Start and pitch of every note of the melody and the bass. How likely it belongs there is not known yet."""
    return {(note[0], note[2]): None for kind in ("mix_melody", "mix_bass") for note in lines[kind]}


def _judged_beside(
    lines: Mapping[str, Sequence[tuple[float, float, int, float]]],
    notes: list[tuple[float, float, int, float]],
    struck: Mapping[tuple[float, int], float],
    tones: np.ndarray,
    chances: dict[tuple[float, int], float],
    soft: SoftNotes,
) -> tuple[dict[tuple[float, int], float], SoftNotes]:
    """How likely the notes beside the melody and the bass are played, now that these are known (:mod:`app.played_again`)."""
    everything = [*notes, *soft.notes]
    candidates = melody_candidates(everything)
    if len(candidates) < MIN_CANDIDATES:
        return chances, soft
    place = {(note[0], note[2]): index for index, note in enumerate(everything)}
    tune, bass = ([place[note[0], note[2]] for note in lines[kind]] for kind in ("mix_melody", "mix_bass"))
    before = np.array([*(chances.get((note[0], note[2]), 1.0) for note in notes), *soft.chances])
    after = played_again(
        everything, len(notes), before, tune, bass, candidates, struck, np.vstack([tones, soft.tones]), MIX_MELODY_MIN_MIDI
    )
    judged = {(note[0], note[2]): float(chance) for note, chance in zip(notes, after)}
    # A line alone stays one, and what was accompanied before stays accompanied.
    if is_single_line(notes, chances) or is_single_line(notes, judged):
        return chances, soft
    return judged, soft._replace(chances=after[len(notes) :])


def _missed(
    of_lines: Mapping[str, Sequence[tuple[float, float, int, float]]],
    lines: Mapping[str, Sequence[tuple[float, float, int, float]]],
    notes: list[tuple[float, float, int, float]],
    chances: Mapping[tuple[float, int], float],
    soft: SoftNotes,
    activations: dict[str, np.ndarray],
    times: np.ndarray,
) -> list[tuple[tuple[float, float, int, float], float]]:
    """The notes that the same chord has in the strikes around one (:mod:`app.missing_notes`), and how likely each is played.

    ``of_lines`` holds the notes that tune and bass were made of, ``lines`` these lines as they are written.
    """
    if is_single_line(notes, chances):
        return []
    everything = [*notes, *soft.notes]
    likely = np.array([*(chances.get((note[0], note[2]), 1.0) for note in notes), *soft.chances])
    place = {(note[0], note[2]): index for index, note in enumerate(everything)}
    taken = [place[note[0], note[2]] for kind in ("mix_melody", "mix_bass") for note in of_lines[kind]]
    missed = missing_notes(everything, len(notes), likely, taken, activations, times)
    free = set(not_heard_before([note for note, _chance in missed], [*lines["mix_melody"], *lines["mix_bass"]]))
    return [(note, chance) for note, chance in missed if note in free]


def _heard_in(audio: np.ndarray, sound: str) -> tuple[Any, ...]:
    """What :func:`_full_mix_notes` returns, but for the length."""
    activations, notes, both, tones, chances, soft = notes_of_a_mix(audio, sound)
    times = _frame_times(activations["onset"].shape[0])
    belongs: dict[tuple[float, int], float] = {}
    lines = split_mix_lines(notes, struck=both, tones=tones, played=chances, soft=soft, belongs=belongs)
    of_lines, in_lines = dict(lines), {**_places(lines), **belongs}
    one_line = line_over_a_bass(notes, chances, lines["mix_bass"])
    if one_line:
        # No chords are played, so what is left beside the line is an echo unless it is heard very surely.
        beside = [(note[0], note[2]) for note in lines["mix_chords"]]
        chances = {**chances, **{place: LEAST_PLAYED * chances[place] for place in beside if chances[place] < _SURELY_BESIDE}}
    lines["mix_melody"] = struck_tune(lines["mix_melody"], notes, activations, times, audio)
    bass = struck_line(lines["mix_bass"], notes, activations, times, audio)
    bass, above = with_deep_notes(bass, notes, audio)
    bass, guitars = with_hidden_notes(bass, notes, audio)
    if guitars:
        # Guitars that hide the bass cover the tune as well, so it is chosen again with that in mind.
        belongs = {}
        lines = split_mix_lines(notes, struck=both, tones=tones, played=chances, soft=soft, covered=True, belongs=belongs)
        of_lines, in_lines = dict(lines), {**_places(lines), **belongs}
        lines["mix_melody"] = struck_tune(lines["mix_melody"], notes, activations, times, audio)
    lines["mix_bass"] = bass
    lines["mix_chords"] = sorted([*lines["mix_chords"], *above, *guitars], key=lambda note: (note[0], note[2]))
    if not one_line:
        chances, soft = _judged_beside(of_lines, notes, both, tones, chances, soft)
        soft = soft._replace(missed=_missed(of_lines, lines, notes, chances, soft, activations, times))
    return notes, both, chances, lines, in_lines, soft


def _full_mix_notes(
    path: Path,
    cents: float = 0.0,
) -> tuple[
    list[tuple[float, float, int, float]],
    dict[tuple[float, int], float],
    dict[tuple[float, int], float],
    dict[str, list[tuple[float, float, int, float]]],
    set[tuple[float, int]],
    SoftNotes,
    float,
]:
    """Run the model once per full-mix file and reuse it for all three lines.

    Returns the notes, how surely the model hears each struck, how likely each is
    no echo of another (:mod:`app.played_notes`), the three lines, bass and tune
    with every note as often as it is struck (:mod:`app.bass_strikes`,
    :mod:`app.tune_strikes`), the places of the notes that tune and bass were made of, the soft notes that may
    be played too (:mod:`app.faint_notes`), and how long the audio is. All times are those of
    the audio at standard pitch, which :func:`_events_from_notes` turns back.
    """
    global _mix_cache
    try:
        info = path.stat()
    except OSError as exc:
        raise NoteModelError("The audio could not be read for note detection.") from exc
    key = (str(path.resolve()), info.st_mtime_ns, info.st_size, cents)
    with _mix_cache_lock:
        if _mix_cache is not None and _mix_cache[0] == key:
            return _mix_cache[1]
    audio = _read_audio(path, cents)
    duration = audio.shape[0] / SAMPLE_RATE
    rms = float(np.sqrt(np.mean(np.square(audio, dtype=np.float64)))) if audio.size else 0.0
    if audio.size < SAMPLE_RATE // 4 or rms <= 1e-5:
        heard: Any = ([], {}, {}, split_mix_lines([]), {}, SoftNotes([], np.zeros(0), note_tones(audio, [])), duration)
    else:
        audio = _loud_enough(audio)
        heard = _heard_in(audio, "mix")
        if is_single_line(heard[0], heard[2]):
            # No drum hides a voice or an instrument alone. Without its short and noisy sides it is only harder to hear.
            heard = _heard_in(audio, "alone")
        heard = (*heard, duration)
    with _mix_cache_lock:
        _mix_cache = (key, heard)
    return heard


# ---------------------------------------------------------------------------
# Detector with the same result contract as app.pitch_transcription


def _read_audio(path: Path, cents: float = 0.0) -> np.ndarray:
    """The audio as the model hears it: mono, and in standard tuning when it lies ``cents`` beside it."""
    import soundfile as sf

    try:
        samples, rate = sf.read(str(path), dtype="float32", always_2d=True)
    except Exception as exc:
        raise NoteModelError("The audio could not be read for note detection.") from exc
    if not np.all(np.isfinite(samples)):
        raise NoteModelError("The audio contains invalid samples.")
    if samples.shape[0] / rate > _MAX_DURATION_SECONDS:
        raise NoteModelError("The audio is longer than note detection supports.")
    mono = one_channel(samples, rate)
    return at_standard_pitch(mono, rate, SAMPLE_RATE, cents).astype(np.float32, copy=False)


#: A recording whose loudest moment lies below this (-20 dB) was made too quietly, and is raised to _USUAL_PEAK.
_QUIET_PEAK, _USUAL_PEAK, _MOST_GAIN = 0.1, 0.5, 100.0


def _loud_enough(audio: np.ndarray) -> np.ndarray:
    """A very quiet recording, as from across a room, at a usual level; any other one as it is.

    Some of what tells struck notes apart is measured on absolute loudness. Only whole
    recordings are raised: a stem that is nearly silent holds what leaked into it.
    """
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if not 0.0 < peak < _QUIET_PEAK:
        return audio
    return audio * np.float32(min(_MOST_GAIN, _USUAL_PEAK / peak))


def mix_as_heard(path: Path, cents: float = 0.0) -> np.ndarray:
    """A whole recording as its notes were detected in it: mono, 22,050 Hz, at standard pitch and loud enough."""
    return _loud_enough(_read_audio(path, cents))


def transcribe_notes(
    audio_path: Path | str, *, source_kind: str, cents: float = 0.0, algorithm_version: str = NOTE_MODEL_VERSION
) -> dict[str, Any]:
    """Detect notes on one separated stem and return raw pitched events.

    ``cents`` is how far the recording lies beside standard tuning (:mod:`app.recording_tuning`).
    """
    if source_kind not in _SOURCE_SETTINGS:
        raise NoteModelError("The note model only runs on the vocal, bass and accompaniment stems.")
    settings = _SOURCE_SETTINGS[source_kind]
    audio = _read_audio(Path(audio_path), cents)
    warnings: list[str] = []
    rms = float(np.sqrt(np.mean(np.square(audio, dtype=np.float64)))) if audio.size else 0.0
    diagnostics: dict[str, Any] = {
        "model": {
            "version": algorithm_version,
            "sha256": MODEL_SHA256,
            "sampleRate": SAMPLE_RATE,
            "minHz": settings["min_hz"],
            "maxHz": settings["max_hz"],
            "onsetThreshold": settings["onset"],
            "frameThreshold": settings["frame"],
            "minNoteMs": settings["min_ms"],
            "oneLine": settings["one_line"],
            "struckAgain": settings["struck_again"],
            "tuningCents": cents,
        },
        "eventing": {"eventEvidence": []},
    }
    if audio.size < SAMPLE_RATE // 4 or rms <= 1e-5:
        warnings.append("The stem is silent or too quiet for note detection.")
        return {"algorithmVersion": algorithm_version, "sourceKind": source_kind, "events": [], "warnings": warnings, "diagnostics": diagnostics}

    activations = model_activations(audio)
    notes = _decoded(activations, settings, audio)
    detected, heard = len(notes), notes
    struck, surely = struck_strengths(notes, activations), settings["struck_again"]
    echoes: set[tuple[float, int]] = set()
    soft: list[tuple[float, float, int, float]] = []
    chances: dict[tuple[float, int], float] = {}
    if source_kind in _JUDGED_AS:
        faintly = {**FAINT_SETTINGS, "min_hz": settings["min_hz"], "max_hz": settings["max_hz"]}
        possible = not_heard_before(_decoded(activations, faintly, audio), notes)
        both, times = {**struck, **struck_strengths(possible, activations)}, _frame_times(activations["onset"].shape[0])
        chances, likely = played_chances(notes, possible, both, activations, times, audio, sound=_JUDGED_AS[source_kind])
    if chances and source_kind == "vocals":
        maybe = {(note[0], note[2]): float(chance) for note, chance in zip(possible, likely) if chance >= POSSIBLE_CHANCE}
        whole = join_held_notes(notes, chances, LEAST_PLAYED)
        joined = detected - len(whole)
        notes = sung_line([*notes, *(note for note in possible if (note[0], note[2]) in maybe)], {**chances, **maybe})
        soft = [note for note in notes if (note[0], note[2]) in maybe]
        if left_out := len(whole) + len(soft) - len(notes):
            warnings.append(f"{left_out} note(s) were left out: they sound together with the line, or are probably not sung.")
    else:
        if chances:
            struck, surely = chances, LEAST_PLAYED
            echoes = {place for place, chance in chances.items() if chance < LEAST_PLAYED}
            soft = [note for note, chance in zip(possible, likely) if chance >= SOFT_CHANCE]
        notes = join_held_notes(notes, struck, surely)
        joined = detected - len(notes)
        notes = among(notes, soft) if soft else notes
    if settings["one_line"] and not (chances and source_kind == "vocals"):
        notes = one_line(notes)
        if detected - joined > len(notes):
            warnings.append(
                f"{detected - joined - len(notes)} overlapping note(s) were left out so the {source_kind} reads as one line."
            )
    if source_kind == "bass":
        notes, _above = with_deep_notes(notes, heard, audio)
    if len(notes) > _MAX_NOTES_PER_SOURCE:
        # An echo goes before a note that is played.
        strongest = sorted(notes, key=lambda note: ((note[0], note[2]) in echoes, -note[3]))[:_MAX_NOTES_PER_SOURCE]
        warnings.append(
            f"The {source_kind} stem gave {len(notes)} notes; the {_MAX_NOTES_PER_SOURCE} strongest are kept."
        )
        notes = sorted(strongest, key=lambda note: (note[0], note[2]))
    if not settings["one_line"]:
        warnings.append("Chords in the accompaniment are kept as several notes at once; the voicing needs review.")
        if marked := sum((note[0], note[2]) in echoes for note in notes):
            warnings.append(
                f"{marked} note(s) are probably overtones or echoes of others. They are marked, and the score leaves them out."
            )

    strays = far_below_the_voice(notes) if source_kind == "vocals" else set()
    if strays:
        warnings.append(
            f"{len(strays)} note(s) lie far below the voice around them. They are marked, and the score leaves them out."
        )
    duration = audio.shape[0] / SAMPLE_RATE
    events, evidence = _events_from_notes(
        notes, source_kind, duration, echoes=echoes, strays=strays, soft={(note[0], note[2]) for note in soft},
        played={**chances, **{(note[0], note[2]): float(chance) for note, chance in zip(possible, likely)}} if chances else None,
        cents=cents,
    )
    diagnostics["eventing"]["eventEvidence"] = evidence
    diagnostics["model"].update(detectedNotes=detected, joinedNotes=joined, faintNotes=len(soft), keptNotes=len(events))
    if not events:
        warnings.append("No notes passed the note model's thresholds on this stem.")
    return {"algorithmVersion": algorithm_version, "sourceKind": source_kind, "events": events, "warnings": warnings, "diagnostics": diagnostics}


def _events_from_notes(
    notes: list[tuple[float, float, int, float]],
    source_kind: str,
    duration: float,
    *,
    echoes: Collection[tuple[float, int]] = (),
    strays: Collection[tuple[float, int]] = (),
    soft: Collection[tuple[float, int]] = (),
    played: Mapping[tuple[float, int], float] | None = None,
    belongs: Mapping[tuple[float, int], float | None] = {},  # noqa: B006
    missed: Mapping[tuple[float, int], float] = {},  # noqa: B006
    cents: float = 0.0,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Raw events in the time of the recording, from notes in the time of the audio the model heard.

    ``played`` says how likely each note was played, for the lines that are judged (:mod:`app.played_notes`), and ``belongs``
    how likely a note of the melody or the bass is one of that line, where that is known. ``missed`` holds the same for notes
    that are only known from the strikes around theirs.
    """
    events = []
    evidence = []
    seconds = pace(cents)
    for index, (start, end, midi, amplitude) in enumerate(notes):
        if not 0 <= midi <= 127:
            continue
        event_id = f"p{index + 1:06d}"
        event_warnings = ["This note has a weak model activation."] if amplitude < 0.45 else []
        if (start, midi) in soft:
            event_warnings = [SOFT_WARNING]
        if (start, midi) in echoes:
            event_warnings.append(ECHO_WARNING)
        if (start, midi) in strays:
            event_warnings.append(STRAY_WARNING)
        chance = (played or {}).get((start, midi))
        of_line = belongs.get((start, midi))
        # Where a line was chosen by all looks, they know better which of its notes are right.
        if of_line is not None:
            doubtful = of_line < LINE_DOUBT_BELOW[source_kind]
        else:
            best = missed.get((start, midi), chance)
            doubtful = best is not None and best < DOUBT_BELOW.get(source_kind, _DOUBT_BELOW)
        if doubtful:
            event_warnings.append(DOUBT_WARNING)
        # The chord symbols count a note by its played chance. One that is copied from other chords says nothing new to them.
        known = {PLAYED_CHANCE: chance, LINE_CHANCE: of_line, MISSED_CHANCE: missed.get((start, midi))}
        known = {name: round(float(value), 3) for name, value in known.items() if value is not None}
        events.append(
            {
                "id": event_id,
                "sourceKind": source_kind,
                "startSeconds": round(start * seconds, 4),
                "endSeconds": round(min(duration, max(end, start + 0.02)) * seconds, 4),
                "midiNote": int(midi),
                "midiPitch": float(midi),
                "frequencyHz": float(440.0 * 2 ** ((midi - 69) / 12)),
                "noteName": f"{_NOTE_NAMES[midi % 12]}{midi // 12 - 1}",
                "confidence": round(amplitude, 4),
                "velocity": int(min(127, max(1, round(1 + 126 * math.sqrt(amplitude))))),
                "warnings": event_warnings,
                **({"rawFeatureSummary": known} if known else {}),
            }
        )
        evidence.append({"eventId": event_id, "modelActivation": round(amplitude, 4)})
    return events, evidence


#: Marks a chord note, of a full mix or an accompaniment stem, that is probably no note of its own. The score leaves such notes out.
ECHO_WARNING = "This is probably an overtone or an echo of another note, not a note that is played."

#: Marks a note that may well be wrong, so that a musician checks it first.
DOUBT_WARNING = "This note was heard, but it is not sure that it was played."
#: Under which chance of being played a note is doubtful: where about one note in four is not as it was played. The tune
#: and the bass of a mix are also picked by what comes before and after, so more of their less likely notes are right.
_DOUBT_BELOW = 0.8
DOUBT_BELOW = {"mix_melody": 0.4, "mix_bass": 0.4}
PLAYED_CHANCE = "playedChance"
#: The same by how likely a note of the melody or the bass of a mix belongs to that line, where all looks chose it.
LINE_DOUBT_BELOW = {"mix_melody": 0.6, "mix_bass": 0.6}
LINE_CHANCE = "lineChance"
#: How likely a note is played that the strikes around its own have and that was missed in it.
MISSED_CHANCE = "missedChance"
#: Where no chance is known, a note that the model hears this faintly is doubtful. In the tune and the bass of a mix
#: such a note repeats one that was heard, and the faint ones are right as often as the others.
_DOUBT_BELOW_LOUDNESS = 0.5


def is_doubtful(event: Mapping[str, Any]) -> bool:
    """Whether a raw note event may well be no note that was played."""
    if DOUBT_WARNING in event.get("warnings", ()):
        return True
    if PLAYED_CHANCE in event.get("rawFeatureSummary", {}) or event.get("sourceKind") in DOUBT_BELOW:
        return False
    return event["confidence"] < _DOUBT_BELOW_LOUDNESS


#: Marks a note of the vocal stem that is probably another instrument. The score leaves it out too.
STRAY_WARNING = "This lies far below the voice around it and is probably another instrument, not a sung note."

_MIX_LINE_WARNINGS = {
    "mix_melody": (
        "Without separated stems, the melody is the likeliest tune among the notes of the full mix, "
        "judged by loudness, length, attack, tone and how it moves. Notes of other instruments can still appear in it."
    ),
    "mix_bass": (
        "Without separated stems, the bass line is the lowest line of the full mix: the lowest "
        "note at or below E3 wherever notes overlap. Low chord notes can appear in it."
    ),
    "mix_chords": (
        "Without separated stems, the chords line holds every other note heard in the full mix; "
        "voicings mix several instruments and need review. Notes that are probably overtones or echoes "
        "of others are marked, and the score leaves them out."
    ),
}


def transcribe_mix_lines(
    audio_path: Path | str, *, cents: float = 0.0, algorithm_version: str = NOTE_MODEL_VERSION
) -> list[dict[str, Any]]:
    """Detect notes in the full mix once and return the three estimated lines; ``cents`` as in :func:`transcribe_notes`."""
    notes, struck, chances, heard, in_lines, soft, duration = _full_mix_notes(Path(audio_path), cents)
    alone = is_single_line(notes, chances)
    added: dict[str, set[tuple[float, int]]] = {}  # the soft notes of every line
    missed = {} if alone else {(note[0], note[2]): chance for note, chance in soft.missed}
    if alone:
        # Vibrato breaks a held note into pieces, here as in any melody.
        line = single_line(join_held_notes(notes, struck, MIX_STRUCK_AGAIN["mix_melody"]), chances)
        kept = {(note[0], note[2]) for note in line}
        # Nothing accompanies the line, so what else was heard is its own echo.
        rest = [note for note in notes if (note[0], note[2]) not in kept]
        low = is_bass(line)
        lines = {"mix_melody": [] if low else line, "mix_bass": line if low else [], "mix_chords": rest}
        echoes = {(note[0], note[2]) for note in rest}
    else:
        faint = [
            note for note, chance in zip(soft.notes, soft.chances)
            if chance >= SOFT_CHANCE and (note[0], note[2]) not in in_lines and (note[0], note[2]) not in missed
        ]
        heard_first = {(note[0], note[2]) for note in notes}
        faint += [note for note, _chance in soft.missed if (note[0], note[2]) not in heard_first]
        added = {
            kind: in_lines.keys() & {(note[0], note[2]) for note in soft.notes} & {(note[0], note[2]) for note in heard[kind]}
            for kind in ("mix_melody", "mix_bass")
        }
        added["mix_chords"] = {(note[0], note[2]) for note in faint}
        # A chord note heard again while it still sounds goes on; it is not struck.
        lines = {**heard, "mix_chords": among(join_held_notes(heard["mix_chords"], {**chances, **missed}, LEAST_PLAYED), faint)}
        echoes = {place for place, chance in chances.items() if chance < LEAST_PLAYED and place not in missed}
    played = {**chances, **{(note[0], note[2]): float(chance) for note, chance in zip(soft.notes, soft.chances)}}
    results = []
    kept_total = 0
    for source_kind in MIX_LINE_KINDS:
        line_notes = lines[source_kind]
        warnings = [SINGLE_LINE_NOTE if alone else _MIX_LINE_WARNINGS[source_kind]]
        # The chords line comes last and gets what the score has room for.
        limit = min(_MAX_NOTES_PER_SOURCE, max(0, _MAX_MIX_NOTES - kept_total))
        if len(line_notes) > limit:
            warnings.append(
                f"The {source_kind.replace('mix_', '')} line gave {len(line_notes)} notes; "
                f"the {limit} strongest are kept."
            )
            line_notes = sorted(
                # An echo goes before a note that is played.
                sorted(line_notes, key=lambda note: ((note[0], note[2]) in echoes, -note[3]))[:limit],
                key=lambda note: (note[0], note[2]),
            )
        kept_total += len(line_notes)
        events, evidence = _events_from_notes(
            line_notes, source_kind, duration, echoes=echoes if source_kind == "mix_chords" else (),
            soft=added.get(source_kind, ()), played=played, missed=missed if source_kind == "mix_chords" else {}, belongs={} if alone or source_kind == "mix_chords" else in_lines, cents=cents,
        )
        if not events and not alone:
            warnings.append("No notes passed the note model's thresholds for this line of the mix.")
        results.append(
            {
                "algorithmVersion": algorithm_version,
                "sourceKind": source_kind,
                "events": events,
                "warnings": warnings,
                "diagnostics": {
                    "model": {
                        "version": algorithm_version,
                        "sha256": MODEL_SHA256,
                        "sampleRate": SAMPLE_RATE,
                        "minHz": _MIX_SETTINGS["min_hz"],
                        "maxHz": _MIX_SETTINGS["max_hz"],
                        "onsetThreshold": _MIX_SETTINGS["onset"],
                        "frameThreshold": _MIX_SETTINGS["frame"],
                        "minNoteMs": _MIX_SETTINGS["min_ms"],
                        "oneLine": source_kind != "mix_chords",
                        "tuningCents": cents,
                        "detectedNotes": len(notes),
                        "faintNotes": len(added.get(source_kind, ())),
                        "keptNotes": len(events),
                    },
                    "eventing": {"eventEvidence": evidence},
                },
            }
        )
    return results


__all__ = [
    "ECHO_WARNING",
    "STRAY_WARNING",
    "MIX_BASS_MAX_MIDI",
    "MIX_LINE_KINDS",
    "MIX_MELODY_MIN_MIDI",
    "MODEL_SOURCE_KINDS",
    "NOTE_MODEL_VERSION",
    "NoteModelError",
    "activations_to_notes",
    "far_below_the_voice",
    "hear_chords",
    "melody_candidates",
    "model_activations",
    "note_model_available",
    "one_line",
    "mix_as_heard",
    "split_mix_lines",
    "transcribe_mix_lines",
    "transcribe_notes",
]
