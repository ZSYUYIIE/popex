"""Make app/models/struck-notes-v2.json from songs whose notes are known. Contributor tool.

    python scripts/train_struck_notes.py --lieder ~/Lieder --pop909 ~/POP909-Dataset \\
        --soundfont FluidR3_GM.sf2 --soundfont MuseScore_General.sf3

The songs are those of ``train_melody_line.py``: art songs of the OpenScore Lieder
Corpus (CC0) and pop songs of POP909 (MIT), each played for 42 seconds by
FluidSynth with random instruments and volumes. The app's note model hears them,
and the trees learn which of the heard notes, melody and bass aside, start where a
note of that pitch was really played. A second set learns the same from the
accompaniment alone, with the rest of the song faintly behind it, as in a stem. Neither the songs nor their audio are kept or
shipped. The songs PopEx is tested on are left out. Needs ``fluidsynth`` on PATH,
scikit-learn and lxml.
"""

from __future__ import annotations

import argparse
import bisect
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import random
import sys
import tempfile
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import note_model, struck_notes  # noqa: E402
from app.note_tones import note_tones  # noqa: E402
from app.small_trees import dump_trees  # noqa: E402
import train_melody_line as songs  # noqa: E402

NEAR_SECONDS = 0.07
CHORDS_CHANNEL = 0  # where train_melody_line plays the accompaniment
# The whole pop songs the accuracy in docs/struck-notes.md is measured on.
WHOLE_SONGS_FOR_TESTS = """
015 032 044 047 051 054 072 092 095 103 112 115 116 122 135 151 163 195 206 219 238 251 260 286 287 292 297
304 312 343 354 364 365 366 376 387 392 404 414 420 423 426 432 441 450 465 470 475 479 482 492 494 499 538
550 557 564 571 572 578 581 582 583 585 593 594 598 603 605 650 651 663 673 683 687 692 694 697 699 703 705
711 719 721 729 731 743 750 761 763 765 766 767 781 804 808 813 823 824 829 831 835 862 873 875 881 886 898
901 904
""".split()


Heard = tuple[np.ndarray, np.ndarray]  # the signs of every note, and whether it was played


def performed(job: tuple[str, int, str, str]) -> list[tuple[str, np.ndarray, Sequence[songs.Played]]] | None:
    """Play one song as a mix and as an accompaniment stem: the sound's name, its audio and the notes in it."""
    kind, index, path, soundfont = job
    pick = random.Random(f"{kind}{index}")
    song = songs.lied(Path(path), pick) if kind == "lied" else songs.pop_song(Path(path), pick)
    if song is None:
        return None
    return as_mix_and_stem(song, songs.arranged(song, kind, pick), f"{kind}{index}", index, soundfont)


def as_mix_and_stem(
    song: Sequence[Any], events: list[tuple[float, bytes]], name: str, index: int, soundfont: str
) -> list[tuple[str, np.ndarray, Sequence[songs.Played]]]:
    of_chords = [event for event in events if event[1][0] & 15 == CHORDS_CHANNEL]
    others = [event for event in events if event[1][0] & 15 != CHORDS_CHANNEL]
    # Every fourth stem is clean; in the others the rest of the song is 16 to 34 dB down.
    leak = 0.0 if index % 4 == 0 else random.Random(f"leak{name}").uniform(0.02, 0.16)
    with tempfile.TemporaryDirectory() as folder:
        mix = note_model._read_audio(songs.play(events, soundfont, Path(folder)))
        stem = note_model._read_audio(songs.play(of_chords, soundfont, Path(folder)))
        if leak:
            rest = leak * note_model._read_audio(songs.play(others, soundfont, Path(folder)))
            stem = np.pad(stem, (0, max(0, len(rest) - len(stem))))
            stem[: len(rest)] += rest
    return [("mix", mix, song[:3]), ("stem", stem, song[1:2])]


def hear(job: tuple[str, int, str, str]) -> dict[str, Heard] | None:
    """What is heard of the chords of one song, as a mix and as an accompaniment stem."""
    performances = performed(job)
    if performances is None:
        return None
    heard = {}
    for sound, audio, parts in performances:
        activations, notes, struck = note_model.hear_chords(audio, sound)
        if len(notes) < struck_notes.MIN_NOTES:
            return None
        signs = struck_notes.echo_signs(notes, struck, activations, note_model._frame_times(len(activations["onset"])))
        judged = notes if sound == "stem" else note_model.split_mix_lines(
            notes, struck=struck, tones=note_tones(audio, notes)
        )["mix_chords"]
        chords = {(note[0], note[2]) for note in judged}
        rows = [row for row, note in enumerate(notes) if (note[0], note[2]) in chords]
        heard[sound] = signs[rows], were_played([notes[row] for row in rows], parts)
    return heard


def were_played(notes: list[struck_notes.Note], parts: Sequence[songs.Played]) -> np.ndarray:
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


def training_jobs(lieder_folder: Path, pop_folder: Path, soundfonts: Sequence[str], count: int) -> list[tuple[str, int, str, str]]:
    """``count`` songs of each kind, without those PopEx is tested on."""
    kept = {*songs.POP_KEPT_FOR_TESTS, *WHOLE_SONGS_FOR_TESTS}
    lieder = [p for p in sorted(lieder_folder.rglob("*.mxl")) if not any(name in str(p) for name in songs.KEPT_FOR_TESTS)]
    pop = [p for p in sorted((pop_folder / "POP909").iterdir()) if p.is_dir() and p.name not in kept]
    return [
        (kind, i, str(paths[(i * stride) % len(paths)]), soundfonts[i % len(soundfonts)])
        for i in range(count)
        for kind, paths, stride in (("lied", lieder, 127), ("pop", pop, 61))
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lieder", type=Path, required=True, help="a clone of OpenScore/Lieder")
    parser.add_argument("--pop909", type=Path, required=True, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", required=True, help="give several to share the songs among them")
    parser.add_argument("--songs", type=int, default=240, help="songs of each kind")
    parser.add_argument("--output", type=Path, default=struck_notes._MODEL_PATH)
    options = parser.parse_args()
    jobs = training_jobs(options.lieder, options.pop909, options.soundfont, options.songs)
    with ProcessPoolExecutor() as pool:
        heard = [item for item in pool.map(hear, jobs, chunksize=2) if item]

    from sklearn.ensemble import HistGradientBoostingClassifier

    saved: dict[str, Any] = {
        "version": struck_notes.STRUCK_NOTES_VERSION, "features": struck_notes.FEATURE_COUNT, "songs": len(heard),
    }
    for sound in struck_notes.SOUNDS:
        rows, truth = (np.concatenate(part) for part in zip(*(item[sound] for item in heard)))
        model = HistGradientBoostingClassifier(
            max_iter=200, max_leaf_nodes=20, learning_rate=0.08, l2_regularization=5.0, random_state=0
        )
        saved[sound] = dump_trees(model.fit(rows, truth))
        print(sound, len(truth), "notes,", f"{truth.mean():.0%} played")
    options.output.write_text(json.dumps(saved, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(heard), "songs;", options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
