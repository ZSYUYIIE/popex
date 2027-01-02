# What to expect

PopEx writes a draft. This page says how good a draft usually is, so you know what to check. The pop songs were measured with the version of Cycle 313, those without drums with that of Cycle 305, the real recordings between Cycles 216 and 224.

## A pop song

A minute of each of 40 pop songs from the POP909 dataset, played by sampled instruments with a made-up bass and drummer, and drafted from the full mix. None of them was used to train PopEx.

Each song was mixed in four ways. In the first mix the tune, the accompaniment, the bass and the drums are about equally loud. In the second the tune stands out and the drums are far behind, often hardly audible. The third is the first one finished as in a studio, with chance deciding how: parts through an amplifier, in a room, doubled or with an echo, tone controls, and the whole pressed to be loud. Drums are treated more gently. The fourth is finished like the third, but someone sings the tune. **It is the nearest to a real recording.**

| | All parts equally loud | Tune in front, soft drums | Finished as in a studio | Finished, with a singer |
| --- | --- | --- | --- | --- |
| Tempo | right in all 40 songs | right in all 40 songs | right in 39 | right in 38 |
| Bar lines | more than 99% right | 99% | 96% | 95% |
| Key signature | right in all 40 songs | all 40 | all 40 | all 40 |
| Chords | 94% of the time the right root and the right major, minor or diminished | 94% | 92% | 91% |
| Melody | 88% of the written notes are right, **70% of the played ones are written** | 93% and 84% | 83% and 65% | 88% and 67% |
| Bass | 93% and 90% | 97% and 95% | 82% and 72% | 81% and 73% |
| Accompaniment | 80% and 74% | 82% and 68% | 65% and 53% | 64% and 53% |
| Drums | 91% and 95% | 85% and 73%; three songs get almost no drums | 88% and 88% | 80% and 88% |
| Rhythm | 99% of the notes that are right stand on the right place in the bar | 99% | 98% | 98% |

The chords are compared with those published with the songs, which a program named. In about 1% of the time they say major where only the minor third is played, or the other way round. What is played counts there. Up to Cycle 232 the published name counted, and diminished chords counted as wrong: the drafts of that cycle had 91 and 92%.

Up to Cycle 249 the made-up drummer played a shuffle in four of the songs while everyone else divided the beat in two and four. No band does that, and PopEx wrote two of them in 6/8 in some of the mixes. Since then these four have a drummer who fits. The same version of PopEx had the tempo right in 37 and 38 songs of the second and third mix before, and 96 and 95% of the bar lines.

One of the 40 songs is another one since Cycle 252. The song that was there before seemed to have beats at 124 a minute and notes at 120, as 41 of the 909 songs did. The change of song alone raised most averages by up to one point. Cycle 328 found that this was a mistake of our own: the scripts read every song faster than 120 as 120. Only 4 songs really have beats that do not fit. The table still leaves the others out.

**Fast songs** were therefore hardly measured. They do as well as the others: 29 songs from 121 to 197 beats per minute, 90 seconds of each, finished as in a studio, drafted by the version of Cycle 327. The tempo is right in 26, 89% of the bar lines are right, and 92% of the chords. Three are counted at a wrong speed.

