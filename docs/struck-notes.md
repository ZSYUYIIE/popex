# Played notes and echoes in the accompaniment

PopEx hears the accompaniment as if it were one instrument: in a separated stem, or in a full mix as everything beside the melody and the bass line. `played-notes-v8` ([`app/played_notes.py`](../app/played_notes.py)) tells which of these notes are really played. It weighs the signs of [`app/struck_notes.py`](../app/struck_notes.py) and others, and [looks twice](#a-second-look-at-a-full-mix).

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

The note model reports a note once it is half sure. In a full mix that leaves out about a quarter of what the accompaniment plays, mostly soft inner notes under a voice and drums. Since `stem-notes-onset-v24` its answer is read a second time with a lower limit ([`app/faint_notes.py`](../app/faint_notes.py)). That finds half of the missing notes, and ten wrong ones for each. So every new note is judged by the 41 signs above and by its tone colour. The ones that are more likely played than not (`faint-notes-v1`, since `stem-notes-onset-v27` `played-notes-v1`) join the chords line. They carry a mark of their own. The melody, the bass line and everything heard before stay as they are, and beat, bars and key are told without the soft notes, because how much the notes count there was measured when these were not heard. For the chord symbols they count by their chance since `audio-chords-v13`. A note that still sounds when a soft one of its pitch begins ends there.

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

## As loud as in a band

A soundfont played as it is has its drums and bass far behind the piano. All songs the judge had learned from were mixed like that, and in a band they are not. On recordings with tune, chords, bass and drums about equally loud it kept many echoes that the drums stir up. Since `stem-notes-onset-v36` it has also learned from 300 pop songs in which every part is played by itself and mixed equally loud, give or take 5 dB.

On 40 pop songs left out of the training, all notes that the note model hears in a mix:

| Mix | Right before | Right now | Played notes written before | now |
| --- | --- | --- | --- | --- |
| all parts equally loud | 89.3% | 91.7% | 80.1% | 80.5% |
| drums far behind | 91.5% | 91.7% | 77.3% | 77.4% |

Whole drafts of the same songs:

| | All parts equally loud | Drums far behind |
| --- | --- | --- |
| Accompaniment right | 74.2 → 76.9% | 79.3 → 80.1% |
| Accompaniment found | 70.8 → 70.7% | 66.3 → 66.0% |
| Melody right | 81.6 → 82.9% | 90.1 → 89.4% |
| Melody found | 59.8 → 60.9% | 79.8 → 79.9% |
| Chords | 90.9 → 91.2% | 91.8 → 91.7% |

With all parts equally loud the accompaniment gets better in 36 of the 40 songs and worse in 4. Bass, drums, tempo, bar lines and key stay as they were. Of the other songs left out of the training, 16 art songs come out the same (94.5% right, 92% kept), and 40 with chords struck in rhythm lose half a point (89.5% right, 87% kept).

## As in a studio

A synthesizer plays every part dry, clean and evenly loud. In a recording a guitar is distorted, everything stands in some room, and the whole is pressed to be loud. That raises what is soft: echoes and overtones as well as notes. The judge took many of these notes for something else. Since `stem-notes-onset-v39` it has also learned from 400 pop songs mixed as a band and finished that way (`scripts/studio.py`), every one differently, by chance.

On songs left out of the training, all notes that the note model hears in a mix:

| Mix | Right before | Right now | Kept before | Kept now |
| --- | --- | --- | --- | --- |
| 48 songs finished as in a studio (of the notes heard) | 85.3% | 87.2% | 77.8% | 81.8% |
| 40 songs, all parts equally loud (of the notes played) | 91.7% | 91.3% | 80.5% | 80.4% |
| 40 songs, drums far behind (of the notes played) | 91.7% | 91.8% | 77.4% | 77.7% |

Whole drafts of 40 songs:

| | Finished as in a studio | All parts equally loud | Drums far behind |
| --- | --- | --- | --- |
| Accompaniment right | 62.5 → 63.5% | 78.2 → 77.6% | 80.4 → 80.3% |
| Accompaniment found | 47.1 → 50.4% | 72.1 → 72.4% | 66.3 → 66.4% |
| Melody right | 81.6 → 82.5% | 86.7 → 86.2% | 90.4 → 90.7% |
| Melody found | 53.5 → 54.6% | 63.4 → 63.5% | 80.4 → 80.7% |
| Chords | 90.9 → 90.6% | 92.5 → 92.6% | 93.0 → 92.6% |

More of the accompaniment is written in every one of the 40 finished songs.

## Struck clearly, then covered

In a finished recording many a note is struck clearly and then covered by the band. The second hearing asked for both: a clear start (0.25) and a sound that goes on (0.20). Since `stem-notes-onset-v43` it asks a full mix for less of the second (0.15). That puts 81% of the accompaniment of 20 finished songs within reach instead of 73%, and brings half as many candidates again. The judge learned anew which of them were played, from 1,462 passages, some of the tunes sung (`played-notes-v7`).

On 199 passages left out of the training, notes of the accompaniment that are found, and how many of all written notes are right:

| | Found | Right |
| --- | --- | --- |
| Finished as in a studio | 65.6 → 69.0% | 86.9 → 86.5% |
| All parts equally loud | 78.8 → 80.2% | 91.4 → 91.6% |
| Tune in front | 82.4 → 83.5% | 92.7 → 93.0% |
| Art songs | 87.9 → 89.4% | 94.2 → 94.8% |

Whole drafts of 40 songs:

| | Finished as in a studio | All parts equally loud | Drums far behind |
| --- | --- | --- | --- |
| Accompaniment right | 63.3 → 63.5% | 78.4 → 78.9% | 80.3 → 81.4% |
| Accompaniment found | 50.8 → 52.8% | 72.8 → 73.6% | 66.7 → 67.6% |
| Melody right | 83.6 → 83.9% | 87.7 → 87.9% | 91.8 → 91.6% |
| Melody found | 59.3 → 59.9% | 65.7 → 65.7% | 81.5 → 81.2% |
| Chords | 90.6 → 91.0% | 92.8 → 93.1% | 93.1 → 93.3% |

Bass, drums, tempo, bar lines and key stay as they were. The melody neither gains nor loses much. In finished songs the share of the notes that stand on the right place in the bar goes from 97.7 to 97.3%.

A judge that learned from bands only no longer knew an instrument that plays alone: of 40 such tunes it lost 2.5% of the notes. So one passage in six is now an instrument, a bass or a singer alone. The tunes keep 93.8% of their notes (93.7 before), with 97.9% right (98.1), and 40 made-up singers alone have 99.7% right instead of 98.5%, with 91% found as before. The least chance of a note in such a line is 0.25 instead of 0.3 now. Teaching the choice of the tune anew from these notes was tried and changed nothing, and so did offering it notes with a chance of only 10%. A limit of 0.11 finds more true notes still, among 18 times as many wrong ones and more; the judge could not be trained on so many in 16 GB of memory. A song of four minutes takes one second longer.

## The model

`app/models/played-notes-v8.json` holds the trees as plain numbers. `scripts/train_played_notes.py` makes it from songs of the OpenScore Lieder Corpus (CC0) and POP909 (MIT), 42 seconds of each, played by FluidSynth with random instruments and volumes and heard by the app's own note model. For the mix they are the songs of the [melody model](melody-line.md), played as there: 1,462 passages, about 270 each of art songs, of pop songs with the tune in front, [as a band is mixed](#as-loud-as-in-a-band) and [finished as in a studio](#as-in-a-studio), 135 pop songs with their chords struck in rhythm (`scripts/rhythmic_chords.py`), and 249 tunes and basses alone, a third of them sung by a made-up singer. The trees for the stems are those of `played-notes-v4`. For the stems the accompaniment is played alone, with the rest of the song 16 to 34 dB down in three clips of four. No song, note or sound is part of PopEx. The songs it is tested on are left out.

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

## Once the tune and the bass are known

All of the above is decided before PopEx knows what the music is, by trees that learned from pop and art songs. In other styles about a third of the accompaniment that was written was played by nobody, mostly an octave or more from a real note, and many real notes were taken for echoes. Since `stem-notes-onset-v68` the notes that are neither melody nor bass are judged once more when these two are chosen (`played-again-v1`, [`app/played_again.py`](../app/played_again.py)). New signs say how a note lies to the melody and bass notes that are struck with it or still held, how likely the notes an octave or a twelfth from it are, and how much of the music four seconds around it has its pitch. This opinion counts for 80% and the first one for 20%, in log odds. The limits stay: 40% for a note, 50% for a soft one.

`scripts/train_played_again.py` makes the trees from the 861 pieces of the [further tune model](melody-line.md#tunes-in-other-styles). With a whole style left out of the training, the accompaniment of that style still got better in all of 27 styles. On 74 pop songs that no model has learned from it came out about the same.

Accompaniment in whole drafts of pieces that were not in the training, though most of their styles were:

| | Played notes written | Written notes right |
| --- | --- | --- |
| 4 in rock, metal and punk | 28 → 48% | 62 → 66% |
| 5 in styles the trees have never heard, such as polka and jazz waltz | 52 → 57% | 55 → 66% |
| 19 in other styles | 54 → 58% | 58 → 68% |
| 12 pop songs finished as in a studio | 53 → 52% | 65 → 66% |
| The same 12, all parts about equally loud | 75 → 75% | 80 → 81% |

Of the 28 made-up pieces 24 get clearly better and none clearly worse. Melody, bass and bar lines stay, and chord symbols are right for 70% of the time as before, a few pieces more and a few less. Half of the played notes are still missing. Most of those the note model does not hear at all. All pieces are played by sampled instruments.

## Missed in one strike

Of the notes that are still missing in an accompaniment, most belong to a chord that is struck again and again: the same note is heard in the strikes before or after, but not in this one, or it was taken for one that still sounds. Since `stem-notes-onset-v70` every strike is held against those of the four seconds before and after it ([`app/missing_notes.py`](../app/missing_notes.py), `missing-notes-v1`). For each note that they have and it has not, trees say how likely it is played there too, by how much of it can be heard at that moment, by how often it is struck around it, and by how similar those chords are. From 50% on it is written, as long and as strong as its pitch usually is around it. If the same note was still held, that one ends there.

`scripts/train_missing_notes.py` makes the trees from 400 pieces, chosen at random from those of the [further tune model](melody-line.md#tunes-in-other-styles). With whole styles and songs left out of the training, 65% of the accompaniment is found instead of 58% in the other styles and 70.5% instead of 69.6% in pop, and one in a hundred more of the written notes is wrong.

Whole drafts of 30 made-up pieces that were not in the training, in 30 styles: 59% of the accompaniment is found instead of 53%, and 62% of the written notes are right instead of 63%. Found and right taken together, 22 of the 28 pieces with an accompaniment get better by 2 points or more, most of all punk (11), and one (reggae) gets worse by 2. In 12 pop songs with all parts about equally loud, 75.8% is found instead of 74.6%, and 79.2% right instead of 80.5%.

Two in three of the added notes are right. Each keeps its chance as `missedChance`, and it means what it says: of those under 60%, 57% are right, of those with 60 to 80%, 71%. Below 80% they are marked as [doubtful](#doubtful-notes). Beat, bars, key and chord symbols are told without them, because a note that is copied from the chords around says nothing new about this one. A note that no other strike nearby has is not found this way.

## Doubtful notes

The score marks the notes to check first as **doubtful**, in the piano roll (paler) and in the table. Up to `score-pipeline-v56` these were all notes that the model heard faintly. That said little: a soft note is often a right one. Now a note is doubtful when the judge gives it a chance of less than 80% of being played. For the melody and the bass of a mix other limits count ([below](#the-melody-and-the-bass-of-a-mix)). A bass stem is not judged, so its faint notes are marked as before. On 60 songs from a full mix and 36 from stems, all left out of the training:

| Line | Marked, before and now | Of the marked ones wrong | Of the wrong ones marked |
| --- | --- | --- | --- |
| Chords of a mix | 65% → 28% | 19% → 41% | 82% → 79% |
| Accompaniment stem | 25% → 10% | 21% → 43% | 78% → 68% |
| Voice stem | 1% → 5% | 23% → 40% | 10% → 66% |

The chance of every note is kept in the transcription as `playedChance`. It means what it says: of the chord notes with 80 to 90%, 85% are right. In a real recording more notes are doubtful than in these songs. A note that you correct is not doubtful any more. Older scores are flagged `doubtful-notes`.

### The melody and the bass of a mix

These two lines are picked by what comes before and after a note too, so more of their less likely notes are right. Until `stem-notes-onset-v49` a melody note was doubtful below 80% and a bass note below 10%. Both limits had become wrong as the lines were found better. Since `stem-notes-onset-v50` it is 40% for both. That is where about one note in four is not as it was played, as for chord notes at 80%.

Measured on 109 drafts of 40 pop songs, finished as in a studio, sung, or without drums. A note that starts more than a tenth of a second off counts as not right here:

| Line | Marked, before and now | Of the marked ones not right | Of those not right marked |
| --- | --- | --- | --- |
| Melody of a mix | 15.5% → 3.1% | 12% → 23% | 66% → 26% |
| Bass of a mix | 4.4% → 10.4% | 60% → 45% | 38% → 66% |

So a musician checks a fifth of the melody notes they did before, and finds most of the wrong bass notes. The price: 366 of 13,277 melody notes are not right, and only a quarter of these is marked now. Among the marks that are gone, ten notes were right for every one that was not.

A wrong note of a melody is mostly one that is played, but by another instrument. The chance of being played says nothing about that. Since `stem-notes-onset-v69` a note of these two lines is doubtful when the chance that it belongs to the line is below 60%, which [the last look at the tune](melody-line.md#tunes-in-other-styles) and [at the bass](note-model.md#a-bass-is-known-by-its-pattern) knows. It is kept as `lineChance`. Where it is not known, as for a repeated strike that was added later, the limit of 40% above still counts.

Whole drafts of 30 made-up pieces outside the training, a note counted within a tenth of a second:

| Line | Marked, before and now | Of the marked ones not right | Of those not right marked |
| --- | --- | --- | --- |
| Melody of a mix | 1% → 15% | 34% → 41% | 4% → 55% |
| Bass of a mix | 15% → 8% | 20% → 42% | 45% → 50% |

In the melodies of 74 pop songs that no model has learned from, 12% are marked instead of 2%, 55% of these are not right instead of 29%, and 42% of those not right are marked instead of 3%. So about half of the marked notes of a melody are right, and half of its wrong notes are still not marked.

For a clean sheet *Leave out the doubtful notes* takes all that are left out of the score at once, and one *Undo* brings them back. What that is worth, on 40 songs from a full mix and 16 from stems:

| Accompaniment | Written notes right | Played notes written | Notes a bar |
| --- | --- | --- | --- |
| Mix, all notes | 85% | 76% | 13.9 |
| Mix, without the doubtful ones | 96% | 65% | 10.6 |
| Stem, all notes | 97% | 98% | 14.2 |
| Stem, without the doubtful ones | 98% | 95% | 13.3 |

The melody and the bass hardly change. A mix gains a lot of clean notes and loses some that were played, mostly soft inner notes of chords.

## Limits

- One played note in eleven of a full mix, and one in twenty of a stem, is taken for an echo. A soft inner note under a loud chord is the usual case.
- The songs are played by sampled instruments. A real recording has more reverb and more layers, so expect less.
- Only the accompaniment is judged. The melody, the bass line and the vocal and bass stems have rules of their own.
- The stems of these tests are made by turning the other instruments down. Real separation leaves other traces.
