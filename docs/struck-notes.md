# Played notes and echoes in the accompaniment

PopEx hears the accompaniment as if it were one instrument: in a separated stem, or in a full mix as everything beside the melody and the bass line. `played-notes-v4` ([`app/played_notes.py`](../app/played_notes.py)) tells which of these notes are really played. It weighs the signs of [`app/struck_notes.py`](../app/struck_notes.py) and others, and [looks twice](#a-second-look-at-a-full-mix).

## Why

On 110 whole pop songs with known notes, the melody and the bass line are right for 94% and 97% of their notes. The chords line was right for 51%. A quarter of it were notes that were still sounding, heard as struck again when a drum or another chord came in, and a fifth were overtones, mostly of the bass. The accompaniment was full of notes nobody played.

A separated accompaniment is not much better. Even a perfect stem gave 56% real notes in 24 clips of pop songs, and the faint remains of the other instruments that every separation leaves add more.

## How it works

1. **Signs.** Forty-one numbers describe every note of the mix: its strength and length, how surely the note model heard it struck, the last note of the same pitch and how long it had been over, the notes that start at the same moment, the stronger notes that sound an octave, a twelfth, two octaves and so on below it, whether the sound dipped before it, and how much else began just then.
2. **A chance.** Small decision trees turn them into the chance that the note was struck where it is. There is one set of trees for a full mix and one for a stem, where the rest of the band is faint. Until `stem-notes-onset-v28` these signs were all a stem was judged by (`struck-notes-v2`).
3. **An echo that follows its own note** (a chance under 0.4, and at most 120 ms after the last note of its pitch) makes that note longer, as in the melody and the bass.
4. **Any other echo is marked** in the saved transcription and left out of the score. The review notes say how many. Nothing heard is deleted: the transcription keeps the note with its evidence, and a note that is missed can be added while editing.

With fewer than 24 notes nothing is judged. It runs in under a second for a song, with NumPy.

## Soft notes

The note model reports a note once it is half sure. In a full mix that leaves out about a quarter of what the accompaniment plays, mostly soft inner notes under a voice and drums. Since `stem-notes-onset-v24` its answer is read a second time with a lower limit ([`app/faint_notes.py`](../app/faint_notes.py)). That finds half of the missing notes, and ten wrong ones for each. So every new note is judged by the 41 signs above and by its tone colour. The ones that are more likely played than not (`faint-notes-v1`, since `stem-notes-onset-v27` `played-notes-v1`) join the chords line. They carry a mark of their own. The melody, the bass line and everything heard before stay as they are, and beat, bars, chords and key are told without the soft notes, because how much the notes count there was measured when these were not heard. A note that still sounds when a soft one of its pitch begins ends there.

When they were added, whole drafts from the full mix, before and after, on songs left out of the training. The accompaniment counts precision and recall together:

| Songs | Accompaniment before | Accompaniment now | Soft notes that are really played |
| --- | --- | --- | --- |
| 24 pop songs | 69 | 73 | 89% |
| 24 pop songs with a moving bass | 66 | 69 | 83% |
| 16 more pop songs | 70 | 73 | 84% |
| 20 graded pieces | 59 | 61 | 66% |

One written chord note in twelve is a soft one. Bars, key, chord symbols, melody, bass and drums come out the same. Seven clips of barking, wind, chainsaws and door knocks get none, nor does a loop of drums and bass. It takes one to three seconds for a song.

Three other signs were tried and gained nothing: which notes sound around it, whether chord notes begin with it, and what is heard at its pitch where the song sounds most alike.

## A second look at a full mix

Until `stem-notes-onset-v26` four in five wrong notes of the accompaniment lay an octave from a right one, and most of the notes it missed were real octaves taken for overtones. Since `stem-notes-onset-v27` two more things count in a full mix, for the sure and for the soft notes:

- **What is usual here.** A note an octave above another shares every partial with it. The even partials of the lower note are compared with its odd ones, which only it has, and the difference with what the notes of that pitch show in the rest of the recording. A played octave stands out from the usual tone of the instrument. The same is done for the twelfth and two octaves.
- **The other notes.** Every note is judged twice. The second time the trees know how likely the notes were that sound with it, the ones it could be an overtone of, and the same pitch elsewhere in the song.

In a trial on 72 songs that the trees did not see, they kept 95% of the played notes at a precision of 90% (91% before). Of the soft notes they found 46% at a precision of 80% (33% before). Whole drafts from the full mix, accompaniment by precision and recall together:

| Songs | `stem-notes-onset-v26` | `stem-notes-onset-v27` |
| --- | --- | --- |
| 32 famous pop songs | 72 | 77 |
| 24 pop songs | 74 | 78 |
| 16 more pop songs | 74 | 79 |
| 24 pop songs with a moving bass | 71 | 75 |
| 20 graded pieces | 62 | 66 |
| 36 renderings of songs in 6/8 and 12/8 | 77 | 81 |

On 36 printed pieces, every note of the score counted, 12 performances by pianists went from 89 to 91, 14 popular songs from 82 to 89 and 10 art songs from 88 to 92, and none of the 36 came out worse. Melody, bass, chords and drums are the same as before. Where the key or the first beat of the bar hung on a hair, it sometimes fell to the other side, in about as many songs for the better as for the worse. The chance is honest: of the notes given 40 to 50%, 42% are played, and above 90% it is 98%.

## The same for a stem

Since `stem-notes-onset-v29` the accompaniment stem is judged the same way, with trees of its own, and heard a second time for soft notes. Whole drafts from simulated stems, with the other instruments 18 to 30 dB down:

| Songs | Right notes | Played notes found | Together |
| --- | --- | --- | --- |
| 16 famous pop songs | 96 → 98% | 90 → 96% | 89 → 93 |
| 16 more famous pop songs | 95 → 97% | 94 → 98% | 91 → 95 |
| 24 pop songs with a moving bass | 96 → 98% | 91 → 95% | 89 → 93 |
| 20 graded pieces | 87 → 89% | 88 → 90% | 84 → 86 |
| 8 short made-up songs | 85 → 86% | 85 → 81% | 82 → 81 |

Everything else in these scores is the same, but for one key signature that hung on a hair.

## Chords struck again and again

A strummed guitar or a hammered piano strikes the same few notes over and over while the last ones still sound, which looks much like an echo. Until `stem-notes-onset-v30` the judge had learned from piano arrangements and art songs only, and in songs with such chords it lost one played note in four of a full mix. Since `stem-notes-onset-v31` it has also learned from 400 songs whose chords are struck in rhythm on guitars, pianos, organs and others.

On songs held out of the training, the accompaniment notes of a full mix that the note model hears at all:

| Songs | Right before | Right now | Kept before | Kept now |
| --- | --- | --- | --- | --- |
| chords struck in rhythm | 86% | 90% | 79% | 88% |
| pop songs, piano arrangements | 93% | 92% | 91% | 91% |
| art songs | 96% | 96% | 93% | 93% |

Whole drafts, accompaniment by precision and recall together:

| Songs | Full mix before | Full mix now | Stems before | Stems now |
| --- | --- | --- | --- | --- |
| 20 graded pieces | 66 | 73 | 86 | 91 |
| 8 short made-up songs | 68 | 73 | 92 (4 of them) | 93 |
| 32 famous pop songs | 77 | 76 | 94 | 94 |
| 40 more pop songs | 78 | 78 | | |
| 24 pop songs with a moving bass | 76 | 75 | 93 | 93 |

The first try weighed all songs alike and cost pop songs a point: more played octaves in the training made the trees trust overtones. So the new songs count half, and the trees of the second look are larger. Melody, bass, chords and drums stay as they were. Where the key signature hung on a hair it fell to the other side in six of these 204 drafts: two right ones came, one wrong one went, two right ones are left open now and one became wrong.

## The model

`app/models/played-notes-v4.json` holds the trees as plain numbers. `scripts/train_played_notes.py` makes it from the songs of the [melody model](melody-line.md): 200 of the OpenScore Lieder Corpus (CC0) and 400 of POP909 (MIT), 42 seconds of each, played by FluidSynth with random instruments and volumes and heard by the app's own note model. The pop songs are played once more with their chords struck in rhythm (`scripts/rhythmic_chords.py`), for the mix and the accompaniment stem. For the stems the accompaniment is played alone, with the rest of the song 16 to 34 dB down in three clips of four. No song, note or sound is part of PopEx. The songs it is tested on are left out.

## Accuracy

These figures are from the first judge, `struck-notes-v2`, on songs its trees never saw. A note is right when one of its pitch starts within 70 ms. **From a full mix**, the chords line:

| Songs | Right before | Right now | Played notes kept |
| --- | --- | --- | --- |
| 110 whole pop songs with bass and drums | 51% | 85% | 91% |
| 60 art songs, voice and piano (a trial with a quarter of the training songs left out) | 72% | 94% | 93% |

In 30 of the whole songs, drafted by the app before and after, 24,000 of 53,600 chord notes went and the rest is 84% right (51% before). The melody, the bass, the chord symbols (92.9% of beats right) and the key signatures (96.9% of bars) came out the same, and so did the bar lines, but for one song.

**From a stem**, on 72 clips of 42 seconds from pop songs, made by turning the other instruments down:

| The rest of the song in the stem | Right before | Right now | Played notes kept |
| --- | --- | --- | --- |
| nothing | 56% | 91% | 95% |
| 26 dB down | 56% | 94% | 96% |
| 18 dB down | 51% | 89% | 94% |

Sixteen famous pop songs, drafted by the app from such stems before and after: 90% of the accompaniment's notes are right (59% before) and 92% of the played ones are written (94% before). The melody, the bass, the bars and the chord symbols came out the same.

## Limits

- One played note in eleven of a full mix, and one in twenty of a stem, is taken for an echo. A soft inner note under a loud chord is the usual case.
- The songs are played by sampled instruments. A real recording has more reverb and more layers, so expect less.
- Only the accompaniment is judged. The melody, the bass line and the vocal and bass stems have rules of their own.
- The stems of these tests are made by turning the other instruments down. Real separation leaves other traces.
