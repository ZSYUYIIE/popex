# Played notes and echoes in a full mix

Without separated stems, PopEx hears a whole band as if it were one instrument. The melody and the bass line are picked from what it hears; everything else is the chords line. `struck-notes-v1` ([`app/struck_notes.py`](../app/struck_notes.py)) tells which notes of that line are really played.

## Why

On 110 whole pop songs with known notes, the melody and the bass line are right for 94% and 97% of their notes. The chords line was right for 51%. A quarter of it were notes that were still sounding, heard as struck again when a drum or another chord came in, and a fifth were overtones, mostly of the bass. The accompaniment was full of notes nobody played.

## How it works

1. **Signs.** Forty-one numbers describe every note of the mix: its strength and length, how surely the note model heard it struck, the last note of the same pitch and how long it had been over, the notes that start at the same moment, the stronger notes that sound an octave, a twelfth, two octaves and so on below it, whether the sound dipped before it, and how much else began just then.
2. **A chance.** Small decision trees turn them into the chance that the note was struck where it is.
3. **An echo that follows its own note** (a chance under 0.4, and at most 120 ms after the last note of its pitch) makes that note longer, as in the melody and the bass.
4. **Any other echo is marked** in the saved transcription and left out of the score. The review notes say how many. Nothing heard is deleted: the transcription keeps the note with its evidence, and a note that is missed can be added while editing.

With fewer than 24 notes nothing is judged. It runs in under a second for a song, with NumPy.

## The model

`app/models/struck-notes-v1.json` holds the trees as plain numbers. `scripts/train_struck_notes.py` makes it from the songs of the [melody model](melody-line.md): 240 of the OpenScore Lieder Corpus (CC0) and 240 of POP909 (MIT), 42 seconds of each, played by FluidSynth with random instruments and volumes and heard by the app's own note model. No song, note or sound is part of PopEx. The songs it is tested on are left out.

## Accuracy

Notes of the chords line, on songs the trees never saw. A note is right when one of its pitch starts within 70 ms.

| Songs | Right before | Right now | Played notes kept |
| --- | --- | --- | --- |
| 110 whole pop songs with bass and drums | 51% | 85% | 91% |
| 60 art songs, voice and piano (a trial with a quarter of the training songs left out) | 72% | 94% | 93% |

In 30 of the whole songs, drafted by the app before and after, 24,000 of 53,600 chord notes went and the rest is 84% right (51% before). The melody, the bass, the chord symbols (92.9% of beats right) and the key signatures (96.9% of bars) came out the same, and so did the bar lines, but for one song.

## Limits

- One played note in eleven of the chords line is taken for an echo. A soft inner note under a loud chord is the usual case.
- The songs are played by sampled instruments. A real recording has more reverb and more layers, so expect less.
- Only the chords line of a full mix is judged. Notes from separated stems are not.
