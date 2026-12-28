## Why

In a full mix, PopEx never writes a melody note below G3 (`MIX_MELODY_MIN_MIDI = 55`), and the trees that pick the tune have never met a low one. Most men sing lower than that for a good part of a song, so much of their verses goes missing or lands in the accompaniment. Nothing tells the musician why.

Our test songs hide it: in the 909 songs of POP909 only 0.3% of the melody notes lie below G3, because the dataset notates its tunes high. So 14 of the test songs (real drummers, made-up singer, finished as in a studio, 90 seconds) were sung again where a low voice sings them: down in octaves until the middle of the tune is below D4, but never below E2.

| Melody, average of 14 songs | right | found | F1 |
| --- | --- | --- | --- |
| sung as notated | 87.5% | 66.7% | 74.1 |
| sung by a low voice | 51.5% | 24.4% | 31.8 |
| by a low voice, with the limit at G2 and the same trees | 62.2% | 37.5% | 46.1 |

A lower limit alone also costs a point on the songs sung as notated.

## What Changes

- The melody of a full mix may go down to G2 instead of G3.
- The trees that pick the tune learn from low voices too: of the two in five training songs that are sung, one is sung where a low voice sings it.
- The trees look at the song a third time. With low voices among the songs, a second tune in the accompaniment is easier to take for the voice; the further look makes up for it.
- A note that is in the lowest line is not in the melody as well, now that the two ranges overlap.
- `scripts/measure_pop_songs.py --low-voice` measures songs whose tune a low voice sings.

## Capabilities

### Modified Capabilities

- `transcription`: low voices are heard in a full mix.

## Impact

`app/note_model.py`, the trees of the melody and their version, the version of the transcription, two contributor scripts, tests, docs, `THIRD_PARTY_NOTICES.md` (new file name, same sources). No new dependency and no new endpoint. Existing notes stay; a new draft hears a song anew.
