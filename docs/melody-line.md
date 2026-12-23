# The melody of a full mix

Without separated stems, PopEx hears every note of the recording together. `melody-line-v1` (`app/melody_line.py`) picks the notes that are the tune. Until `stem-notes-onset-v10` the melody was simply the highest note, which works for a lead sheet and fails for a song with piano, where the accompaniment often plays above the voice.

## How it works

1. **Candidates.** Notes at or above G3 that last at least 100 ms and are not a struck overtone of a stronger note. With fewer than 24 of them there is too little to compare, and the highest note is kept as before, as it is when nothing sounds like a tune.
2. **Each note by itself.** Seventeen signs describe it: its loudness against the song's usual note and against what sounds with it, its length, how many notes sound above it and for how long, the distance to the next note above and below, how many notes start with it, how sharply it is struck (a voice or a violin starts softer than a piano), its place in the song's register, and doubled octaves.
3. **Each note among its neighbours.** Small decision trees give every note a chance of being the tune. Five more signs then say how the note fits the notes around it that already look like the tune: the distance from their register, the size of the step to the next ones, and the likeliest note it clashes with.
4. **One line.** The melody is the set of notes that do not clash and are together the likeliest. A small overlap is legato and no clash. Notes that are not picked stay in the chords line, so nothing that was heard is lost.

Everything runs on the CPU with NumPy, in well under a second for a song.

## The model

`app/models/melody-line-v1.json` holds the trees as plain numbers. `scripts/train_melody_line.py` makes it from 240 songs of the OpenScore Lieder Corpus (CC0) and 240 of POP909 (MIT), each played for 42 seconds with FluidSynth, a random lead sound and random volumes; pop songs also get drums and bass. The app's own note model hears each one, and the trees learn which heard notes are the tune. No song, note or sound is part of PopEx. The songs that PopEx is tested on are left out.

## Accuracy

Melody found from the full mix, F1 in percent (a note counts within 60 ms and at the right pitch), with the highest note and with this model. None of these songs is among the training songs (until Cycle 106 this page wrongly said so of a row of 80 songs that were).

| Songs | Highest note | `melody-line-v1` |
| --- | --- | --- |
| 10 well-known art songs, voice and piano | 42 | 58 |
| 14 popular standards from published lead sheets | 74 | 77 |
| 16 famous pop songs | 69 | 78 |
| 20 graded songs | 78 | 82 |
| 8 check songs | 62 | 77 |
| 57 more art songs and 60 more pop songs, played with sounds the model never heard | 66 and 55 | 80 and 69 |

## Limits

- The melody can only hold notes that the note model hears. In the ten art songs, about a fifth of the sung notes are missed or heard at another pitch.
- An instrument that plays a tune between the sung phrases is written as melody too.
- A doubled melody, a duet or a riff that is louder than the lead can win.
- The tests use sampled instruments. Expect less from real recordings, and more from separated stems.
