"""Measure whole drafts of pop songs with known notes, chords and bar lines. Contributor tool.

    python scripts/measure_pop_songs.py --pop909 ~/POP909-Dataset --soundfont FluidR3_GM.sf2

POP909 (MIT) has the tune, accompaniment, chords, beats and key of 909 pop songs. A minute of each song gets a bass
and a drummer who are made up here, and is played with sampled instruments. PopEx drafts the recording the way the
page does, from the full mix, and the saved score is compared with what was played. Only songs that no model of
PopEx was trained on are used, and only those whose published beats fit their notes. With ``--drummers`` real drummers
play instead of the made-up one, from the Groove MIDI Dataset (Google LLC, CC BY 4.0). With ``--kits`` the drums are
one of seven recorded kits (:mod:`recorded_kits`) and not the soundfont's, another in every song. With
``--half-bars`` every passage has a bar of two beats inside, which the other passages never have. Neither the songs
nor their audio are kept, and nothing leaves the computer. Needs ``fluidsynth`` and FFmpeg on PATH. docs/what-to-expect.md says
what the numbers mean.
"""

from __future__ import annotations

import argparse
import csv
from collections.abc import Iterable, Sequence
from dataclasses import replace
from functools import lru_cache
import json
import os
from pathlib import Path
import random
import shutil
import statistics
import sys
import tempfile
from typing import Any

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from accuracy_scoreboard import NOTE_ONSET_TOLERANCE_SECONDS, note_f1, parse_chord  # noqa: E402
from made_up_singer import sing  # noqa: E402
from train_bass_strikes import PATTERNS  # noqa: E402
from train_drum_voices import KIND_OF, pattern, varied  # noqa: E402
from train_drummed_bars import odd_bars  # noqa: E402
import recorded_kits  # noqa: E402
import studio  # noqa: E402
import train_melody_line as songs  # noqa: E402
from train_played_notes import LEFT_OUT  # noqa: E402
import workers  # noqa: E402

BAR, SAMPLE_RATE = 4, 44_100
TUNE_CHANNEL = 2  # where songs.arranged puts the tune
#: What an electronic kit sends for the rims and edges of a drum, as the plain General MIDI drum.
_PLAIN_NOTES = {22: 42, 26: 46, 52: 49, 55: 49, 58: 43, 59: 51}
#: Where a sung note begins is a matter of taste, since it slides. A real singer is measured with the same allowance.
SUNG_NOTE_SECONDS = 0.1
#: A passage with a bar of two beats has at least so many bars on both sides of it.
BARS_AROUND = 8
LOUDER_DB = 3.0  # how much louder or softer than the others a part may be
BAR_LINE_SECONDS = 0.07
SAME_TEMPO = 0.04
SAME_PLACE_BEATS = 0.13  # nearer to the played place than to the next sixteenth
DRUMS = (  # voices of the score, and the General MIDI drums they stand for
    (("low_drum",), (35, 36)),
    (("mid_drum", "tom_like"), (37, 38, 39, 40, 41, 43, 45, 47, 48, 50)),
    (("closed_high_frequency", "open_high_frequency", "cymbal_like"), (42, 44, 46, 49, 51, 53, 54, 57, 70)),
)
#: The pads of the Groove MIDI Dataset that General MIDI knows by another number.
PADS = {22: 42, 26: 46, 52: 57, 55: 49, 58: 43, 59: 51}
#: Nobody writes down a drum that is touched more softly than this, and two of a kind this close are one stroke.
SOFTEST_WRITTEN, ONE_STROKE_SECONDS = 30, 0.03
#: A real drummer is taken for a song at most this much faster or slower than the drummer played.
STRETCH = 1.25
#: Some takes start a beat off or leave their metronome, and a samba has no backbeat. A take that says where its bars are
#: has this much of its strokes on the sixteenths, this share of its loud snares on 2 and 4, and one on this share of them.
ON_THE_GRID, ON_THE_BACKBEAT, BACKBEATS_PLAYED, LOUD_SNARE = 0.5, 0.75, 0.5, 60
#: A note belongs to a chord when it sounds in it for longer than this.
SOUNDS_SECONDS = 0.05
#: A song may have a shuffle under it when this share of its notes is on thirds of the beat.
THIRDS_OF_A_SHUFFLE = 0.1
#: The beat of a song is divided in three when this share of the notes between its beats is on thirds, and this one on
#: the rarer third. A shuffle has only the second.
MOSTLY_THIRDS, BOTH_THIRDS, ON_THE_BEAT = 0.8, 0.1, 0.12
#: How sharply notes gather on parts of a beat, from 0 (anywhere) to 1 (exactly); in stretches of so many beats
#: with more notes than this.
FIT, FIT_BEATS, FIT_NOTES = 0.5, 32, 20
LINES = {"melody": "mix_melody", "bass": "mix_bass", "accompaniment": "mix_chords"}


