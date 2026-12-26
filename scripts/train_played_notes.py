"""Make app/models/played-notes-v7.json from songs whose notes are known. Contributor tool.

    python scripts/train_played_notes.py --lieder ~/Lieder --pop909 ~/POP909-Dataset \\
        --soundfont FluidR3_GM.sf2 --soundfont MuseScore_General.sf3

The songs are art songs of the OpenScore Lieder Corpus (CC0) and pop songs of POP909
(MIT), each played for 42 seconds by FluidSynth with random instruments and volumes. Every
pop song is played once more with its chords struck in rhythm, as a strummed guitar
or a hammered piano does (``rhythmic_chords.py``), once with all parts about equally loud,
and once more finished as in a studio (``studio.py``). The app's note model hears them twice,
the second time with a lower limit, and the trees learn which of its notes were played. It hears the whole mix, and the accompaniment as a
separated stem, mostly with a little of the other instruments in it, and the tune as a
stem of its own, in two songs of five sung by a made-up singer (``made_up_singer.py``).
The second look learns from chances given by trees that did not know the song. Neither the
songs nor their audio are kept or shipped. The songs PopEx is tested on are left out. Needs ``fluidsynth`` on PATH, scikit-learn and lxml.
"""

from __future__ import annotations

import argparse
import bisect
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import pickle
import random
import sys
import tempfile
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import faint_notes, note_model, played_notes  # noqa: E402
from app.small_trees import dump_trees  # noqa: E402
from app.struck_notes import MIN_NOTES, Note  # noqa: E402
from made_up_singer import sing, with_singer  # noqa: E402
from rhythmic_chords import CHORD_SOUNDS, rhythmic_chords  # noqa: E402
import train_melody_line as songs  # noqa: E402
from train_tune_beats import KEPT  # noqa: E402

NEAR_SECONDS = 0.07
CHORDS_CHANNEL, BASS_CHANNEL, TUNE_CHANNEL = 0, 1, 2  # where train_melody_line plays the accompaniment and the tune
# The whole pop songs the accuracy in docs/struck-notes.md is measured on.
WHOLE_SONGS_FOR_TESTS = """
015 032 044 047 051 054 072 092 095 103 112 115 116 122 135 151 163 195 206 219 238 251 260 286 287 292 297
304 312 343 354 364 365 366 376 387 392 404 414 420 423 426 432 441 450 465 470 475 479 482 492 494 499 538
550 557 564 571 572 578 581 582 583 585 593 594 598 603 605 650 651 663 673 683 687 692 694 697 699 703 705
711 719 721 729 731 743 750 761 763 765 766 767 781 804 808 813 823 824 829 831 835 862 873 875 881 886 898
901 904
""".split()
MORE_SONGS_FOR_TESTS = """
064 067 071 076 081 148 155 160 169 187 191 222 235 310 311 352 371 380 385 398 399 483 484 507 530 539 575 590 591
636 664 676 680 689 717 754 778 853
""".split()
LEFT_OUT = {*songs.POP_KEPT_FOR_TESTS, *WHOLE_SONGS_FOR_TESTS, *KEPT, *MORE_SONGS_FOR_TESTS}

FOLDS = 5
#: How many trees and how many leaves each, for the first look and the second. A voice stem has fewer notes to learn from.
SIZES = {"mix": ((300, 31), (500, 63)), "stem": ((300, 31), (500, 63)), "voice": ((350, 24), (350, 24))}
#: With as much weight as the others, the songs with chords in rhythm cost pop songs more overtones than they gain.
#: One instrument alone has few notes, which would hardly count among all the others.
WEIGHTS = {"lied": 1.0, "pop": 1.0, "band": 1.0, "studio": 1.0, "rhythm": 0.5, "alone": 3.0}


