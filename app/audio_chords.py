"""Chord recognition straight from the audio.

The first harmony pass names chords from the notes a single-line pitch tracker
found, which leaves most of a real recording without a chord. This module
listens to the sound instead:

- a pitch-class profile (chroma) is taken on every beat of the score's beat
  grid, from the separated accompaniment and bass stems when they exist and
  from the harmonic part of the full mix otherwise;
- where the accompaniment stems fall quiet, the full mix takes over, so a verse
  carried by voice and drums still gets its implied harmony, at lower weight;
- the notes heard by the transcription are read as well: how long each pitch
  class sounds in a beat, without overtones struck together with their note and
  with little weight for the melody, which often leaves the chord. They say
  which third a chord really has where the sound alone is unclear;
- each beat is compared with major and minor triads on all twelve roots and
  with "no chord"; the bass supports the root, and at half that weight the
  fifth, so a bass line moving between root and fifth stays on one chord;
  triads inside the recording's overall scale get a small preference;
- one path through the beats is chosen that changes chord mainly on bar lines
  and half bars; a single beat whose stem evidence clearly names another
  chord, with the bass on its root, then takes that chord, so one-beat chords
  survive. In 6/8 and 12/8 every beat is split in two, so the path
  walks in eighth notes and the half bar falls on a dotted quarter (the
  second of 6/8, the third of 12/8); a segment's ``beats`` then counts eighths.

Results are broad on purpose: major, minor, or no chord, and a seventh
(``7``, ``maj7``, ``m7``) only where it is clear through the whole chord. The
separated accompaniment has to sound it at least three quarters as loud as the
triad's weakest tone and well above the other seventh and every other note
outside the chord; or, for the minor seventh, the transcribed notes other than
the melody have to hold it at least 0.4 times as much as the triad's middle
tone and one and a half times as much as any other note outside the chord.
A chord without any third is written as such (``C5``), in songs that use them
(:mod:`app.power_chords`). Suspensions and extensions are not claimed; the bass after a slash is added later
(:mod:`app.slash_chords`). Every segment carries a
confidence, and weak segments are left unnamed rather than guessed.

Recognition needs numpy and librosa, which the application already depends
on. Artifact reading and validation use the standard library only.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
import stat
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from app.chord_chances import chord_log_chances, order_gains
from app.chord_sevenths import HeardNote, Triad, seventh_names
from app.key_changes import key_parts
from app.power_chords import power_chords
from app.walking_chords import KINDS, MOST_SEVENTHS, STATES, read_chords, roots_are_missing, sevenths_of

AUDIO_CHORDS_VERSION = "audio-chords-v22"
AUDIO_CHORDS_SCHEMA_VERSION = 1
AUDIO_CHORDS_ARTIFACT_TYPE = "popex-audio-chords"
AUDIO_CHORDS_DIRECTORY = "chords"
ANALYSIS_SAMPLE_RATE = 22050

EVIDENCE_SOURCES = frozenset({"stems+mix", "stems", "mix"})
_HPSS_BLOCK_FRAMES, _HPSS_WINDOW, _HPSS_HOP = 1024, 2048, 512
_HOP_LENGTH = 2048
_BINS_PER_OCTAVE = 36
_MEDIAN_BINS, _HARMONIC_MARGIN = 31, 3.0
_BASS_WEIGHT = 0.5
# A bass on a chord's fifth (the usual root-fifth bass line) supports that chord
# at this share of a bass on its root, so the fifth does not read as a new chord.
_BASS_FIFTH_SHARE = 0.5
_SCALE_BONUS = 0.15
# The transcribed notes hold most thirds, so the scale has less to settle.
_SCALE_BONUS_WITH_NOTES = 0.08
# Diminished chords are rare, so one has to be heard more clearly than its neighbours.
_DIMINISHED_COST = 0.12
_STEM_FULL_WEIGHT_LEVEL = 0.25  # stem energy, relative to its median, that earns full trust
_SILENCE_RMS = 1e-4
# Real chords never give a clean triad profile, so "no chord" must clearly beat
# every triad before it is chosen from the pitch-class profile alone.
_NO_CHORD_PENALTY = 0.7
# A beat whose sound is mostly percussive (a drum-only bar) carries no chord.
_MIN_HARMONIC_SHARE = 0.2
_BETA = 6.0
# With the transcribed notes as a second witness the evidence is about twice as
# large, so each part counts for less against the cost of a change.
_BETA_WITH_NOTES = 5.0
_NOTE_WEIGHT = 1.25
_NOTE_MELODY_WEIGHT = 0.2
_MELODY_NOTE_KINDS = frozenset({"vocals", "mix_melody", "full_mix"})
_LINES_OF_NOTES = (frozenset({"other", "mix_chords"}), _MELODY_NOTE_KINDS, frozenset({"bass", "mix_bass"}))
_OVERTONE_STEPS = frozenset({12, 19, 24, 28, 31})
_OVERTONE_SHARE = 0.75
_OVERTONE_NEAR_SECONDS = 0.05
# A minor seventh from the notes: its share of the triad's middle tone, and how
# much more of it there must be than of any other note outside the chord.
_NOTE_SEVENTH_SHARE = 0.4
_NOTE_SEVENTH_CONTRAST = 1.5
# Cost of changing chord on a bar line, on the half bar, and anywhere else.
_CHANGE_COST = (1.5, 2.5, 3.0)
# With notes, the learned chances of every chord (app/chord_chances.py) join this
# comparison of shapes, which counts this much beside them, in log odds. A change
# is then paid in log odds too.
_SHAPE_WEIGHT = 2.0
_LEARNED_CHANGE_COST = (0.8, 2.2, 2.8)
# After the path is chosen, a beat heard mostly from the separated stems whose
# own evidence prefers another chord by at least this much (in emission
# score), with the bass on that chord's root, takes that chord, so a chord
# that lasts one beat (a push on beat 4, one chord per beat) is not smoothed
# away. The full mix is not trusted this far: a sung melody moves every beat.
_BEAT_OVERRIDE_MARGIN = 0.45
MIN_NAMED_CONFIDENCE = 0.4
# What a chord could be instead: so many of the next likely ones are kept with it.
_OTHERS_KEPT = 3
# A seventh is written only when, over the whole chord, the accompaniment stem's
# seventh is at least this share of the weakest triad tone (overtones of a plain
# triad reach about half), and this many times louder than the other seventh and
# than any other note outside the chord.
_SEVENTH_SHARE = 0.75
_SEVENTH_CONTRAST = 1.6
_SEVENTH_MIN_BEATS = 2
# In 6/8, a seventh may be named on one dotted-quarter beat (three eighths).
_COMPOUND_SEVENTH_MIN_STEPS = 3
_SEVENTH_MIN_STEM_SHARE = 0.5
_MIN_BEATS = 4
_MAX_BEATS = 20000
_MAX_SEGMENTS = 20000
_MAX_ARTIFACT_BYTES = 8 * 1024 * 1024

_SHARP_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
_FLAT_NAMES = ("C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B")
_FLAT_MAJOR_TONICS = frozenset({5, 10, 3, 8, 1})  # F, Bb, Eb, Ab, Db
_MAJOR_STEPS = (0, 2, 4, 5, 7, 9, 11)
_TRIADS = (("maj", (0, 4, 7)), ("min", (0, 3, 7)), ("dim", (0, 3, 6)))
_QUALITY_NAMES = {"maj": "", "min": "m", "dim": "dim"}
_SYMBOL_RE = re.compile(r"[A-G](?:#|b)?(?:m7b5|m7|m|maj7|7|dim|5)?\Z")
_SEGMENT_ID_RE = re.compile(r"c[0-9]{6}\Z")
_FILE_RE = re.compile(r"audio-chords\.[0-9a-f]{16}\.json\Z")


class AudioChordsError(RuntimeError):
    """Chord recognition or its saved result could not be used."""


# ---------------------------------------------------------------------------
# Recognition


def load_audio(path: str | os.PathLike[str]) -> Any:
    """Read one audio file as mono float32 at the analysis sample rate."""
    import librosa
    import numpy as np

    from app.mono_audio import read_mono

    try:
        mono, sample_rate = read_mono(path)
    except Exception as exc:  # soundfile raises several unrelated types
        raise AudioChordsError("An audio file could not be read for chord recognition.") from exc
    if not np.all(np.isfinite(mono)):
        raise AudioChordsError("An audio file contains non-finite samples.")
    if sample_rate != ANALYSIS_SAMPLE_RATE:
        mono = librosa.resample(mono, orig_sr=sample_rate, target_sr=ANALYSIS_SAMPLE_RATE)
    return mono.astype("float32", copy=False)


def _harmonic_and_percussive(mix: Any) -> tuple[Any, Any]:
    """The same as ``librosa.effects.hpss(mix, margin=3.0)``, on all processor cores.

    Nearly all of its time goes into two median filters, one along time and one
    along frequency. Everything is done a stretch of time at a time, so that a long
    recording needs little more memory than the recording itself.
    """
    import librosa
    import numpy as np
    from scipy.ndimage import median_filter

    window = librosa.filters.get_window("hann", _HPSS_WINDOW, fftbins=True)
    length, half = mix.shape[-1], _HPSS_WINDOW // 2
    frames = 1 + length // _HPSS_HOP
    written = min(frames, math.ceil((length + 2 * half) / _HPSS_HOP))
    around = _MEDIAN_BINS // 2

    def spectrum_of(first: int, last: int) -> Any:
        """``librosa.stft(mix)[:, first:last]``; the recording starts and ends in silence."""
        start, stop = first * _HPSS_HOP - half, (last - 1) * _HPSS_HOP + half
        piece = np.pad(mix[max(0, start) : stop], (max(0, -start), max(0, stop - length)))
        return librosa.stft(piece, n_fft=_HPSS_WINDOW, hop_length=_HPSS_HOP, center=False)

    def apart(first: int) -> list[Any]:
        """The sound of both parts in a stretch of time, frame by frame. What surrounds it is read too, as the median
        along time needs it."""
        last, before = min(first + _HPSS_BLOCK_FRAMES, frames), max(0, first - around)
        spectrum = spectrum_of(before, min(frames, last + around))
        level = np.abs(spectrum)
        inside = slice(first - before, last - before)
        steady = median_filter(level, size=(1, _MEDIAN_BINS), mode="reflect")[:, inside]
        sudden = median_filter(level[:, inside], size=(_MEDIAN_BINS, 1), mode="reflect")
        level, phase = librosa.magphase(spectrum[:, inside])
        sounds = []
        for wanted, other in ((steady, sudden), (sudden, steady)):
            mask = librosa.util.softmask(wanted, other * _HARMONIC_MARGIN, power=2.0, split_zeros=False)
            kept = ((level * mask) * phase).astype(spectrum.dtype, copy=False)
            sounds.append(window * np.fft.irfft(kept, n=_HPSS_WINDOW, axis=0).T)
        return sounds

    parts = [np.zeros(length + 2 * half + _HPSS_WINDOW, dtype=mix.dtype) for _ in range(2)]
    workers = max(1, min(8, os.cpu_count() or 1))
    firsts = range(0, written, _HPSS_BLOCK_FRAMES)
    with ThreadPoolExecutor(workers) as pool:
        for some in range(0, len(firsts), workers):  # no more stretches wait to be added than are worked on
            for first, sounds in zip(firsts[some : some + workers], pool.map(apart, firsts[some : some + workers])):
                for part, sound in zip(parts, sounds):
                    for frame, samples in enumerate(sound[: written - first], start=first):
                        part[frame * _HPSS_HOP : frame * _HPSS_HOP + _HPSS_WINDOW] += samples
    weight = librosa.filters.window_sumsquare(
        window="hann", n_frames=written, n_fft=_HPSS_WINDOW, hop_length=_HPSS_HOP, dtype=mix.dtype
    )
    weight = librosa.util.fix_length(weight[half:], size=length)
    weight[weight <= librosa.util.tiny(weight)] = 1.0
    harmonic, percussive = (part[half : half + length] / weight for part in parts)
    return harmonic, percussive


def _features(signal: Any, bass_signal: Any, cents: float = 0.0) -> tuple[Any, Any, Any]:
    """Frame-level treble chroma, bass chroma and loudness, on the semitones of the recording."""
    import librosa

    from app.analysis import _tuning

    def semitones(sound: Any, lowest: str, octaves: int, tuning: float) -> Any:
        return librosa.feature.chroma_cqt(
            y=sound,
            sr=ANALYSIS_SAMPLE_RATE,
            hop_length=_HOP_LENGTH,
            fmin=librosa.note_to_hz(lowest),
            n_octaves=octaves,
            bins_per_octave=_BINS_PER_OCTAVE,
            tuning=tuning,
        )

    # Close to standard tuning each signal is measured by itself, as librosa would, but in little memory.
    own = lambda sound: _tuning(sound, ANALYSIS_SAMPLE_RATE, _BINS_PER_OCTAVE)  # noqa: E731
    tuning = cents / 100.0 * _BINS_PER_OCTAVE / 12.0 if cents else own(signal)
    treble = semitones(signal, "C2", 5, tuning)
    bass = semitones(bass_signal, "C1", 2, tuning if cents or bass_signal is signal else own(bass_signal))
    loudness = librosa.feature.rms(y=signal, frame_length=2 * _HOP_LENGTH, hop_length=_HOP_LENGTH)[0]
    return treble, bass, loudness


def _per_beat(matrix: Any, frame_times: Any, edges: Sequence[tuple[float, float]], reducer: Any) -> Any:
    import numpy as np

    rows = []
    for start, end in edges:
        low, high = np.searchsorted(frame_times, [start, end])
        low = min(int(low), matrix.shape[-1] - 1)
        high = max(int(high), low + 1)
        rows.append(reducer(matrix[..., low:high], axis=-1))
    return np.asarray(rows, dtype=float)


def _note_profile(
    notes: Sequence[tuple[float, float, int, float, str]], edges: Sequence[tuple[float, float]], *, melody: float
) -> Any:
    """How much of each beat every pitch class sounds in the transcribed notes.

    ``notes`` are ``(start, end, midi, confidence, source kind)``; ``melody``
    is the weight of the melody's notes.
    """
    import numpy as np

    ordered = sorted(notes)
    starts = np.asarray([note[0] for note in ordered], dtype=float)
    beat_starts = np.asarray([edge[0] for edge in edges])
    beat_ends = np.asarray([edge[1] for edge in edges])
    profile = np.zeros((len(edges), 12))
    for start, end, midi, confidence, kind in ordered:
        low, high = np.searchsorted(starts, (start - _OVERTONE_NEAR_SECONDS, start + _OVERTONE_NEAR_SECONDS))
        if any(
            midi - other[2] in _OVERTONE_STEPS and confidence < _OVERTONE_SHARE * other[3]
            for other in ordered[low:high]
        ):
            continue
        weight = melody if kind in _MELODY_NOTE_KINDS else 1.0
        first, last = int(np.searchsorted(beat_ends, start, "right")), int(np.searchsorted(beat_starts, end, "left"))
        for beat in range(first, last):
            shared = min(end, beat_ends[beat]) - max(start, beat_starts[beat])
            profile[beat, midi % 12] += weight * confidence * max(0.0, shared) / (beat_ends[beat] - beat_starts[beat])
    return profile


def _key_spans(
    notes: Sequence[tuple[float, float, int, float, str]] | None, edges: Sequence[tuple[float, float]], position: Any
) -> list[tuple[int, int]]:
    """The beats that share one key, first and end, by the transcribed notes (:mod:`app.key_changes`)."""
    import numpy as np

    whole = [(0, len(edges))]
    bars = np.flatnonzero(np.asarray(position) == 0)
    if not notes or not len(bars):
        return whole
    parts = key_parts(np.add.reduceat(_note_profile(notes, edges, melody=1.0), bars, axis=0))
    if len(parts) < 2:
        return whole
    starts = [0, *(int(bars[bar]) for bar, _signature in parts[1:])]
    return list(zip(starts, [*starts[1:], len(edges)]))


def _notes_hold_minor_seventh(profile: Any, root: int, quality: str) -> bool:
    """Whether the notes under a chord (melody left out) clearly hold its minor seventh."""
    triad = {(root + step) % 12 for step in dict(_TRIADS)[quality]}
    seventh = (root + 10) % 12
    level = float(profile[seventh])
    middle = sorted(float(profile[tone]) for tone in triad)[1]
    others = max(float(profile[pc]) for pc in range(12) if pc not in triad and pc != seventh)
    return middle > 0 and level >= _NOTE_SEVENTH_SHARE * middle and level >= _NOTE_SEVENTH_CONTRAST * others


def _unit_rows(matrix: Any) -> Any:
    import numpy as np

    return matrix / (np.linalg.norm(matrix, axis=1, keepdims=True) + 1e-9)


def _seventh_suffix(profile: Any, root: int, quality: str) -> str:
    """``"7"``, ``"maj7"`` or ``""`` for a major triad, ``"7"`` or ``""`` for a minor one.

    ``profile`` is the accompaniment's mean pitch-class profile over the chord.
    """
    third = 4 if quality == "maj" else 3
    triad = {(root + step) % 12 for step in (0, third, 7)}
    floor = min(float(profile[tone]) for tone in triad)
    minor_seventh, major_seventh = (root + 10) % 12, (root + 11) % 12
    others = [pc for pc in range(12) if pc not in triad and pc not in (minor_seventh, major_seventh)]
    loudest_other = max(float(profile[pc]) for pc in others)
    options = [("7", minor_seventh, major_seventh)]
    if quality == "maj":
        options.append(("maj7", major_seventh, minor_seventh))
    for suffix, tone, rival in options:
        level = float(profile[tone])
        if (
            floor > 0
            and level >= _SEVENTH_SHARE * floor
            and level >= _SEVENTH_CONTRAST * float(profile[rival])
            and level >= _SEVENTH_CONTRAST * loudest_other
        ):
            return suffix
    return ""


def _sound_per_beat(signal: Any, bass_signal: Any, edges: list[tuple[float, float]], cents: float) -> tuple[Any, Any, Any]:
    """The pitch classes of the middle and of the bass, and the loudness, on every beat."""
    import librosa
    import numpy as np

    treble, low, loudness = _features(signal, bass_signal, cents)
    frame_times = librosa.frames_to_time(np.arange(treble.shape[1]), sr=ANALYSIS_SAMPLE_RATE, hop_length=_HOP_LENGTH)
    middle, bass = (_unit_rows(np.log1p(10.0 * _per_beat(heard, frame_times, edges, np.median))) for heard in (treble, low))
    return middle, bass, _per_beat(loudness[: treble.shape[1]], frame_times, edges, np.mean)


def note_witnesses(middle: Any, low: Any, notes: list[tuple[float, float, int, float, str]], edges: list[tuple[float, float]]) -> Any:
    """What :mod:`app.chord_chances` looks at: two kinds of sound and three lines of notes on every beat."""
    import numpy as np

    lines = [_note_profile([note for note in notes if note[4] in line], edges, melody=1.0) for line in _LINES_OF_NOTES]
    return np.stack([middle, low, *lines], axis=1)


def mix_sound(mix: Any, edges: list[tuple[float, float]]) -> tuple[Any, Any, Any]:
    """The two kinds of sound and the loudness of a full mix on every beat, for ``scripts/train_chord_chances.py``."""
    harmonic, _percussive = _harmonic_and_percussive(mix)
    return _sound_per_beat(harmonic, harmonic, edges, 0.0)


def recognize_chords(
    beat_times: Sequence[float],
    *,
    meter: int,
    places: Sequence[int] | None = None,
    mix: Any = None,
    accompaniment: Any = None,
    bass: Any = None,
    compound: bool = False,
    notes: Sequence[tuple[float, float, int, float, str]] | None = None,
    every_note: Sequence[HeardNote] | None = None,
    cents: float = 0.0,
) -> dict[str, Any]:
    """Name one chord, or none, for every beat and merge beats into segments.

    ``beat_times`` are the beat grid's times in seconds, starting on beat 1 of
    bar 1. ``places`` says which beat of its bar each one is, for music with
    bars of different lengths; without it every bar has ``meter`` beats. With ``compound`` (a 6/8 bar of three quarter-note beats, or a 12/8
    bar of six) every beat is split into two eighths, so a chord can change
    on a dotted quarter; each eighth then counts half as much as a beat. Audio arrays are mono float at :data:`ANALYSIS_SAMPLE_RATE`.
    ``accompaniment`` is the separated accompaniment stem (pass ``bass`` with
    it); ``mix`` is the full recording. At least one of them is required.
    ``notes`` are the transcribed notes as ``(start, end, midi, confidence,
    source kind)``; with them, thirds and minor sevenths are settled better.
    ``every_note`` are the same notes with the soft ones and what is known of each; with
    them :mod:`app.chord_sevenths` says which chords have a seventh.
    ``cents`` is how far the recording lies beside standard tuning, so chords and notes
    agree on the names of their pitches.
    """
    import librosa
    import numpy as np

    if isinstance(meter, bool) or not isinstance(meter, int) or not 1 <= meter <= 12:
        raise AudioChordsError("The meter for chord recognition is invalid.")
    times = [float(value) for value in beat_times]
    if not _MIN_BEATS + 1 <= len(times) <= _MAX_BEATS or any(
        not math.isfinite(value) for value in times
    ) or any(b <= a for a, b in zip(times, times[1:])):
        raise AudioChordsError("The beat grid for chord recognition is invalid.")
    if mix is None and accompaniment is None:
        raise AudioChordsError("Chord recognition needs the full mix or the accompaniment stem.")
    if accompaniment is not None and bass is None:
        raise AudioChordsError("The accompaniment stem must come with the bass stem.")

    if compound and meter not in (3, 6):
        raise AudioChordsError("Compound chord recognition needs bars of three or six beats.")
    steps_per_beat = 2 if compound else 1
    if compound:
        times = [
            value for a, b in zip(times, times[1:]) for value in (a, (a + b) / 2.0)
        ] + [times[-1]]
    meter_steps = meter * steps_per_beat
    edges = [(max(0.0, a), max(0.0, b)) for a, b in zip(times, times[1:])]
    edges = [(a, b) if b > a else (a, a + 1e-3) for a, b in edges]
    beat_count = len(edges)

    stem = None
    upper = None  # the accompaniment alone, without the bass line, for sevenths
    if accompaniment is not None:
        length = min(len(accompaniment), len(bass))
        stem = _sound_per_beat(accompaniment[:length] + bass[:length], bass[:length], edges, cents)
        upper = _sound_per_beat(accompaniment[:length], bass[:length], edges, cents)[0]
    full = None
    harmonic_share = None
    if mix is not None:
        harmonic, percussive = _harmonic_and_percussive(mix)
        full = _sound_per_beat(harmonic, harmonic, edges, cents)
        percussive_level = librosa.feature.rms(
            y=percussive, frame_length=2 * _HOP_LENGTH, hop_length=_HOP_LENGTH
        )[0]
        frame_times = librosa.frames_to_time(
            np.arange(len(percussive_level)), sr=ANALYSIS_SAMPLE_RATE, hop_length=_HOP_LENGTH
        )
        percussive_beats = _per_beat(percussive_level, frame_times, edges, np.mean)
        harmonic_share = full[2] / (full[2] + percussive_beats + 1e-12)

    states: list[tuple[int, str]] = [(root, quality) for root in range(12) for quality, _ in _TRIADS]
    templates = np.zeros((len(states), 12))
    for index, (root, quality) in enumerate(states):
        for tone in dict(_TRIADS)[quality]:
            templates[index, (root + tone) % 12] = 1.0
    templates = _unit_rows(templates)
    flat = np.full(12, 1.0 / math.sqrt(12.0))
    none_state = len(states)

    def emission(source: tuple[Any, Any, Any]) -> Any:
        treble, low, _ = source
        scores = np.zeros((beat_count, len(states) + 1))
        scores[:, : len(states)] = treble @ templates.T
        for index, (root, _) in enumerate(states):
            scores[:, index] += _BASS_WEIGHT * (low[:, root] + _BASS_FIFTH_SHARE * low[:, (root + 7) % 12])
        scores[:, none_state] = treble @ flat + _BASS_WEIGHT * (low @ flat) - _NO_CHORD_PENALTY
        return scores

    if stem is not None and full is not None:
        positive = stem[2][stem[2] > 0]
        reference_level = float(np.median(positive)) if positive.size else 0.0
        weight = (
            np.clip(stem[2] / (reference_level * _STEM_FULL_WEIGHT_LEVEL), 0.0, 1.0)
            if reference_level > 0
            else np.zeros(beat_count)
        )
        scores = weight[:, None] * emission(stem) + (1.0 - weight[:, None]) * emission(full)
        profile = weight[:, None] * stem[0] + (1.0 - weight[:, None]) * full[0]
        chosen_low = weight[:, None] * stem[1] + (1.0 - weight[:, None]) * full[1]
        loudness = np.maximum(stem[2], full[2])
        source_name = "stems+mix"
    else:
        chosen = stem if stem is not None else full
        weight = np.ones(beat_count) if stem is not None else np.zeros(beat_count)
        scores = emission(chosen)
        profile = chosen[0]
        chosen_low = chosen[1]
        loudness = chosen[2]
        source_name = "stems" if stem is not None else "mix"

    beta = _BETA
    chord_notes = None
    if notes:
        beta = _BETA_WITH_NOTES
        chord_notes = _note_profile(notes, edges, melody=0.0)
        heard = _unit_rows(np.sqrt(_note_profile(notes, edges, melody=_NOTE_MELODY_WEIGHT)))
        scores[:, : len(states)] += _NOTE_WEIGHT * (heard @ templates.T)
        scores[:, none_state] += _NOTE_WEIGHT * (heard @ flat)
    for index, (_root, quality) in enumerate(states):
        if quality == "dim":
            scores[:, index] -= _DIMINISHED_COST

    position = np.arange(beat_count) % meter_steps
    if places is not None and not compound:
        position = np.asarray(list(places)[:beat_count])

    # The scale of the song: the major-scale pitch set that holds the most
    # energy. A triad inside it gets a small preference, which settles major
    # against minor where the third is weak. A song that moves to another key
    # for good has one scale for each part.
    major = np.zeros(12)
    major[list(_MAJOR_STEPS)] = 1.0
    scale_tonic = None
    for start, end in _key_spans(notes, edges, position):
        level = profile[start:end].sum(axis=0)
        tonic = int(np.argmax([float(level @ np.roll(major, shift)) for shift in range(12)]))
        scale_tonic = tonic if scale_tonic is None else scale_tonic
        scale = {(tonic + step) % 12 for step in _MAJOR_STEPS}
        for index, (root, quality) in enumerate(states):
            if all((root + tone) % 12 in scale for tone in dict(_TRIADS)[quality]):
                scores[start:end, index] += _SCALE_BONUS_WITH_NOTES if notes else _SCALE_BONUS
    silent = loudness < _SILENCE_RMS
    if harmonic_share is not None:
        # Judge over about two bars, so one loud drum hit does not blank a beat.
        half = meter_steps
        smoothed = np.asarray(
            [
                float(np.median(harmonic_share[max(0, beat - half) : beat + half + 1]))
                for beat in range(beat_count)
            ]
        )
        silent = silent | (smoothed < _MIN_HARMONIC_SHARE)
    scores[silent, none_state] = scores[silent].max(axis=1) + 1.0

    learned = None
    order = np.zeros((none_state + 1, none_state + 1))
    if notes:
        learned = chord_log_chances(note_witnesses(profile, chosen_low, notes, edges), loudness) + _SHAPE_WEIGHT * scores
        learned[silent, none_state] = learned[silent].max(axis=1) + 5.0
        order = order_gains()
    costs = _CHANGE_COST if learned is None else _LEARNED_CHANGE_COST
    change = np.full(beat_count, costs[2])
    if meter_steps % 2 == 0:
        change[position == meter_steps // 2] = costs[1]
    change[position == 0] = costs[0]
    # A step's evidence weighs by its share of a beat, so splitting 6/8 beats
    # into eighths does not make chord changes cheaper.
    scaled = (beta if learned is None else 1.0) / steps_per_beat * (scores if learned is None else learned)
    best = scaled[0].copy()
    back = np.zeros((beat_count, scaled.shape[1]), dtype=int)
    every, moves = np.arange(scaled.shape[1]), 1.0 - np.eye(scaled.shape[1])
    for beat in range(1, beat_count):
        reached = best[:, None] + order - change[beat] * moves
        back[beat] = reached.argmax(axis=0)
        best = reached[back[beat], every] + scaled[beat]
    path = [int(best.argmax())]
    for beat in range(beat_count - 1, 0, -1):
        path.append(int(back[beat][path[-1]]))
    path.reverse()
    if steps_per_beat == 1:
        for beat, state in enumerate(path):
            best = int(np.argmax(scores[beat]))
            if (
                best != state
                and none_state not in (best, state)
                and float(scores[beat, best] - scores[beat, state]) >= _BEAT_OVERRIDE_MARGIN
                and int(np.argmax(chosen_low[beat])) == states[best][0]  # the bass confirms a one-beat chord
                and float(weight[beat]) >= _SEVENTH_MIN_STEM_SHARE
            ):
                path[beat] = best

    names = _FLAT_NAMES if scale_tonic in _FLAT_MAJOR_TONICS else _SHARP_NAMES
    confidences = []
    chances = None
    if learned is not None:
        # How likely the root is, whatever the third says: enough to name the chord.
        chances = np.exp(learned - np.logaddexp.reduce(learned, axis=1, keepdims=True))
        kinds_of_chord = len(_TRIADS)
        for beat, state in enumerate(path):
            first = state // kinds_of_chord * kinds_of_chord
            alike = chances[beat, state] if state == none_state else chances[beat, first : first + kinds_of_chord].sum()
            confidences.append(float(np.clip(alike, 0.02, 0.98)))
    for beat, state in enumerate(path) if learned is None else ():
        row = scores[beat]
        if state == none_state:
            rivals = row[:none_state]
        else:
            root = states[state][0]
            rivals = np.asarray(
                [row[index] for index, (other, _) in enumerate(states) if other != root] + [row[none_state]]
            )
        confidences.append(float(np.clip(0.5 + 1.25 * (row[state] - rivals.max()), 0.02, 0.98)))

    learned_sevenths: dict[int, str] = {}
    powers: set[int] = set()
    suffixes = dict(_QUALITY_NAMES)
    if every_note:
        changes = [beat for beat in range(beat_count) if beat == 0 or path[beat] != path[beat - 1]]
        triads = [
            Triad(first, after, states[path[first]][0], states[path[first]][1] == "min")
            for first, after in zip(changes, [*changes[1:], beat_count])
            if path[first] != none_state and states[path[first]][1] != "dim"  # whose seventh may be of either kind
        ]
        found = seventh_names(
            triads, every_note, edges, upper if upper is not None else profile,
            sound="stems" if upper is not None else "mix", steps_per_beat=steps_per_beat,
        )
        reading = None if compound or not triads else read_chords(every_note, edges, position, meter)
        named_beats = sum(triad.after - triad.first for triad in triads)
        most = sum(triad.after - triad.first for triad, seventh in zip(triads, found) if seventh) >= MOST_SEVENTHS * named_beats
        if reading is not None and (reading.walks or most or roots_are_missing(reading, triads, every_note, edges)):
            # The bass has the roots that the pianist leaves out. Where nothing sounds there is still no chord.
            silence = [state == none_state for state in path]
            suffixes, states, none_state = {kind: kind for kind in KINDS}, list(STATES), len(STATES)
            path = [none_state if still else state for still, state in zip(silence, reading.path)]
            chances = np.hstack([reading.chances, np.zeros((beat_count, 1))])
            confidences = [
                0.98 if state == none_state
                else float(np.clip(chances[beat, [index for index, other in enumerate(STATES) if other[0] == states[state][0]]].sum(), 0.02, 0.98))
                for beat, state in enumerate(path)
            ]
        else:
            found = (sevenths_of(reading, triads) if reading is not None else None) or found
            learned_sevenths = {triad.first: seventh for triad, seventh in zip(triads, found)}
            powers = power_chords([triad for triad, seventh in zip(triads, found) if not seventh], every_note, edges)

    segments: list[dict[str, Any]] = []
    start_beat = 0
    for beat in range(1, beat_count + 1):
        if beat < beat_count and path[beat] == path[start_beat]:
            continue
        state = path[start_beat]
        confidence = float(np.mean(confidences[start_beat:beat]))
        stem_share = float(np.mean(weight[start_beat:beat]))
        named = state != none_state and confidence >= MIN_NAMED_CONFIDENCE
        symbol = None
        if named:
            root, quality = states[state]
            seventh = ""
            long_enough = beat - start_beat >= (
                _COMPOUND_SEVENTH_MIN_STEPS if compound else _SEVENTH_MIN_BEATS
            ) and quality != "dim"  # whose seventh may be of either kind
            if every_note:
                seventh, long_enough = learned_sevenths.get(start_beat, ""), False
            if upper is not None and long_enough and stem_share >= _SEVENTH_MIN_STEM_SHARE:
                seventh = _seventh_suffix(upper[start_beat:beat].mean(axis=0), root, quality)
            if (
                not seventh
                and chord_notes is not None
                and long_enough
                and _notes_hold_minor_seventh(chord_notes[start_beat:beat].sum(axis=0), root, quality)
            ):
                seventh = "7"
            symbol = names[root] + ("5" if start_beat in powers else suffixes[quality] + seventh)
        others: list[dict[str, Any]] = []
        if named and chances is not None:
            # How sure the chord is as it is named, its third included, and what else it could be.
            likely = chances[start_beat:beat, :none_state]
            # A chord without a third is as sure as its root, and its triads come first among the others.
            power = start_beat in powers
            if not power:
                confidence = float(np.clip(likely[:, state].mean(), 0.02, 0.98))
            ranked = np.argsort(-np.log(likely + 1e-9).mean(axis=0), kind="stable")
            others = [
                {"symbol": names[states[other][0]] + suffixes[states[other][1]], "confidence": round(float(likely[:, other].mean()), 3)}
                for other in [int(other) for other in ranked if power or other != state][:_OTHERS_KEPT]
            ]
        segments.append(
            {
                "id": f"c{len(segments) + 1:06d}",
                "startSeconds": round(edges[start_beat][0], 4),
                "endSeconds": round(edges[beat - 1][1], 4),
                "beats": beat - start_beat,
                "symbol": symbol,
                "confidence": round(confidence, 3) if named else None,
                "noChord": state == none_state,
                "stemShare": round(stem_share, 3),
                "others": others,
            }
        )
        start_beat = beat
    # Rounding must not make neighbours overlap or collapse.
    cleaned: list[dict[str, Any]] = []
    for segment in segments:
        if cleaned:
            segment["startSeconds"] = cleaned[-1]["endSeconds"]
        if segment["endSeconds"] > segment["startSeconds"]:
            cleaned.append(segment)
    for index, segment in enumerate(cleaned):
        segment["id"] = f"c{index + 1:06d}"
    return {
        "source": source_name,
        "scaleTonic": names[scale_tonic],
        "beats": beat_count,
        "segments": cleaned,
    }


# ---------------------------------------------------------------------------
# Saved result


def audio_chords_file_name(harmony_created_at: str) -> str:
    """Job-relative file name of the chords heard for one harmony result."""
    if not isinstance(harmony_created_at, str) or not 1 <= len(harmony_created_at) <= 128:
        raise AudioChordsError("The harmony timestamp for audio chords is invalid.")
    digest = hashlib.sha256(harmony_created_at.encode("utf-8")).hexdigest()[:16]
    return f"{AUDIO_CHORDS_DIRECTORY}/audio-chords.{digest}.json"


def build_audio_chords_artifact(
    result: Mapping[str, Any],
    *,
    job_id: str,
    created_at: str,
    harmony_created_at: str,
    analysis_version: str,
    grid_version: str | None,
) -> dict[str, Any]:
    payload = {
        "schemaVersion": AUDIO_CHORDS_SCHEMA_VERSION,
        "artifactType": AUDIO_CHORDS_ARTIFACT_TYPE,
        "chordsVersion": AUDIO_CHORDS_VERSION,
        "jobId": job_id,
        "createdAt": created_at,
        "harmonyCreatedAt": harmony_created_at,
        "analysisVersion": analysis_version,
        "gridVersion": grid_version,
        "source": result["source"],
        "scaleTonic": result["scaleTonic"],
        "beats": result["beats"],
        "segments": [dict(segment) for segment in result["segments"]],
    }
    return validate_audio_chords_artifact(payload)


def _fail(message: str) -> AudioChordsError:
    return AudioChordsError(f"Saved audio chords are invalid: {message}")


def _finite(value: Any, label: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _fail(f"{label} is not a number.")
    number = float(value)
    if not math.isfinite(number) or not minimum <= number <= maximum:
        raise _fail(f"{label} is out of range.")
    return number


def validate_audio_chords_artifact(payload: Any) -> dict[str, Any]:
    """Validate a saved result and return a detached copy."""
    if not isinstance(payload, Mapping):
        raise _fail("the document is not an object.")
    expected = {
        "schemaVersion", "artifactType", "chordsVersion", "jobId", "createdAt",
        "harmonyCreatedAt", "analysisVersion", "gridVersion", "source", "scaleTonic",
        "beats", "segments",
    }
    if set(payload) != expected:
        raise _fail("the document has missing or unsupported fields.")
    if payload["schemaVersion"] != AUDIO_CHORDS_SCHEMA_VERSION or type(payload["schemaVersion"]) is not int:
        raise _fail("the schema version is unsupported.")
    if payload["artifactType"] != AUDIO_CHORDS_ARTIFACT_TYPE:
        raise _fail("the document type is unsupported.")
    for key in ("chordsVersion", "analysisVersion"):
        if not isinstance(payload[key], str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,127}", payload[key]):
            raise _fail(f"{key} is invalid.")
    if payload["gridVersion"] is not None and (
        not isinstance(payload["gridVersion"], str)
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,127}", payload["gridVersion"])
    ):
        raise _fail("gridVersion is invalid.")
    if not isinstance(payload["jobId"], str) or not re.fullmatch(r"[a-f0-9]{32}", payload["jobId"]):
        raise _fail("jobId is invalid.")
    for key in ("createdAt", "harmonyCreatedAt"):
        if not isinstance(payload[key], str) or not 1 <= len(payload[key]) <= 128:
            raise _fail(f"{key} is invalid.")
    if payload["source"] not in EVIDENCE_SOURCES:
        raise _fail("source is invalid.")
    if payload["scaleTonic"] not in _SHARP_NAMES and payload["scaleTonic"] not in _FLAT_NAMES:
        raise _fail("scaleTonic is invalid.")
    if type(payload["beats"]) is not int or not 1 <= payload["beats"] <= _MAX_BEATS:
        raise _fail("beats is invalid.")
    segments = payload["segments"]
    if not isinstance(segments, list) or len(segments) > _MAX_SEGMENTS:
        raise _fail("segments is not a bounded list.")
    checked = []
    previous_end = -1.0
    total_beats = 0
    for index, raw in enumerate(segments):
        # Results from before audio-chords-v12 have no "others".
        if not isinstance(raw, Mapping) or set(raw) - {"others"} != {
            "id", "startSeconds", "endSeconds", "beats", "symbol", "confidence", "noChord", "stemShare"
        }:
            raise _fail(f"segments[{index}] has missing or unsupported fields.")
        if not isinstance(raw["id"], str) or not _SEGMENT_ID_RE.fullmatch(raw["id"]) or raw["id"] != f"c{index + 1:06d}":
            raise _fail(f"segments[{index}].id is invalid.")
        start = _finite(raw["startSeconds"], f"segments[{index}].startSeconds", 0.0, 1e6)
        end = _finite(raw["endSeconds"], f"segments[{index}].endSeconds", 0.0, 1e6)
        if end <= start or start < previous_end:
            raise _fail(f"segments[{index}] has an invalid time range.")
        previous_end = end
        if type(raw["beats"]) is not int or raw["beats"] < 1:
            raise _fail(f"segments[{index}].beats is invalid.")
        total_beats += raw["beats"]
        if type(raw["noChord"]) is not bool:
            raise _fail(f"segments[{index}].noChord is invalid.")
        _finite(raw["stemShare"], f"segments[{index}].stemShare", 0.0, 1.0)
        if raw["symbol"] is None:
            if raw["confidence"] is not None:
                raise _fail(f"segments[{index}] has a confidence without a chord.")
        else:
            if raw["noChord"] or not isinstance(raw["symbol"], str) or not _SYMBOL_RE.fullmatch(raw["symbol"]):
                raise _fail(f"segments[{index}].symbol is invalid.")
            sure = _finite(raw["confidence"], f"segments[{index}].confidence", 0.0, 1.0)
            # With others the confidence is that of the whole chord, and only its root met the floor.
            if sure < MIN_NAMED_CONFIDENCE and not raw.get("others"):
                raise _fail(f"segments[{index}] names a chord below the confidence floor.")
        others = raw.get("others", [])
        if not isinstance(others, list) or len(others) > _OTHERS_KEPT or (others and raw["symbol"] is None):
            raise _fail(f"segments[{index}].others is invalid.")
        for other in others:
            if not isinstance(other, Mapping) or set(other) != {"symbol", "confidence"}:
                raise _fail(f"segments[{index}].others is invalid.")
            if not isinstance(other["symbol"], str) or not _SYMBOL_RE.fullmatch(other["symbol"]):
                raise _fail(f"segments[{index}].others names no chord.")
            _finite(other["confidence"], f"segments[{index}].others.confidence", 0.0, 1.0)
        checked.append(copy.deepcopy(dict(raw)))
    if total_beats > payload["beats"]:
        raise _fail("segments cover more beats than the grid has.")
    return {**{key: payload[key] for key in expected if key != "segments"}, "segments": checked}


def _chords_directory(settings: Any, job_id: str) -> Path:
    if not isinstance(job_id, str) or not re.fullmatch(r"[a-f0-9]{32}", job_id):
        raise AudioChordsError("The job identity for audio chords is invalid.")
    return Path(settings.exports_dir) / job_id / AUDIO_CHORDS_DIRECTORY


def write_audio_chords_artifact(settings: Any, artifact: Mapping[str, Any], *, keep: int = 2) -> str:
    """Atomically save a validated result; returns the job-relative file name.

    Results for earlier harmony runs are pruned to the ``keep`` newest files so
    the previous harmony result keeps its chords while a new run is unconfirmed.
    """
    checked = validate_audio_chords_artifact(artifact)
    relative = audio_chords_file_name(checked["harmonyCreatedAt"])
    directory = _chords_directory(settings, checked["jobId"])
    directory.mkdir(parents=False, exist_ok=True)
    if directory.is_symlink() or not directory.is_dir():
        raise AudioChordsError("The audio-chords directory is unsafe.")
    target = directory / Path(relative).name
    temporary = directory / f".{Path(relative).name}.{os.getpid()}.tmp"
    try:
        temporary.write_text(json.dumps(checked, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        os.replace(temporary, target)
    except OSError as exc:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise AudioChordsError("The audio chords could not be saved.") from exc
    others = sorted(
        (path for path in directory.iterdir() if _FILE_RE.fullmatch(path.name) and path != target),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    for stale in others[max(0, keep - 1):]:
        try:
            stale.unlink()
        except OSError:
            pass
    return relative


def load_audio_chords_artifact(settings: Any, job_id: str, harmony_created_at: str) -> dict[str, Any] | None:
    """Load the chords heard for one harmony result, or ``None`` if there are none."""
    path = _chords_directory(settings, job_id) / Path(audio_chords_file_name(harmony_created_at)).name
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise AudioChordsError("Saved audio chords are unavailable.") from exc
    if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_ARTIFACT_BYTES:
        raise AudioChordsError("Saved audio chords are unsafe or too large.")

    def reject(token: str) -> Any:
        raise ValueError(token)

    try:
        payload = json.loads(path.read_text(encoding="utf-8"), parse_constant=reject)
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        raise AudioChordsError("Saved audio chords are unreadable.") from exc
    checked = validate_audio_chords_artifact(payload)
    if checked["jobId"] != job_id or checked["harmonyCreatedAt"] != harmony_created_at:
        raise AudioChordsError("Saved audio chords belong to another result.")
    return checked


__all__ = [
    "ANALYSIS_SAMPLE_RATE",
    "AUDIO_CHORDS_VERSION",
    "AudioChordsError",
    "MIN_NAMED_CONFIDENCE",
    "audio_chords_file_name",
    "build_audio_chords_artifact",
    "load_audio",
    "load_audio_chords_artifact",
    "recognize_chords",
    "validate_audio_chords_artifact",
    "write_audio_chords_artifact",
]
