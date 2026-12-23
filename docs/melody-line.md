# The melody of a full mix

Without separated stems, PopEx hears every note of the recording together. `melody-line-v2` (`app/melody_line.py`) picks the notes that are the tune. Until `stem-notes-onset-v10` the melody was simply the highest note, which works for a lead sheet and fails for a song with piano, where the accompaniment often plays above the voice.

## How it works

1. **Candidates.** Notes at or above G3 that last at least 100 ms and are not a struck overtone of a stronger note. With fewer than 24 of them there is too little to compare, and the highest note is kept as before, as it is when nothing sounds like a tune.
2. **Each note by itself.** Seventeen signs describe it: its loudness against the song's usual note and against what sounds with it, its length, how many notes sound above it and for how long, the distance to the next note above and below, how many notes start with it, how sharply it is struck (a voice or a violin starts softer than a piano), its place in the song's register, and doubled octaves.
3. **The tone of each note** (from `melody-line-v2`, [`app/note_tones.py`](../app/note_tones.py)). Thirteen measurements from the spectrum where the note sounds: the levels of its first eight harmonics, how far it has faded by the third quarter and by the end, where it is loudest, how much its pitch wavers and how far it lies from the note.
4. **Each note among its neighbours.** Small decision trees give every note a chance of being the tune. More signs then say how the note fits the notes that already look like the tune: the distance from their register, the size of the step to the next ones, the likeliest note it clashes with, and how much it sounds like them and like the rest. One voice or instrument carries a tune all through a song, so its notes sound alike. PopEx has no table of what a voice or a flute sounds like; it compares the song with itself.
5. **One line.** The melody is the set of notes that do not clash and are together the likeliest. A small overlap is legato and no clash. Notes that are not picked stay in the chords line, so nothing that was heard is lost.

Everything runs on the CPU with NumPy, in one or two seconds for a song.

## The model

`app/models/melody-line-v2.json` holds the trees as plain numbers. `scripts/train_melody_line.py` makes it from 240 songs of the OpenScore Lieder Corpus (CC0) and 240 of POP909 (MIT), each played for 42 seconds with FluidSynth and random volumes; pop songs also get drums and bass. The tune is played

- in two songs of five by a random lead sound;
- in two of five by a made-up singer (`scripts/made_up_singer.py`): harmonics under the resonances of changing vowels, with slides, vibrato, breath and consonants, so that the trees also know a lead whose tone changes. No voice was recorded, sampled or imitated;
- in one of five on the instrument of the chords, as in a piano solo, where the tone cannot help.

The app's own note model hears each song, and the trees learn which heard notes are the tune. No song, note or sound is part of PopEx. The songs that PopEx is tested on are left out.

## Accuracy

Melody found from the full mix, F1 in percent. None of these songs is among the training songs. For the upper six rows a note counts within 80 ms and at the right pitch, for the lower four within 60 ms.

| Songs | `melody-line-v1` | `melody-line-v2` |
| --- | --- | --- |
| 16 famous pop songs | 80 | 86 |
| 16 more well-known pop songs | 79 | 83 |
| 14 popular standards from published lead sheets | 80 | 82 |
| 10 well-known art songs, voice and piano | 60 | 73 |
| 20 graded songs | 83 | 86 |
| 8 check songs | 77 | 86 |
| 62 more art songs, played with sounds the model never heard | 76 | 81 |
| 62 more pop songs, the same | 64 | 72 |
| the 62 art songs sung by made-up singers | 54 | 64 |
| the 62 pop songs sung by made-up singers | 56 | 67 |

Of the 84 songs in the upper rows, the worst loses 4 points and the best gains 33. The share of written melody notes that belong to the melody rises from 60 to 81% in the art songs and from 81 to 89% in the famous pop songs. Until `stem-notes-onset-v10` the highest note was the melody, which gave 42 on the art songs and 69 on the famous pop songs (counted within 60 ms).

## Limits

- The melody can only hold notes that the note model hears. In the ten art songs, about a fifth of the sung notes are missed or heard at another pitch.
- An instrument that plays a tune between the sung phrases is written as melody too.
- A doubled melody, a duet or a riff that is louder than the lead can win.
- Where tune and chords are played on one instrument, as on a piano, the tone does not help and the other signs decide.
- The tests use sampled instruments and a made-up singer. Expect less from real recordings, and more from separated stems.