def hear(job: tuple[str, int, str, str, tuple[str, ...]]) -> dict[str, dict[str, Any]] | None:
    """Play one song as a mix and as an accompaniment stem, and return what is heard in each.

    A ``band`` is a pop song with even levels, and a ``studio`` song is a band finished as recordings are.
    """
    kind, index, path, soundfont, sounds = job
    if "mix" in sounds and kind != "rhythm":  # mixed as for the melody, with some tunes sung
        made = one_alone(index, path, soundfont) if kind == "alone" else songs.played_song((kind, index, path, soundfont))
        judged = made and notes_and_signs(made[0], "mix", made[1])
        others = hear((kind, index, path, soundfont, tuple(sound for sound in sounds if sound != "mix"))) if len(sounds) > 1 else {}
        return {"mix": {**judged, "kind": kind, "index": index}, **others} if judged and others is not None else None
    pick = random.Random(f"{kind}{index}")
    song = songs.lied(Path(path), pick) if kind == "lied" else songs.pop_song(Path(path), pick)
    if song is None:
        return None
    if kind == "rhythm":
        song = (song[0], rhythmic_chords(Path(path), pick), *song[2:])
        sound_of_chords = bytes((0xC0 | CHORDS_CHANNEL, pick.choice(CHORD_SOUNDS)))
        events = songs.arranged(song, "pop", pick)
        events = [(at, sound_of_chords if message[0] == sound_of_chords[0] else message) for at, message in events]
        sounds = tuple(sound for sound in sounds if sound != "voice")  # the tune is the same as in the pop song
    else:
        events = songs.arranged(song, kind, pick)
    heard = {}
    with tempfile.TemporaryDirectory() as folder:
        for sound in sounds:
            if sound == "mix":
                audio, parts = note_model._read_audio(songs.play(events, soundfont, Path(folder))), song[:3]
            elif sound == "stem":
                audio, parts = stem_of_chords(events, soundfont, Path(folder), f"{kind}{index}", index % 4 == 0), song[1:2]
            else:
                # The same song once more, sometimes with the tune on the instrument of the chords.
                pick = random.Random(f"{kind}{index}")
                again = songs.lied(Path(path), pick) if kind == "lied" else songs.pop_song(Path(path), pick)
                audio, parts = stem_of_voice(songs.arranged(again, kind, pick, alike=index % 5 == 4), again[0], soundfont, Path(folder), kind, index), again[:1]
            judged = notes_and_signs(audio, sound, parts)
            if judged is None:
                return None
            heard[sound] = {**judged, "kind": kind, "index": index}
    return heard


def one_alone(index: int, path: str, soundfont: str) -> tuple[np.ndarray, tuple[songs.Played]] | None:
    """The tune of a pop song without anything beside it, sung in one of three, or, in every third song, its bass."""
    pick = random.Random(f"alone{index}")
    song = songs.pop_song(Path(path), pick)
    if song is None:
        return None
    if index % 3 == 1:
        voice = sing(song[0], np.random.default_rng([index, 5]), songs.SECONDS)
        return (0.5 * voice / (np.abs(voice).max() + 1e-9)).astype(np.float32), song[:1]
    channel, part = (BASS_CHANNEL, song[2]) if index % 3 == 2 else (TUNE_CHANNEL, song[0])
    events = [event for event in songs.arranged(song, "pop", pick) if event[1][0] & 15 == channel]
    with tempfile.TemporaryDirectory() as folder:
        return note_model._read_audio(songs.play(events, soundfont, Path(folder))), (part,)


def is_heard(kind: str, index: int, sound: str) -> bool:
    """Half of the songs with chords in rhythm are heard as a mix, and half of the art songs as stems. A band has the stems of a pop song."""
    return kind != "rhythm" or index % 2 == 0 if sound == "mix" else kind in ("pop", "rhythm") or kind == "lied" and index % 2 == 0


def stem_of_chords(events: list, soundfont: str, folder: Path, name: str, clean: bool) -> np.ndarray:
    """The accompaniment alone. Unless it is ``clean``, the rest of the song is 16 to 34 dB down in it."""
    of_chords = [event for event in events if event[1][0] & 15 == CHORDS_CHANNEL]
    stem = note_model._read_audio(songs.play(of_chords, soundfont, folder))
    if clean:
        return stem
    others = [event for event in events if event[1][0] & 15 != CHORDS_CHANNEL]
    rest = random.Random(f"leak{name}").uniform(0.02, 0.16) * note_model._read_audio(songs.play(others, soundfont, folder))
    stem = np.pad(stem, (0, max(0, len(rest) - len(stem))))
    stem[: len(rest)] += rest
    return stem