def in_thirds(places: Iterable[float]) -> int:
    """How many places, in beats, are on a third of a beat."""
    return sum(abs(3 * place - round(3 * place)) < 0.12 and round(3 * place) % 3 != 0 for place in places)


def divides_in_three(song: dict[str, Any]) -> bool:
    """Whether the notes between the beats lie on thirds of them, on both, so that the song is in 12/8."""
    starts = [note[0] for line in ("melody", "accompaniment") for note in song[line]]
    places = np.interp(starts, song["beats"], np.arange(len(song["beats"]))) % 1
    between = places[(places > ON_THE_BEAT) & (places < 1 - ON_THE_BEAT)]
    if len(between) < FIT_NOTES:
        return False
    first, second = (float(np.mean(np.abs(between - third) < ON_THE_BEAT / 2)) for third in (1 / 3, 2 / 3))
    return first + second >= MOSTLY_THIRDS and min(first, second) >= BOTH_THIRDS


def drum_pattern(pick: random.Random, places: Sequence[float]) -> list[tuple[float, int, int]]:
    """A bar of drums for a song whose notes begin at these places, in beats.

    No drummer plays a shuffle under a song that divides the beat in two and four. Such a mix has no right answer:
    the drums say 6/8 and the rest 4/4.
    """
    bar = pattern(pick, BAR)
    while in_thirds(place for place, _pitch, _velocity in bar) and in_thirds(places) < THIRDS_OF_A_SHUFFLE * len(places):
        bar = pattern(pick, BAR)
    return bar


def says_its_bars(played: Sequence[tuple[float, int, int]]) -> bool:
    """Whether what a drummer played has a backbeat that lies on 2 and 4 of the bars it was recorded in."""
    places = np.array([place for place, _pitch, velocity in played if velocity >= SOFTEST_WRITTEN])
    snares = np.array([place for place, pitch, velocity in played if pitch in (37, 38, 40) and velocity >= LOUD_SNARE])
    if not len(places) or not len(snares):
        return False
    near = [int(np.sum(np.abs((snares - beat + BAR / 2) % BAR - BAR / 2) < 0.15)) for beat in range(BAR)]
    backbeats = near[1] + near[3]
    return (
        abs(np.exp(2j * np.pi * 4 * places).mean()) > ON_THE_GRID
        and backbeats > ON_THE_BACKBEAT * sum(near) and backbeats > BACKBEATS_PLAYED * places.max() / 2
    )