**A real drummer** is harder than a made-up one. The drums of the table are played evenly, with every stroke clear. For 40 songs, finished as in a studio, drummers of the [Groove MIDI Dataset](https://magenta.tensorflow.org/datasets/groove) played instead, moved to the beats of the song. They play softer strokes between the beats, open the hi-hat and push the time. 90 seconds of each song:

| | Made-up drummer, Cycle 327 | Real drummers, Cycle 327 | Real drummers, Cycle 332 |
| --- | --- | --- | --- |
| Tempo right | all 40 songs | 37 | 39 |
| Bar lines | 94% | 89% | 95% |
| Chords | 92% | 91% | 91% |
| Drums | 86% of the written strokes are right and 87% of the played ones are written | 84% and 72% | 88% and 73% |

Strokes that are touched very softly do not count as missing. Among those that do, soft strokes of the snare and the kick are missed most. Since Cycle 329 PopEx [has learned from livelier drummers](drum-voices.md#a-lively-drummer), and fewer hi-hats are written as a snare. One slow song of the 40 is counted twice as fast; [set the tempo](beat-grid.md#a-tempo-the-musician-sets) when a ballad reads like a fast song. Where the beat slides to the side under syncopated drums, [it is put in line](beat-grid.md#a-beat-that-slides-to-the-side); one of four such songs is still wrong. Expect the drum part of a lively drummer to lack its small strokes.

**A bar of two beats** in the middle of a song is harder too. About a third of the POP909 songs have one, or a bar of six, and none of the passages above does: a passage with odd bars was left out. So 42 passages with such a bar were measured on their own, with real drummers and finished as in a studio (Cycle 333). The tempo is right in 39, and 82% of the bar lines are. In 29 passages at least 90% are right; in 10 fewer than 70%, and there the short bar was not found or is in the wrong place. Mark [a shorter bar](beat-grid.md#a-single-shorter-bar) yourself when the bars are right up to some place and half a bar off after it, or the other way round. In a song with 57% of its bar lines right, one such mark set all of them right. PopEx learned from 35 of these songs. In the other 7 the tempo is right in 6, and so are 79% of the bar lines.

One of the 40 songs is in 12/8: nearly all notes between its beats are on thirds of them. Up to Cycle 305 only 4/4 counted as right there, although PopEx rather writes it in 6/8 when nobody drums. Now both count.

The singer of the fourth mix is made up too, with vowels, slides, vibrato, breath and the consonants of speech. A sung note counts as right when it begins within 100 milliseconds of its place, since it slides into it. An *s* sounds much like a hi-hat, so more drums are written that nobody played, and two songs are counted at the wrong speed. Up to Cycle 258 it was ten. [More about it](drum-voices.md#a-singer-is-no-hi-hat)

**Without drums** the beat is harder to find. The same 40 songs with nobody at the drums, drafted by the versions of Cycles 259 and 305:

| | Equally loud | Equally loud, with a singer | Finished as in a studio | Finished, with a singer |
| --- | --- | --- | --- | --- |
| Tempo right, Cycle 259 | 33 songs | 26 | 16 | 16 |
| Tempo right, Cycle 305 | **39** | **38** | **39** | **37** |
| Bar lines, Cycle 259 | 83% | 79% | 71% | 66% |
| Bar lines, Cycle 305 | **91%** | **93%** | **92%** | **90%** |

The others are mostly counted twice as fast. The rest is about as good as with drums. *How the song is counted* halves the tempo in one press, and where PopEx suspects it, the draft says so. The beat is followed [on the notes](beat-grid.md#how-the-grid-is-built) that were heard, and then PopEx decides whether they are [quarters or eighths](free-bars.md#quarters-or-eighths).

The melody is the weakest part, and it varies most: with all parts equally loud, half the songs have 74% of its notes or more, and the four worst only 19 to 43%. In a whole song PopEx also looks at [what the tune was in the other verses](melody-line.md#the-other-verses), and found about 6 points more of it that way in 43 songs. A single minute has fewer repeats. What sings or plays the tune has to stand out from the rest. Where it does not, [separated stems](../README.md#stem-separation-output) or your own ear have to help.

A real recording has more still: voices that slide, noises, and instruments that these songs do not have. About a third of the notes of a real draft are marked as doubtful. [What that means](struck-notes.md#doubtful-notes)

## Real recordings

Only a few short recordings with notes or beats written down by people were at hand, so take these as examples, not as averages.

| Recording | What came out |
| --- | --- |
| A drummer, 28 seconds of funk | Tempo and bars right. All 54 strokes of the bass drum. 70 of 102 on the snare and toms, and one that was not played; the missing ones are mostly soft strokes between the beats. 244 of 252 strokes on the right sixteenth |
| Someone singing alone, 33 seconds | 85% of the written notes are right and 91% of the sung ones are written, by the notes one listener wrote down; 76% and 88% by those of another |
| Two scales on a tenor saxophone | All 30 notes |
| Six songs with a known tempo | Five right, one at half speed |

## Other styles

The pop songs above are the only songs with known notes at hand in numbers. For other styles a band is made up: [`scripts/measure_styles.py`](../scripts/measure_styles.py) composes pieces from chords, rhythms and instruments that are common in a style and has them played by sampled instruments, finished as in a studio. They are rules and chance, not music, so they show where PopEx breaks and not how good a draft of a real recording is. Three pieces of a minute for each style and six for rock and metal, Cycle 374:

| | Tempo right | Bar lines | Root of the chords | Whole chord symbol |
| --- | --- | --- | --- | --- |
| Swing (chords of 18 pieces, others of 14, Cycle 380) | 14 of 14, 5 before | 89% | 79%, 54% before | 74%, 39% before |
| Fusion (8 pieces, chords of 10, Cycle 378) | 8 of 8 | 92% | 92% | 90%, 70% before |
| Rock | 6 of 6 | 97% | 100% | 96%; 36% before power chords were written |
| Metal (tempo and bar lines of 8 pieces, Cycle 375) | 5 of 8 | 62% | 89% | 71%; 0% before |
| Fast clean guitar, drums in half time (14 pieces, Cycle 379) | 14 of 14 | 96% | 99% | 84%, 21% before |
| Piano alone | 2 of 3 | 86% | 97% | 56% |

So look at the tempo first in metal. The melody is found to 85% in fast guitar music (35% before Cycle 379), since [one quick line over a bass](melody-line.md#one-quick-line-over-a-bass) is taken whole, but only to about 63% in swing and less in metal.

## Where to look first

1. **The beat.** Press *Hear the count*. The card asks for it where the bar lines are off in about one song of four. When the clicks are right, most else is easier to judge. When they are not, *How the song is counted* sets them right in a press or two, and drafting again takes the rest along.
2. **Doubtful notes and chords.** They are paler in the piano roll and grey on the notation page. *Check the doubtful notes* goes through them, and *Leave out the doubtful notes* gives a clean sheet at once.
3. **The melody.** Some of the notes it lacks stand in the accompaniment. Press such a note in the piano roll and then *To the melody*, or `M`. A whole phrase goes faster: draw a box around it with the mouse, or press *Choose more notes*. When PopEx followed the wrong instrument all through the song, choose two bars of the real melody and press [*Find the rest of the melody*](melody-line.md#one-phrase-shows-the-rest). Press an empty place where a note is missing to add one.
4. **The accompaniment.** It is a reduction of everything between the melody and the bass, not one instrument.

## What PopEx does not do well

- Songs faster than about 180 beats per minute are often counted at half their speed, except swing with a walking bass.
- The melody of a dense mix has gaps, as the table above shows.
- Some slow songs, up to about 80 beats per minute, are counted twice as fast, above all without drums or when they can hardly be heard.
- Music whose player stretches time a lot, such as romantic piano music, gets wrong bar lines. Tap the beats for such a piece.
- [Known limitations](../README.md#known-limitations) has the full list.

## How it was measured

A note counts as right when it has the right pitch and starts within 50 milliseconds of the real one (100 milliseconds and 0.8 of a semitone for the singer). A bar line counts as right within 70 milliseconds, and a note stands on the right place when it is written nearer to where it was played than to the next sixteenth.

The pop songs can be measured again. With [FluidSynth](https://www.fluidsynth.org/), a General MIDI soundfont and a clone of [POP909](https://github.com/music-x-lab/POP909-Dataset) (MIT):

```bash
python scripts/measure_pop_songs.py --pop909 ~/POP909-Dataset --soundfont FluidR3_GM.sf2
```

This is the first mix; `--no-drums` leaves the drummer out, `--soft-drums` makes the second and `--finished` the third. `--sung` adds the singer to the first or the third, and `--half-bars` takes only passages with a bar of two beats inside. It takes about ten minutes, runs on your computer alone, and keeps neither songs nor audio. The real recordings are not in the repository, because their licenses do not all allow it. You can measure your own recordings with the [accuracy scoreboard](accuracy-scoreboard.md).