def stem_of_voice(events: list, tune: songs.Played, soundfont: str, folder: Path, kind: str, index: int) -> np.ndarray:
    """The tune alone, sung in two songs of five. In three of four the rest of the song is 16 to 34 dB down in it."""
    on_the_tune = lambda event: event[1][0] & 15 == TUNE_CHANNEL  # noqa: E731
    rest = note_model._read_audio(songs.play([event for event in events if not on_the_tune(event)], soundfont, folder))
    if index % 5 < 2:
        both = with_singer(rest.copy(), tune, np.random.default_rng([index, len(kind)]), songs.SECONDS)
        length = min(len(both), len(rest))
        voice = (both[:length] - rest[:length]).astype(np.float32)
    else:
        voice = note_model._read_audio(songs.play([event for event in events if on_the_tune(event)], soundfont, folder))
    if index % 4:
        voice = np.pad(voice, (0, max(0, len(rest) - len(voice))))
        voice[: len(rest)] += random.Random(f"voice{kind}{index}").uniform(0.02, 0.16) * rest
    return voice


def notes_and_signs(audio: np.ndarray, sound: str, parts: Sequence[songs.Played]) -> dict[str, Any] | None:
    """Its sure and soft notes, their signs at the first look, and whether they were played."""
    if sound == "voice":
        settings = note_model._SOURCE_SETTINGS["vocals"]
        activations = note_model.model_activations(audio)
        notes = note_model._decoded(activations, settings, audio)
        struck = note_model.struck_strengths(notes, activations)
        faintly = {**faint_notes.FAINT_SETTINGS, "min_hz": settings["min_hz"], "max_hz": settings["max_hz"]}
    else:
        activations, notes, struck = note_model.hear_chords(audio, sound)
        faintly = faint_notes.FAINT_IN_A_MIX if sound == "mix" else faint_notes.FAINT_SETTINGS
    if len(notes) < MIN_NOTES:
        return None
    soft = faint_notes.not_heard_before(note_model._decoded(activations, faintly, audio), notes)
    struck = {**struck, **note_model.struck_strengths(soft, activations)}
    times = note_model._frame_times(len(activations["onset"]))
    signs = played_notes.first_signs(notes, soft, struck, activations, times, audio)
    return {
        "notes": notes, "soft": soft, "signs": tuple(part.astype(np.float32) for part in signs),
        "played": (were_played(notes, parts) > 0, were_played(soft, parts) > 0),
    }


def were_played(notes: list[Note], parts: Sequence[songs.Played]) -> np.ndarray:
    """Whether each heard note starts where one of its pitch does."""
    played: dict[int, list[float]] = {}
    for part in parts:
        for start, _end, pitch, _velocity in part:
            if start < songs.SECONDS - 1:
                played.setdefault(pitch, []).append(start)
    for starts in played.values():
        starts.sort()

    def real(start: float, midi: int) -> bool:
        starts = played.get(midi, [])
        at = bisect.bisect_left(starts, start - NEAR_SECONDS)
        return at < len(starts) and starts[at] < start + NEAR_SECONDS

    return np.array([real(note[0], note[2]) for note in notes], dtype=float)


def trees(heard: list[dict[str, Any]], key: str, part: int, sound: str) -> Any:
    from sklearn.ensemble import HistGradientBoostingClassifier

    count, leaves = SIZES[sound][key == "again"]
    model = HistGradientBoostingClassifier(
        max_iter=count, max_leaf_nodes=leaves, learning_rate=0.06, l2_regularization=10.0, min_samples_leaf=40, random_state=0
    )
    played = [song["played"][part] for song in heard]
    weights = [np.full(len(of_song), WEIGHTS[song["kind"]]) for of_song, song in zip(played, heard)]
    return model.fit(np.concatenate([song[key][part] for song in heard]), np.concatenate(played), sample_weight=np.concatenate(weights))


