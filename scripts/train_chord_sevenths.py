"""Make app/models/chord-sevenths-v1.json from songs with known chords. Contributor tool.

    python scripts/train_chord_sevenths.py --pop909 ~/POP909-Dataset \\
        --soundfont FluidR3_GM.sf2 --soundfont MuseScore_General.sf3

Songs of POP909 (MIT) are played for 42 seconds by FluidSynth as in ``train_chord_chances.py``. The app hears the
whole mix, and in every second song also the accompaniment and the bass as separated stems, mostly with a little of
the other instruments in them. The trees for stems learn from the mixes too, since there are more of them. The trees learn which of the annotated major and minor chords carry a seventh. The
second look learns from chances given by trees that did not know the song. Neither the songs nor their audio are kept
or shipped. The songs PopEx is tested on are left out. Needs ``fluidsynth`` on PATH and scikit-learn.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import pickle
import random
import sys
import tempfile
from typing import Any

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import audio_chords, chord_sevenths, note_model  # noqa: E402
from app.chord_sevenths import AGAIN_COUNT, LEAST_CHANCE, QUESTIONS, SIGN_COUNT, SOUNDS, HeardNote, Triad, seventh_signs, signs_again  # noqa: E402
from app.faint_notes import SOFT_WARNING  # noqa: E402
from app.note_model import ECHO_WARNING  # noqa: E402
from app.small_trees import dump_trees  # noqa: E402
import train_bass_strikes as basses  # noqa: E402
import train_chord_chances as chords  # noqa: E402
import train_melody_line as songs  # noqa: E402
from train_played_notes import LEFT_OUT, stem_of_chords  # noqa: E402

NONE, MINOR_SEVENTH, MAJOR_SEVENTH = 0, 1, 2
FOLDS = 5
MOST_BEATS = 4  # a longer chord counts no more than this
RATE = 22_050


def seventh_of(name: str) -> tuple[int, bool, int] | None:
    """``C:min7/b7`` as root, minor and seventh; ``None`` where there is no major or minor triad."""
    named = chords.chord(name)
    if named is None or named[1] not in (chords.MAJOR, chords.MINOR):
        return None
    quality = name.partition(":")[2].partition("/")[0]
    if named[1] == chords.MINOR:
        return named[0], True, MINOR_SEVENTH if quality.startswith(("min7", "min9", "min11")) else NONE
    if quality.startswith(("maj7", "maj9")):
        return named[0], False, MAJOR_SEVENTH
    return named[0], False, MINOR_SEVENTH if quality.startswith(("7", "9", "11", "13")) else NONE


def known_chords(labels: list[str]) -> tuple[list[Triad], np.ndarray]:
    """The triads of a song, as long as root and third stay, and the seventh most of each has."""
    named = [seventh_of(label) for label in labels]
    triads, truth, first = [], [], 0
    for step in range(1, len(named) + 1):
        if step < len(named) and (named[step] or ())[:2] == (named[first] or ())[:2]:
            continue
        if named[first] is not None:
            sevenths = [each[2] for each in named[first:step]]
            likeliest = max((MINOR_SEVENTH, MAJOR_SEVENTH), key=sevenths.count)
            triads.append(Triad(first, step, named[first][0], named[first][1]))
            truth.append(likeliest if 2 * sevenths.count(likeliest) >= len(sevenths) else NONE)
        first = step
    return triads, np.array(truth, dtype=int)


def heard_notes(lines: list[dict[str, Any]]) -> list[HeardNote]:
    return [
        HeardNote(
            event["startSeconds"], event["endSeconds"], event["midiNote"], event["confidence"], event["sourceKind"],
            ECHO_WARNING in event["warnings"], SOFT_WARNING in event["warnings"],
        )
        for line in lines for event in line["events"]
    ]


def hear(job: tuple[int, str, str]) -> dict[str, Any] | None:
    """Play one song and return the notes and the sound of every beat, and its chord."""
    index, path, soundfont = job
    folder, pick = Path(path), random.Random(f"sev{index}")
    song = songs.pop_song(folder, pick)
    tune = sorted(songs.read_midi(folder / f"{folder.name}.mid")["MELODY"])
    origin = tune[len(tune) // 3][0] - 0.5
    marks = [(float(row[0]) - origin, float(row[2])) for row in chords.rows(folder / "beat_midi.txt")]
    first = next((number for number, (time, down) in enumerate(marks) if time >= 0.2 and down == 1), len(marks))
    beats = [time for time, _down in marks[first:] if time < songs.SECONDS - 1]
    if len(beats) < 24:
        return None
    named = [(float(a) - origin, float(b) - origin, name) for a, b, name in chords.rows(folder / "chord_midi.txt")]
    bass = chords.bass_line([(a, b, chords.chord(name)) for a, b, name in named], beats, pick) if pick.random() < 0.9 else []
    sound, volume, channel = pick.choice(basses.BASS_SOUNDS), pick.randint(76, 112), basses.BASS_CHANNEL
    events = [
        (time, bytes((0xC0 | channel, sound)) if message[0] == 0xC0 | channel
         else bytes((0xB0 | channel, 7, volume)) if message[0] == 0xB0 | channel else message)
        for time, message in songs.arranged((song[0], song[1], bass, song[3]), "pop", pick)
    ]
    near = np.random.default_rng(index).normal(0, chords.JITTER_SECONDS, len(beats)) + beats
    edges = [(max(0.0, a), max(a + 1e-3, b)) for a, b in zip(near, near[1:])]
    labels = [next((name for start, end, name in named if start <= (a + b) / 2 < end), "N") for a, b in zip(beats, beats[1:])]
    heard: dict[str, Any] = {"index": index, "edges": edges, "labels": labels}
    with tempfile.TemporaryDirectory() as scratch:
        here = Path(scratch)
        wav = songs.play(events, soundfont, here)
        lines = note_model.transcribe_mix_lines(wav)
        harmonic, _percussive = audio_chords._harmonic_and_percussive(audio_chords.load_audio(wav))
        heard["mix"] = {"notes": heard_notes(lines), "middle": audio_chords._sound_per_beat(harmonic, harmonic, edges, 0.0)[0]}
        if index % 2 == 0:
            other = stem_of_chords(events, soundfont, here, f"sev{index}", index % 8 == 0)
            low = note_model._read_audio(songs.play([event for event in events if event[1][0] & 15 == channel], soundfont, here))
            sf.write(here / "other.wav", np.pad(other, (0, max(0, len(low) - len(other)))), RATE)
            sf.write(here / "bass.wav", np.pad(low, (0, max(0, len(other) - len(low)))), RATE)
            stems = [("other", True), ("bass", bool(bass))]
            lines = [note_model.transcribe_notes(here / f"{kind}.wav", source_kind=kind) for kind, plays in stems if plays]
            accompaniment, bass_audio = (audio_chords.load_audio(here / f"{kind}.wav") for kind, _plays in stems)
            length = min(len(accompaniment), len(bass_audio))
            middle = audio_chords._sound_per_beat(accompaniment[:length], bass_audio[:length], edges, 0.0)[0]
            heard["stems"] = {"notes": heard_notes(lines), "middle": middle}
    return heard


def rows_of(song: dict[str, Any], sound: str) -> dict[str, Any] | None:
    triads, truth = known_chords(song["labels"])
    if sound not in song or not triads:
        return None
    notes = [HeardNote(*note) for note in song[sound]["notes"]]
    signs = seventh_signs(triads, notes, song["edges"], song[sound]["middle"])
    return {"index": song["index"], "triads": triads, "truth": truth, "signs": signs}


def trees(of_songs: list[dict[str, Any]], key: str, seventh: int) -> Any:
    from sklearn.ensemble import HistGradientBoostingClassifier

    rows, truth = np.concatenate([song[key] for song in of_songs]), np.concatenate([song["truth"] for song in of_songs])
    asked = rows[:, 1] == 0 if seventh == MAJOR_SEVENTH else np.ones(len(rows), dtype=bool)
    model = HistGradientBoostingClassifier(
        max_iter=150, max_leaf_nodes=8, learning_rate=0.06, min_samples_leaf=25, l2_regularization=5.0, random_state=0
    )
    return model.fit(rows[asked], truth[asked] == seventh, sample_weight=np.minimum(rows[asked, 0], MOST_BEATS))


def ask(models: list[Any], rows: np.ndarray) -> np.ndarray:
    chances = np.stack([model.predict_proba(rows)[:, 1] for model in models], axis=1)
    chances[rows[:, 1] > 0, 1] = 0.0
    return chances


def look_again(of_songs: list[dict[str, Any]], others: list[dict[str, Any]] | None = None) -> None:
    """The signs of the second look, from chances given by trees that did not know the song."""
    for fold in range(FOLDS if others is None else 1):
        known = others if others is not None else [song for song in of_songs if song["index"] // FOLDS % FOLDS != fold]
        models = [trees(known, "signs", seventh) for seventh in (MINOR_SEVENTH, MAJOR_SEVENTH)]
        for song in of_songs:
            if others is not None or song["index"] // FOLDS % FOLDS == fold:
                song["again"] = signs_again(song["triads"], song["signs"], ask(models, song["signs"]))


def report(sound: str, of_songs: list[dict[str, Any]], more: list[dict[str, Any]]) -> None:
    """How well sevenths are named in songs the trees did not learn from."""
    named, truth, beats = [], [], []
    for fold in range(FOLDS):
        known = [dict(song) for song in [*of_songs, *more] if song["index"] % FOLDS != fold]
        left_out = [dict(song) for song in of_songs if song["index"] % FOLDS == fold]
        look_again(known)
        look_again(left_out, known)
        models = [trees(known, "again", seventh) for seventh in (MINOR_SEVENTH, MAJOR_SEVENTH)]
        for song in left_out:
            chances = ask(models, song["again"])
            named.append(np.where(chances.max(axis=1) >= LEAST_CHANCE, 1 + chances.argmax(axis=1), NONE))
            truth.append(song["truth"])
            beats.append(song["signs"][:, 0])
    named, truth, beats = (np.concatenate(each) for each in (named, truth, beats))
    right = beats[(named == truth) & (truth != NONE)].sum()
    print(
        f"{sound}: {100 * right / beats[truth != NONE].sum():.0f}% of the sevenths named, {100 * right / beats[named != NONE].sum():.0f}% of the"
        f" named ones right; {100 * beats[named == truth].sum() / beats.sum():.1f}% of the time right, {100 * beats[truth == NONE].sum() / beats.sum():.1f}%"
        " without naming any", flush=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pop909", type=Path, required=True, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", default=[], help="give two to share the songs among them")
    parser.add_argument("--songs", type=int, default=640)
    parser.add_argument("--sound", action="append", choices=SOUNDS, default=[], help="only this one; all by default")
    parser.add_argument("--save-songs", type=Path)
    parser.add_argument("--load-songs", type=Path)
    parser.add_argument("--output", type=Path, default=chord_sevenths._MODEL_PATH)
    options = parser.parse_args()
    if options.load_songs:
        heard = pickle.loads(options.load_songs.read_bytes())
    else:
        folders = [p for p in sorted((options.pop909 / "POP909").iterdir()) if p.is_dir() and p.name not in LEFT_OUT]
        fonts = options.soundfont
        jobs = [(i, str(folders[(i * 61) % len(folders)]), fonts[i // 2 % len(fonts)]) for i in range(options.songs)]
        with ProcessPoolExecutor() as pool:
            heard = [song for song in pool.map(hear, jobs, chunksize=2) if song]
        if options.save_songs:
            options.save_songs.write_bytes(pickle.dumps(heard))
    model: dict[str, Any] = {"version": chord_sevenths.CHORD_SEVENTHS_VERSION, "signs": [SIGN_COUNT, AGAIN_COUNT], "songs": {}}
    if options.sound and options.output.exists():  # the other sound stays as it is
        model = json.loads(options.output.read_text(encoding="utf-8"))
    for sound in options.sound or SOUNDS:
        of_songs = [rows for song in heard if (rows := rows_of(song, sound))]
        more = [rows for song in heard if (rows := rows_of(song, "mix"))] if sound == "stems" else []
        report(sound, of_songs, more)
        of_songs = [*of_songs, *more]
        look_again(of_songs)
        model["songs"][sound] = len(of_songs)
        model[sound] = {
            question: dump_trees(trees(of_songs, "again" if index > 1 else "signs", (MINOR_SEVENTH, MAJOR_SEVENTH)[index % 2]))
            for index, question in enumerate(QUESTIONS)
        }
    options.output.write_text(json.dumps(model, separators=(",", ":")) + "\n", encoding="utf-8")
    print(options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