def real_drummer(takes: Path, pick: random.Random, places: Sequence[float], tempo: float, bars: int) -> list[tuple[float, int, int]]:
    """What a drummer of the Groove MIDI Dataset played, as (beat, General MIDI note, velocity), from bar line to bar line."""
    with (takes / "info.csv").open(encoding="utf-8") as file:
        rows = [row for row in csv.DictReader(file) if row["beat_type"] == "beat" and row["time_signature"] == "4-4"]
    fitting = [
        row for row in rows
        if float(row["duration"]) * float(row["bpm"]) / 60 >= 16 * BAR and 1 / STRETCH <= float(row["bpm"]) / tempo <= STRETCH
    ]
    pick.shuffle(fitting)
    for row in fitting:
        played = [
            (start * float(row["bpm"]) / 60, PADS.get(pitch, pitch), velocity)
            for notes in songs.read_midi(takes / row["midi_filename"]).values() for start, _end, pitch, velocity in notes
        ]
        if not says_its_bars(played):
            continue
        if in_thirds(place for place, _pitch, _velocity in played) >= 0.15 * len(played) and in_thirds(places) < THIRDS_OF_A_SHUFFLE * len(places):
            continue
        whole = int(max(place for place, _pitch, _velocity in played) // BAR) * BAR
        return sorted(
            (place + again, pitch, velocity) for again in range(0, bars * BAR, whole) for place, pitch, velocity in played
            if -0.1 < place < whole - 0.1 and place + again < bars * BAR - 0.1
        )
    return []


def strokes(song: dict[str, Any], pitches: Iterable[int], softest: int = 0) -> list[float]:
    """When a drum of this kind is struck."""
    times: list[float] = []
    for at in sorted(at for at, pitch, velocity in song["drums"] if pitch in pitches and velocity >= softest):
        if not times or at - times[-1] > ONE_STROKE_SECONDS:
            times.append(at)
    return times


def beats_fit(tracks: dict[str, songs.Played], times: Sequence[float]) -> bool:
    """Whether the published beats of a song are those its notes are played to.

    For 4 of the 909 songs they are not. The notes of a stretch that fits gather on the fourths, the thirds or the
    sixths of its beats.
    """
    starts = np.array([note[0] for played in tracks.values() for note in played])
    places = np.interp(starts, times, np.arange(len(times)))[(starts >= times[0]) & (starts <= times[-1])]
    gathered = []
    for first in range(0, len(times) - FIT_BEATS, FIT_BEATS):
        inside = places[(places >= first) & (places < first + FIT_BEATS)]
        if len(inside) > FIT_NOTES:
            gathered.append(max(abs(np.exp(2j * np.pi * inside * parts).mean()) for parts in (3, 4, 6)))
    return bool(gathered) and float(np.median(gathered)) >= FIT


def around_a_half_bar(
    pick: random.Random, times: Sequence[float], bar_lines: Sequence[int], chords: list[list[str]], seconds: float
) -> list[int]:
    """The bar lines of a passage with a bar of two beats that the chords on both sides confirm, or none."""
    lengths, confirmed = odd_bars(np.array(times), list(bar_lines), chords)
    halves = [bar for bar, length in enumerate(lengths) if length == BAR // 2 and confirmed[bar]]
    trusted = lambda bar: lengths[bar] == BAR or bar in halves  # noqa: E731
    for half in halves:
        first, last, before = half, half + 1, pick.randint(BARS_AROUND, 2 * BARS_AROUND)
        while first > 0 and half - first < before and lengths[first - 1] == BAR:
            first -= 1
        while last < len(lengths) and trusted(last) and times[bar_lines[last + 1]] < times[bar_lines[first]] + seconds:
            last += 1
        if half - first >= BARS_AROUND and last - half > BARS_AROUND:
            return list(bar_lines[first : last + 1])
    return []


def arrange(folder: Path, seconds: float, takes: Path | None = None, half_bars: bool = False) -> dict[str, Any] | None:
    """A song from one of its first bar lines: what is played, and what a perfect score would say.

    With the folder of the Groove MIDI Dataset in ``takes`` a real drummer plays to it, slowed or hurried to its beats.
    With ``half_bars`` it is a passage around a bar of two beats, after which drums and bass start anew.
    """
    pick = random.Random(folder.name)
    lines = lambda name: [line.split() for line in (folder / name).read_text().split("\n") if line.strip()]  # noqa: E731
    rows = lines("beat_midi.txt")
    times = [float(row[0]) for row in rows]
    bar_lines = [index for index, row in enumerate(rows) if float(row[2]) == 1]
    tracks = songs.read_midi(folder / f"{folder.name}.mid")
    if not beats_fit(tracks, times):
        return None  # nothing says what would be right
    sung = min(note[0] for note in tracks["MELODY"])
    first = max((index for index in bar_lines if times[index] <= sung), default=bar_lines[0])
    inside = [index for index in bar_lines if index >= first and times[index] < times[first] + seconds]
    if half_bars:
        inside = around_a_half_bar(pick, times, bar_lines, lines("chord_midi.txt"), seconds)
        first = inside[0] if inside else first
    if len(inside) < 8 or not half_bars and any(b - a != BAR for a, b in zip(inside, inside[1:])):
        return None  # odd bars, or bars whose published lines are not in four
    origin = times[first] - 0.5 - pick.choice((0, 0, 1, 2, 3)) * (times[first + 1] - times[first])
    end = times[inside[-1]] - origin
    beats = [time - origin for time in times if -0.01 <= time - origin <= end + 0.01]
    downbeats = [times[index] - origin for index in inside]
    lengths = [after - line for line, after in zip(inside, inside[1:])]
    moved = lambda notes: [  # noqa: E731
        (a - origin, min(b - origin, end), pitch, velocity) for a, b, pitch, velocity in notes if 0 <= a - origin < end - 0.05
    ]
    chords = [
        (max(0.0, float(a) - origin), min(end, float(b) - origin), name)
        for a, b, name in lines("chord_midi.txt") if float(b) > origin and float(a) - origin < end
    ]

    tune, others = moved(tracks["MELODY"]), moved([note for name, notes in tracks.items() if name != "MELODY" for note in notes])
    places = np.interp([note[0] for note in tune + others], beats, range(len(beats))).tolist()
    bar, freedom = drum_pattern(pick, places), pick.choice((0, 0.05, 0.12))
    lines_of_bass = pick.choices([bars for _often, bars in PATTERNS], weights=[often for often, _bars in PATTERNS], k=2)
    drums, bass = [], []
    for number, (start, after) in enumerate(zip(downbeats, downbeats[1:])):
        whole = lengths[number]
        at = lambda place: start + place * (after - start) / whole  # noqa: B023, E731
        drums += [(at(place), pitch, velocity) for place, pitch, velocity in varied(pick, bar, BAR, freedom) if place < whole - 0.1]
        for place, length, tone in lines_of_bass[number // 8 % 2]:
            if place >= whole:
                continue
            name = next((name for a, b, name in chords if a <= at(place) + 0.05 < b), "N")
            if name != "N":
                root = name.split(":")[0]
                pitch = 28 + (songs.STEPS[root[0]] + root.count("#") - root[1:].count("b") - 28) % 12 + (0, 7, 12, -1)[tone]
                bass.append((at(place), at(min(whole, place + 0.95 * length)), pitch, 88))
    if takes is not None:
        played = real_drummer(takes, pick, places, 60 * (len(beats) - 1) / (beats[-1] - beats[0]), len(downbeats) - 1)
        if not played:
            return None
        # The song may begin with a pickup, and a drummer may be a little early on the very first beat.
        first = int(np.argmin(np.abs(np.array(beats) - downbeats[0])))
        drums = []
        for place, pitch, velocity in played:
            bar_played = max(0, int((place + 0.1) // BAR))
            if place - bar_played * BAR < lengths[bar_played] - 0.1:
                place += first - sum(BAR - length for length in lengths[:bar_played])
                time = float(np.interp(place, range(-1, len(beats)), [2 * beats[0] - beats[1], *beats]))
                drums.append((time, pitch, velocity))
    key = next(iter(lines("key_audio.txt")), [None] * 3)[2]
    return {
        "melody": tune, "bass": bass, "drums": drums, "end": end,
        "accompaniment": others,
        "beats": beats, "downbeats": downbeats, "chords": chords, "key": key,
    }


def recording(
    song: dict[str, Any], name: str, soundfont: str, folder: Path, soft_drums: bool = False, finished: bool = False,
    sung: bool = False, kits: Path | None = None,
) -> Path:
    """Play the song, with tune, accompaniment, bass and drums about equally loud.

    ``soft_drums`` leaves the levels as the soundfont has them: the tune stands out, and the drums are far behind.
    With ``finished`` every part, and then the whole, is treated as in a studio (:mod:`studio`): rooms, amplifiers,
    tone controls, compression. With ``sung`` a made-up singer (:mod:`made_up_singer`) has the tune instead of a sampled
    instrument. ``kits`` is the folder of the recorded drum kits, for songs whose parts are played one by one.
    """
    songs.SECONDS, pick = song["end"] + 1, random.Random(name)
    parts = song["melody"], song["accompaniment"], song["bass"], song["drums"]
    messages = songs.arranged(parts, "pop", pick)
    for channel, program in song.get("instruments", {}).items():
        messages = [(time, bytes((message[0], program))) if message[0] == 0xC0 | channel else (time, message) for time, message in messages]
    if soft_drums:
        return songs.play(messages, soundfont, folder)
    mix, desk = np.zeros((round(songs.SECONDS * SAMPLE_RATE), 2)), np.random.default_rng(list(name.encode()))
    for channel in sorted({message[0] & 0x0F for _time, message in messages}):
        if sung and channel == TUNE_CHANNEL:
            voice = sing(song["melody"], np.random.default_rng(list(name.encode())), songs.SECONDS, rate=SAMPLE_RATE, words=True)
            audio = np.repeat(voice[:, None], 2, axis=1)
        elif kits and channel == songs.DRUMS:
            audio = np.repeat(_on_recorded_kit(messages, name, kits)[:, None], 2, axis=1)
        else:
            audio, _rate = sf.read(songs.play([item for item in messages if item[1][0] & 0x0F == channel], soundfont, folder))
        audio = audio[: len(mix)]
        if finished:
            audio = np.repeat(studio.part(audio.mean(axis=1), SAMPLE_RATE, desk, drums=channel == songs.DRUMS)[:, None], 2, axis=1)
        level = float(np.sqrt(np.mean(np.square(audio))))
        if level > 0:
            mix[: len(audio)] += audio * 10 ** (pick.uniform(-LOUDER_DB, LOUDER_DB) / 20) / level
    if finished:
        mix = np.repeat(studio.master(mix[:, 0], SAMPLE_RATE, desk)[:, None], 2, axis=1)
    wav = folder / "mix.wav"
    sf.write(wav, 0.9 * mix / np.abs(mix).max(), SAMPLE_RATE, subtype="PCM_16")
    return wav


def _on_recorded_kit(messages: Sequence[tuple[float, bytes]], name: str, folder: Path) -> np.ndarray:
    struck = [
        (time, _PLAIN_NOTES.get(message[1], message[1]), message[2])
        for time, message in messages
        if message[0] == 0x90 | songs.DRUMS and message[2] > 0
    ]
    kit, pick = recorded_kits.KITS[int(name) % len(recorded_kits.KITS)], np.random.default_rng(list(name.encode()))
    audio = np.zeros(round(songs.SECONDS * SAMPLE_RATE))
    recorded_kits.play(_recorded_kit(folder, kit), audio, [hit for hit in struck if hit[1] in KIND_OF], pick)
    return audio


@lru_cache(maxsize=2)
def _recorded_kit(folder: Path, kit: str) -> dict[int, list[list[np.ndarray]]]:
    return recorded_kits.load(folder, (kit,))[kit]


def draft(wav: Path, data: Path) -> dict[str, Any]:
    """Add a recording to a PopEx of its own, draft the score as the page does, and return it."""
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.main import create_app

    with TestClient(create_app(replace(Settings.from_env(), data_dir=data))) as client:
        with wav.open("rb") as file:
            job = client.post("/api/uploads", files={"file": ("song.wav", file, "audio/wav")}).json()["id"]
        client.post(f"/api/jobs/{job}/draft", json={"allowModelDownload": False}).raise_for_status()
        answer = client.get(f"/api/jobs/{job}/score/saved?includeMeasures=true")
        answer.raise_for_status()
        return answer.json()


def found_and_right(written: list[float], real: list[float], near: float) -> float:
    """Precision and recall in one, in percent."""
    matched, i, j = 0, 0, 0
    while i < len(written) and j < len(real):
        if abs(written[i] - real[j]) <= near:
            matched, i, j = matched + 1, i + 1, j + 1
        elif written[i] < real[j]:
            i += 1
        else:
            j += 1
    return 200 * matched / max(1, len(written) + len(real))


def compare(score: dict[str, Any], song: dict[str, Any], sung: bool = False) -> dict[str, float]:
    """How much of a draft is right, in percent. The notes of a ``sung`` tune may begin a little further off.

    A song in 12/8 may be written so, or in 6/8 with two bars in the place of one: its beats are dotted quarters then.
    """
    measures, beats, end = score["measures"], song["beats"], song["end"]
    steps = [b - a for a, b in zip(beats, beats[1:])]
    tempo, downbeats = score["timing"]["tempoBpm"], song["downbeats"]
    if score["timing"].get("compound") and divides_in_three(song):
        tempo /= 1.5
        if score["timing"]["beatsPerMeasure"] == 3:
            downbeats = beats[beats.index(downbeats[0]) :: BAR // 2]
    result = {"tempo": 100.0 * (abs(tempo * statistics.median(steps) / 60 - 1) < SAME_TEMPO)}
    starts = [measure["startSeconds"] for measure in measures]
    result["bars"] = found_and_right(
        [time for time in starts if downbeats[0] - 0.2 < time < end - 0.2], downbeats[:-1], BAR_LINE_SECONDS
    )
    result["key"] = 100.0 * (_signature(score) == _fifths(song["key"]))

    known = known_chords(song)
    right = 0.0
    for a, b, chord in _written_chords(score):
        right += sum(max(0.0, min(b, y) - max(a, x)) for x, y, real in known if real == chord)
    result["chords"] = 100 * right / max(1e-9, sum(b - a for a, b, _chord in known))

    meter, placed, matched = score["timing"]["beatsPerMeasure"], 0, 0
    notes = [(measure, note) for measure in measures for note in measure["notes"]]
    for line, kind in LINES.items():
        mine = [(measure, note) for measure, note in notes if note["sourceKind"] == kind]
        close = SUNG_NOTE_SECONDS if sung and line == "melody" else NOTE_ONSET_TOLERANCE_SECONDS
        found = note_f1(
            [(note["startSeconds"], note["midiNote"]) for _m, note in mine], [(a, p) for a, _b, p, _v in song[line]], near=close,
        )
        result[f"{line} right"], result[f"{line} found"] = found["precisionPercent"], found["recallPercent"]
        # Of the right notes, those that are written where they were played.
        for measure, note in mine:
            near = [a for a, _b, p, _v in song[line] if p == note["midiNote"] and abs(a - note["startSeconds"]) <= close]
            if near:
                length = (measure["endSeconds"] - measure["startSeconds"]) / meter
                place = measure["startSeconds"] + (note["quantizedBeat"] - measure["measureIndex"] * meter) * length
                matched, placed = matched + 1, placed + (abs(_beat(place, beats) - _beat(near[0], beats)) <= SAME_PLACE_BEATS)
    result["rhythm"] = 100 * placed / max(1, matched)

    hits = [hit for measure in measures for hit in measure["percussionHits"]]
    right, written, found, played = 0, 0, 0, 0
    for voices, pitches in DRUMS:
        mine = [(hit["rawTimeSeconds"], 0) for hit in hits if hit["broadVoice"] in voices]
        real, asked = ([(at, 0) for at in strokes(song, pitches, softest)] for softest in (0, SOFTEST_WRITTEN))
        right, written = right + note_f1(mine, real)["matched"], written + len(mine)
        found, played = found + note_f1(mine, asked)["matched"], played + len(asked)
    result["drums right"], result["drums found"] = 100 * right / max(1, written), 100 * found / max(1, played)
    return result


def _beat(time: float, beats: list[float]) -> float:
    index = max(0, min(len(beats) - 2, sum(beat <= time for beat in beats) - 1))
    return index + (time - beats[index]) / (beats[index + 1] - beats[index])


def known_chords(song: dict[str, Any]) -> list[tuple[float, float, tuple[int, str]]]:
    """The published chords, with the third that is played.

    The chords of POP909 were named by a program. It says major here and there where only the minor third is played,
    and the other way round. What is played counts then. A chord without a third stays as it is named.
    """
    played = [note for line in LINES for note in song[line]]
    known = []
    for start, end, name in song["chords"]:
        chord = _known_chord(name)
        if chord is None:
            continue
        steps = {
            (pitch - chord[0]) % 12 for a, b, pitch, _velocity in played
            if min(b, end) - max(a, start) > SOUNDS_SECONDS
        }
        if chord[1] == "maj" and 3 in steps and 4 not in steps:
            chord = chord[0], "min"
        elif chord[1] == "min" and 4 in steps and 3 not in steps:
            chord = chord[0], "maj"
        known.append((start, end, chord))
    return known


def _known_chord(name: str) -> tuple[int, str] | None:
    if ":" not in name:
        return None
    root, kind = name.split("/")[0].split(":")
    if kind.startswith(("hdim", "dim")):
        return parse_chord(root + "dim")
    minor = kind.startswith("min")
    if not minor and not kind.startswith(("maj", "7", "9", "11", "13")):
        return None  # suspended and augmented chords have no third to compare
    return parse_chord(root + ("m" if minor else ""))


def _written_chords(score: dict[str, Any], symbols: bool = False) -> list[tuple[float, float, Any]]:
    spans = []
    for measure in score["measures"]:
        start, end = measure["startSeconds"], measure["endSeconds"]
        length = (end - start) / score["timing"]["beatsPerMeasure"]
        changes = [(0, measure["chordSymbol"])] if measure.get("chordSymbol") else [
            (change["beat"], change["symbol"]) for change in measure.get("chordChanges") or ()
        ]
        for number, (beat, symbol) in enumerate(changes):
            chord = parse_chord(symbol)
            until = start + changes[number + 1][0] * length if number + 1 < len(changes) else end
            if chord is not None:
                spans.append((start + beat * length, until, symbol if symbols else chord))
    return spans


def _fifths(key: str | None) -> int | None:
    """The sharps (or, below zero, flats) of a key such as ``Gb:maj``, from -6 to 5."""
    if key is None:
        return None
    root, kind = key.split(":")
    pitch = songs.STEPS[root[0]] + root.count("#") - root[1:].count("b") + (3 if kind.startswith("min") else 0)
    return (pitch * 7 + 6) % 12 - 6


def _signature(score: dict[str, Any]) -> int | None:
    fifths = ((score.get("tonality") or {}).get("keySignature") or {}).get("fifths")
    return None if fifths is None else (fifths + 6) % 12 - 6


def measured(job: tuple[str, str, float, str | None, dict[str, Any]]) -> tuple[str, dict[str, float] | None]:
    path, soundfont, seconds, keep, how = job
    drummer, takes = not (how := dict(how)).pop("no_drums", False), how.pop("drummers", None)
    half_bars = how.pop("half_bars", False)
    folder = Path(path)
    low_voice = how.pop("low_voice", False)
    song = arrange(folder, seconds, takes, half_bars)
    if song is None:
        return folder.name, None
    if low_voice:
        song["melody"] = songs.for_low_voice(song["melody"])
    if not drummer:
        song["drums"] = []
    with tempfile.TemporaryDirectory(prefix="popex-measure-") as space:
        data = Path(keep) / folder.name if keep else Path(space) / "data"
        shutil.rmtree(data, ignore_errors=True)
        score = draft(recording(song, folder.name, soundfont, Path(space), **how), data)
    return folder.name, {name: round(value, 1) for name, value in compare(score, song, how.get("sung", False)).items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pop909", type=Path, required=True, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", required=True)
    parser.add_argument("--songs", type=int, default=40)
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    parser.add_argument("--soft-drums", action="store_true", help="leave the parts as loud as the soundfont has them")
    parser.add_argument("--finished", action="store_true", help="treat the parts and the whole as in a studio")
    parser.add_argument("--sung", action="store_true", help="have the tune sung by a made-up singer")
    parser.add_argument("--low-voice", action="store_true", help="have the tune in octaves where a low voice sings it")
    parser.add_argument("--no-drums", action="store_true", help="leave the drummer out, as in a demo")
    parser.add_argument("--drummers", type=Path, help="have real drummers play: the folder of the Groove MIDI Dataset (CC BY 4.0)")
    parser.add_argument("--kits", type=Path, help="have recorded drum kits: the folder with their samples")
    parser.add_argument("--half-bars", action="store_true", help="only passages with a bar of two beats inside")
    parser.add_argument("--save", type=Path, help="write the numbers of every song to this JSON file")
    parser.add_argument("--keep", help="keep the data folder of every song in this folder")
    options = parser.parse_args()
    if options.sung and options.soft_drums:
        parser.error("--sung needs parts of their own, which --soft-drums does not have")
    if options.kits and options.soft_drums:
        parser.error("--kits needs parts of their own, which --soft-drums does not have")
    how = {"soft_drums": options.soft_drums, "finished": options.finished, "sung": options.sung, "no_drums": options.no_drums}
    how |= {"drummers": options.drummers, "half_bars": options.half_bars, "low_voice": options.low_voice, "kits": options.kits}
    jobs = [
        (str(options.pop909 / "POP909" / name), options.soundfont, options.seconds, options.keep, how)
        for name in sorted(LEFT_OUT)
    ]
    results: dict[str, dict[str, float]] = {}
    with workers.pool(options.workers, spawn=True) as pool:
        for start in range(0, len(jobs), options.workers):
            for name, result in pool.map(measured, jobs[start : start + options.workers]):
                if result is not None and len(results) < options.songs:
                    results[name] = result
                    print(name, " ".join(f"{key} {value:.0f}" for key, value in result.items()), flush=True)
            if len(results) >= options.songs:
                break
    average = {key: round(statistics.mean(result[key] for result in results.values()), 1) for key in next(iter(results.values()))}
    print("average of", len(results), "songs:", " ".join(f"{key} {value}" for key, value in average.items()))
    if options.save:
        options.save.write_text(json.dumps({"average": average, "songs": results}, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