def chance(model: Any, rows: np.ndarray) -> np.ndarray:
    return model.predict_proba(rows)[:, 1] if len(rows) else np.zeros(0)


def look_again(heard: list[dict[str, Any]], sound: str) -> None:
    """The signs of the second look, from chances given by trees that did not know the song in either form.

    The songs are shared out by their number, so that every fold holds songs of every kind.
    """
    for fold in range(FOLDS):
        others = [song for song in heard if song["index"] % FOLDS != fold]
        first = [trees(others, "signs", part, sound) for part in (0, 1)]
        for song in (song for song in heard if song["index"] % FOLDS == fold):
            chances = tuple(chance(first[part], song["signs"][part]) for part in (0, 1))
            again = played_notes.second_signs(song["notes"], song["soft"], song["signs"], chances)
            song["again"] = tuple(part.astype(np.float32) for part in again)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lieder", type=Path, required=True, help="a clone of OpenScore/Lieder")
    parser.add_argument("--pop909", type=Path, required=True, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", default=[], help="give several to share the songs among them")
    parser.add_argument("--songs", type=int, default=400, help="songs of each kind")
    parser.add_argument("--sound", action="append", choices=played_notes.SOUNDS, default=[], help="only this one; all by default")
    parser.add_argument("--save-songs", type=Path)
    parser.add_argument("--load-songs", type=Path)
    parser.add_argument("--output", type=Path, default=played_notes._MODEL_PATH)
    options = parser.parse_args()
    options.sound = options.sound or list(played_notes.SOUNDS)
    if options.load_songs:
        heard = pickle.loads(options.load_songs.read_bytes())
    else:
        lieder = [p for p in sorted(options.lieder.rglob("*.mxl")) if not any(name in str(p) for name in songs.KEPT_FOR_TESTS)]
        pop = [p for p in sorted((options.pop909 / "POP909").iterdir()) if p.is_dir() and p.name not in LEFT_OUT]
        jobs = [
            (kind, i, str(paths[(i * stride) % len(paths)]), options.soundfont[i % len(options.soundfont)], sounds)
            for i in range(options.songs)
            for kind, paths, stride in (("lied", lieder, 127), ("pop", pop, 61), ("rhythm", pop, 61), ("band", pop, 67), ("studio", pop, 71), ("alone", pop, 73))
            if (sounds := tuple(sound for sound in options.sound if is_heard(kind, i, sound)))
        ]
        with ProcessPoolExecutor() as pool:
            songs_heard = [item for item in pool.map(hear, jobs, chunksize=2) if item]
        heard = {sound: [song[sound] for song in songs_heard if sound in song] for sound in options.sound}
        if options.save_songs:
            options.save_songs.write_bytes(pickle.dumps(heard))
    saved: dict[str, Any] = {
        "version": played_notes.PLAYED_NOTES_VERSION, "signs": [played_notes.FIRST_COUNT, played_notes.SECOND_COUNT],
        "songs": {sound: len(of_sound) for sound, of_sound in heard.items()},
    }
    if options.output.exists() and set(options.sound) < set(played_notes.SOUNDS):  # the other sounds stay as they are
        known = json.loads(options.output.read_text(encoding="utf-8"))
        saved = {**known, **saved, "songs": {**known["songs"], **saved["songs"]}}
    for sound, of_sound in heard.items():
        look_again(of_sound, sound)
        saved[sound] = {
            look: dump_trees(trees(of_sound, "signs" if index < 2 else "again", index % 2, sound))
            for index, look in enumerate(played_notes.LOOKS)
        }
        counts = [sum(len(song["played"][part]) for song in of_sound) for part in (0, 1)]
        print(sound, len(of_sound), "songs,", counts[0], "sure and", counts[1], "soft notes", flush=True)
    options.output.write_text(json.dumps(saved, separators=(",", ":")) + "\n", encoding="utf-8")
    print(options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
