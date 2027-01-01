"""The written notes of a saved score as sound, in the recording's own time.

A wrong note is heard sooner than it is seen. The score is played by a small
synthesizer made of numpy sines, with nothing to download, and every beat is
placed where the recording has it: bar 12 of the written notes starts at the
same second as bar 12 of the recording, so the two can be compared by
switching between them, or heard together. A count over the recording, higher on
beat 1, tells by ear whether the bars are where the score has them.

A musician who reads one part can hear only that part, or everything but it, to
play it themselves. In the written notes this is a choice of notes; in the
recording it takes its separated stems.

The file is made when it is first asked for and kept beside the score. Its
name follows its contents, so a correction makes a new one.
See docs/hear-the-score.md.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
import threading
from typing import Any

import numpy as np

from app.recording_tuning import recording_tuning
from app.score_construction import part_of_source, swung_beat
from app.short_bars import bar_times, measure_beats

SCORE_AUDIO_VERSION = "score-audio-v3"
SCORE_AUDIO_DIRECTORY = "playback"
SAMPLE_RATE = 22050
#: The written notes alone, or on the right with the recording on the left, or
#: the recording with a click on every beat of the score.
SOUNDS = ("written", "together", "count")
#: Only one part of the score, or all the others.
HEAR = ("only", "without")
#: The stem of a recording that holds the lines of a part written from it.
STEM_KINDS = ("vocals", "bass", "drums", "other")
_LONGEST_SECONDS = 3600.0
_KEEP_FILES = 6
_FILE_NAME = re.compile(r"(?:written|together|count|without)\.[0-9a-f]{20}\.wav")
_LOCK = threading.Lock()

_ATTACK = 0.006
_RELEASE = 0.05
_LONGEST_NOTE = 8.0


class ScoreAudioError(ValueError):
    """Raised when a saved score cannot be played."""


# One voice for each job in the band: strength of the overtones, how fast the
# sound fades (per second), and how loud it is. The tune stays in front.
_TUNE = ((1.0, 0.45, 0.22, 0.10, 0.05), 0.5, 0.30)
_CHORDS = ((1.0, 0.40, 0.16, 0.06), 1.6, 0.13)
_BASS = ((1.0, 0.70, 0.40, 0.20, 0.10), 0.9, 0.24)
_VOICES = {
    "vocals": _TUNE, "mix_melody": _TUNE, "full_mix": _TUNE,
    "other": _CHORDS, "mix_chords": _CHORDS,
    "bass": _BASS, "mix_bass": _BASS,
}


def _part_of_note(note: Mapping[str, Any], document: Mapping[str, Any]) -> str:
    """The part of the export a note is written in, by its id."""
    if note.get("tab") is not None:
        return f"{note['tab']['instrument']}-tab"
    return part_of_source(note.get("sourceKind")) if "scoreParts" in document else "combined"


def one_part(document: Mapping[str, Any], part: str, hear: str) -> dict[str, Any]:
    """What sounds of a score document: ``only`` one part, or everything ``without`` it."""
    if hear not in HEAR:
        raise ScoreAudioError("Unknown choice of parts.")
    only = hear == "only"
    return {**document, "measures": [
        {**measure,
         "notes": [note for note in measure["notes"] if (_part_of_note(note, document) == part) is only],
         "percussionHits": list(measure.get("percussionHits") or ()) if (part == "drums") is only else []}
        for measure in document["measures"]
    ]}


def stem_of_part(document: Mapping[str, Any], part: str) -> str | None:
    """The one stem a part was written from, if it was written from one."""
    if part == "drums":
        return "drums"
    sources = {
        note.get("sourceKind") for measure in document["measures"] for note in measure["notes"]
        if _part_of_note(note, document) == part
    }
    return sources.pop() if len(sources) == 1 and sources <= set(STEM_KINDS) else None


def _tone(midi: int, voice: tuple[Sequence[float], float, float], length: int, cents: float = 0.0) -> np.ndarray:
    overtones, fade, level = voice
    time = np.arange(length) / SAMPLE_RATE
    frequency = 440.0 * 2.0 ** ((midi - 69 + cents / 100.0) / 12.0)
    sound = np.zeros(length)
    for number, strength in enumerate(overtones, start=1):
        if frequency * number < 0.45 * SAMPLE_RATE:
            # Overtones die away faster than the note itself.
            sound += strength * np.sin(2.0 * math.pi * frequency * number * time) * np.exp(-fade * number * time)
    return (level * sound * np.minimum(1.0, time / _ATTACK)).astype(np.float32)


def _sweep(high: float, low: float, seconds: float, level: float) -> np.ndarray:
    time = np.arange(int(seconds * SAMPLE_RATE)) / SAMPLE_RATE
    frequency = low + (high - low) * np.exp(-time * 30.0)
    return level * np.sin(2.0 * math.pi * np.cumsum(frequency) / SAMPLE_RATE) * np.exp(-time * 5.0 / seconds)


def _noise(seconds: float, level: float, *, bright: bool) -> np.ndarray:
    count = int(seconds * SAMPLE_RATE)
    noise = np.random.default_rng(1).standard_normal(count + 2)
    noise = np.diff(noise, 2) / 2.4 if bright else noise[:count]
    return level * noise * np.exp(-np.arange(count) / SAMPLE_RATE * 5.0 / seconds)


# Rough likenesses, enough to hear where a written sound stands.
_WRITTEN_DRUMS = {
    "high_tom": lambda: _sweep(290.0, 170.0, 0.22, 0.4),
    "floor_tom": lambda: _sweep(130.0, 70.0, 0.4, 0.45),
    "side_stick": lambda: _sweep(900.0, 700.0, 0.04, 0.3),
    "foot_hi_hat": lambda: _noise(0.04, 0.07, bright=True),
    "ride_cymbal": lambda: _noise(0.5, 0.06, bright=True),
    "hand_clap": lambda: _noise(0.09, 0.2, bright=False),
    "tambourine": lambda: _noise(0.18, 0.09, bright=True),
    "shaker": lambda: _noise(0.08, 0.06, bright=True),
    "cowbell": lambda: _sweep(620.0, 560.0, 0.15, 0.25),
}


def _drum(voice: str) -> np.ndarray:
    if voice == "low_drum":
        return _sweep(150.0, 48.0, 0.25, 0.55)
    if voice == "tom_like":
        return _sweep(200.0, 95.0, 0.3, 0.4)
    if voice == "closed_high_frequency":
        return _noise(0.05, 0.10, bright=True)
    if voice == "open_high_frequency":
        return _noise(0.3, 0.09, bright=True)
    if voice == "cymbal_like":
        return _noise(0.9, 0.10, bright=True)
    if voice in _WRITTEN_DRUMS:
        return _WRITTEN_DRUMS[voice]()
    body = _sweep(240.0, 180.0, 0.16, 0.25)
    if voice == "mid_drum":
        body[:] += _noise(0.16, 0.16, bright=False)
    return body


def _played_bars(measures: Sequence[Mapping[str, Any]], meter: int) -> tuple[list[float], list[float], list[int]]:
    try:
        return bar_times(measures, meter)
    except ValueError as exc:
        raise ScoreAudioError(str(exc)) from exc


def _bar_clock(measures: Sequence[Mapping[str, Any]], meter: int, swing: float | None):
    """A function from written beats to seconds of the recording."""
    starts, ends, lengths = _played_bars(measures, meter)

    def seconds(position: float) -> float:
        played = swung_beat(position, swing)
        bar = min(len(starts) - 1, max(0, int(played // meter)))
        share = min(1.0, (played - bar * meter) / lengths[bar])
        return starts[bar] + share * (ends[bar] - starts[bar])

    return seconds


def score_sound(document: Mapping[str, Any], cents: float = 0.0) -> np.ndarray:
    """The pitched notes and drum hits of a score document, one float sample per frame.

    They sound ``cents`` beside standard tuning, as the recording does.
    """
    measures, timing = document["measures"], document["timing"]
    meter = int(timing["beatsPerMeasure"])
    seconds = _bar_clock(measures, meter, (timing.get("swing") or {}).get("ratio"))
    total = float(measures[-1]["endSeconds"]) + 1.0
    if not 0.0 < total <= _LONGEST_SECONDS:
        raise ScoreAudioError("The score is too long to be played.")
    sound = np.zeros(int(math.ceil(total * SAMPLE_RATE)), dtype=np.float32)

    def add(tone: np.ndarray, start: int) -> None:
        if start < 0:
            tone, start = tone[-start:], 0
        tone = tone[: max(0, len(sound) - start)]
        sound[start : start + len(tone)] += tone

    release = int(_RELEASE * SAMPLE_RATE)
    fall = np.linspace(1.0, 0.0, release, dtype=np.float32)
    spans: dict[tuple[int, Any], list[tuple[int, int]]] = {}
    for measure in measures:
        for note in measure["notes"]:
            start = int(round(seconds(note["quantizedBeat"]) * SAMPLE_RATE))
            # The last instant of the note, not the first of the next bar.
            end = int(round(seconds(note["quantizedEndBeat"] - 1e-6) * SAMPLE_RATE))
            length = min(max(release, end - start), int(_LONGEST_NOTE * SAMPLE_RATE)) + release
            spans.setdefault((int(note["midiNote"]), _VOICES.get(note.get("sourceKind"), _CHORDS)), []).append((start, length))
    for (midi, voice), places in spans.items():
        # Every note of one pitch and voice is a piece of the same tone.
        tone = _tone(midi, voice, max(length for _start, length in places), cents)
        for start, length in places:
            piece = tone[:length].copy()
            piece[-release:] *= fall
            add(piece, start)

    drums: dict[str, np.ndarray] = {}
    marked = any(hit.get("stroke") for measure in measures for hit in measure.get("percussionHits") or () if hit.get("notation") == "notated")
    for measure in measures:
        for hit in measure.get("percussionHits") or ():
            if hit.get("notation") != "notated":
                continue
            voice = hit["broadVoice"]
            if voice not in drums:
                drums[voice] = _drum(voice).astype(np.float32)
            strength = hit.get("strength")
            loud = 0.5 + 0.5 * min(1.0, max(0.0, float(strength))) if isinstance(strength, (int, float)) else 0.8
            if marked:
                loud = {"accent": 1.4, "ghost": 0.3}.get(hit.get("stroke"), min(0.85, loud))
            add(loud * drums[voice], int(round(seconds(hit["quantizedBeat"]) * SAMPLE_RATE)))
    return sound


def _click(high: bool) -> np.ndarray:
    time = np.arange(int(0.06 * SAMPLE_RATE)) / SAMPLE_RATE
    # High and short, away from most of the music.
    return ((0.9 if high else 0.55) * np.sin(2.0 * math.pi * (2100.0 if high else 1400.0) * time) * np.exp(-time * 70.0)).astype(np.float32)


def count_times(document: Mapping[str, Any]) -> list[tuple[float, bool]]:
    """When every beat of the score falls in the recording, and whether it is beat 1.

    A bar of 6/8 or 12/8 is counted in dotted quarters, as it is felt.
    """
    timing = document["timing"]
    meter = int(timing["beatsPerMeasure"])
    step = 1.5 if timing.get("compound") else 1.0
    counted = []
    for start, end, beats in zip(*_played_bars(document["measures"], meter)):
        for number in range(math.ceil(beats / step)):
            at = start + (end - start) * number * step / beats
            if at >= -1e-6:
                counted.append((max(0.0, at), number == 0))
    return counted


def mix_count(document: Mapping[str, Any], recording: np.ndarray) -> np.ndarray:
    """The recording with a click on every beat, loud enough to be heard through it."""
    total = float(document["measures"][-1]["endSeconds"]) + 1.0
    if not 0.0 < total <= _LONGEST_SECONDS:
        raise ScoreAudioError("The score is too long to be played.")
    sound = np.zeros(max(len(recording), int(math.ceil(total * SAMPLE_RATE))), np.float32)
    sound[: len(recording)] = recording
    loud = 5.0 * (_level(recording) or 0.1)
    clicks = {high: loud * _click(high) for high in (True, False)}
    for seconds, first in count_times(document):
        at = int(round(seconds * SAMPLE_RATE))
        piece = clicks[first][: max(0, len(sound) - at)]
        sound[at : at + len(piece)] += piece
    return sound


def _level(sound: np.ndarray) -> float:
    """How loud the sounding part is."""
    heard = np.abs(sound)
    heard = heard[heard > 1e-3]
    return float(np.sqrt(np.mean(heard**2))) if len(heard) else 0.0


def mix_together(written: np.ndarray, recording: np.ndarray) -> np.ndarray:
    """The recording mostly on the left and the written notes, as loud, mostly on the right."""
    count = max(len(written), len(recording))
    notes, song = np.zeros(count, np.float32), np.zeros(count, np.float32)
    notes[: len(written)] = written
    song[: len(recording)] = recording
    if (quiet := _level(notes)) > 0 and (loud := _level(song)) > 0:
        notes *= loud / quiet
    return np.stack([song + 0.25 * notes, notes + 0.25 * song], axis=1)


def _key(document: Mapping[str, Any], sound: str, recording: Path | None, cents: float) -> str:
    """What the sound depends on, as a short name."""
    timing = document["timing"]
    parts: list[Any] = [SCORE_AUDIO_VERSION, timing["beatsPerMeasure"], bool(timing.get("compound")), (timing.get("swing") or {}).get("ratio"), cents]
    for item in document["measures"]:
        parts.append([
            item["startSeconds"], item["endSeconds"], measure_beats(item, timing["beatsPerMeasure"]),
            [[n["midiNote"], n["quantizedBeat"], n["quantizedEndBeat"], n.get("sourceKind")] for n in item["notes"]],
            [[h["broadVoice"], h["quantizedBeat"], h.get("strength"), h.get("stroke")] for h in item.get("percussionHits") or () if h.get("notation") == "notated"],
        ])
    if recording is not None:
        state = recording.stat()
        parts.append([state.st_size, state.st_mtime_ns])
    return hashlib.sha256(json.dumps([sound, parts], separators=(",", ":")).encode()).hexdigest()[:20]


def score_audio_file(document: Mapping[str, Any], job_dir: Path, sound: str) -> Path:
    """The WAV file of a score, made now if it is not there yet."""
    if sound not in SOUNDS:
        raise ScoreAudioError("Unknown sound.")
    if not document["measures"]:
        raise ScoreAudioError("The score has no bars.")
    recording, song = None, job_dir / "analysis.wav"
    cents = recording_tuning(song) if sound != "count" and song.is_file() and not song.is_symlink() else 0.0
    if sound != "written":
        recording = song
        if recording.is_symlink() or not recording.is_file():
            raise ScoreAudioError("The recording is not available.")

    def samples() -> tuple[np.ndarray, int]:
        made = score_sound(document, cents) if sound != "count" else None
        if recording is not None:
            import soundfile as sf

            heard, rate = sf.read(recording, dtype="float32", always_2d=True)
            mono = heard.mean(axis=1)
            if rate != SAMPLE_RATE:
                import librosa

                mono = librosa.resample(mono, orig_sr=rate, target_sr=SAMPLE_RATE)
            made = mix_count(document, mono) if made is None else mix_together(made, mono)
        peak = float(np.max(np.abs(made))) if made.size else 0.0
        return made * (0.85 / peak) if peak > 0.0 else made, SAMPLE_RATE

    return _kept_file(job_dir, f"{sound}.{_key(document, sound, recording, cents)}.wav", samples)


def recording_without(stems: Mapping[str, Path], left_out: str, job_dir: Path) -> Path:
    """The recording without one of its stems: the others together, as loud as they are in the song."""
    if left_out not in stems or len(stems) < 2:
        raise ScoreAudioError("The recording cannot be heard without that part.")
    others = [stems[kind] for kind in sorted(stems) if kind != left_out]
    states = [[path.stat().st_size, path.stat().st_mtime_ns] for path in others]
    key = hashlib.sha256(json.dumps([SCORE_AUDIO_VERSION, left_out, states], separators=(",", ":")).encode()).hexdigest()[:20]

    def samples() -> tuple[np.ndarray, int]:
        import soundfile as sf

        total, rate = None, 0
        for path in others:
            heard, own_rate = sf.read(path, dtype="float32", always_2d=True)
            if total is None:
                total, rate = heard, own_rate
                continue
            if own_rate != rate or heard.shape[1] != total.shape[1]:
                raise ScoreAudioError("The stems do not fit together.")
            if len(heard) > len(total):
                total, heard = heard, total
            total[: len(heard)] += heard
        # Stems can add up to more than full scale where the song was at its loudest.
        peak = float(np.max(np.abs(total))) if total.size else 0.0
        return total / peak if peak > 1.0 else total, rate

    return _kept_file(job_dir, f"without.{key}.wav", samples)


def _kept_file(job_dir: Path, name: str, samples: Callable[[], tuple[np.ndarray, int]]) -> Path:
    """The sound of that name, made now if it is not there yet; only the newest are kept."""
    import soundfile as sf

    folder = job_dir / SCORE_AUDIO_DIRECTORY
    target = folder / name
    with _LOCK:
        if folder.is_symlink():
            raise ScoreAudioError("The playback folder is not usable.")
        if target.is_file() and not target.is_symlink():
            os.utime(target)
            return target
        sound, rate = samples()
        folder.mkdir(exist_ok=True)
        handle, part = tempfile.mkstemp(dir=folder, suffix=".part")
        os.close(handle)
        try:
            sf.write(part, sound, rate, format="WAV", subtype="PCM_16")
            os.replace(part, target)
        finally:
            Path(part).unlink(missing_ok=True)
        files = sorted(
            (item for item in folder.iterdir() if _FILE_NAME.fullmatch(item.name) and item != target),
            key=lambda item: item.stat().st_mtime, reverse=True,
        )
        for old in files[_KEEP_FILES - 1 :]:
            old.unlink(missing_ok=True)
    return target


__all__ = [
    "HEAR", "SAMPLE_RATE", "SCORE_AUDIO_VERSION", "SOUNDS", "STEM_KINDS", "ScoreAudioError", "count_times", "mix_count",
    "mix_together", "one_part", "recording_without", "score_audio_file", "score_sound", "stem_of_part",
]
