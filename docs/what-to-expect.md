# What to expect

PopEx writes a draft. This page says how good a draft usually is, so you know what to check. All numbers were measured with the version of Cycle 224.

## A pop song

40 pop songs from the POP909 dataset, played by sampled instruments with drums, a singer's line, bass and accompaniment, drafted from the full mix. None of them was used to train PopEx.

| | On average |
| --- | --- |
| Tempo | right in 39 of 40 songs |
| Bar lines | 94% right; all of them in 36 of 40 songs |
| Key signature | right in 39 of 40 songs |
| Chords | 89% of the time the right root and the right major or minor |
| Melody | 91% of the written notes are right, 87% of the sung ones are written |
| Bass | 97% and 93% |
| Accompaniment | 82% and 74% |
| Rhythm | 93% of the notes that are right stand on the right place in the bar |

With separated stems the accompaniment improves most: 93% of its written notes are right and 96% of the played ones are written (16 songs).

A real recording is harder than these. It has reverb, voices that slide, distortion and instruments that these songs do not have. About a third of the notes of a real draft are marked as doubtful. [What that means](struck-notes.md#doubtful-notes)

## Real recordings

Only a few short recordings with notes or beats written down by people were at hand, so take these as examples, not as averages.

| Recording | What came out |
| --- | --- |
| A drummer, 28 seconds of funk | Tempo and bars right. All 54 strokes of the bass drum. 70 of 102 on the snare and toms, and one that was not played; the missing ones are mostly soft strokes between the beats. 244 of 252 strokes on the right sixteenth |
| Someone singing alone, 33 seconds | 85% of the written notes are right and 91% of the sung ones are written, by the notes one listener wrote down; 76% and 88% by those of another |
| Two scales on a tenor saxophone | All 30 notes |
| Six songs with a known tempo | Five right, one at half speed |

## Where to look first

1. **The beat.** Press *Hear the count*. When the clicks are right, most else is easier to judge. When they are not, *How the song is counted* sets them right in a press or two, and drafting again takes the rest along.
2. **Doubtful notes and chords.** They are paler in the piano roll and grey on the notation page. *Check the doubtful notes* goes through them, and *Leave out the doubtful notes* gives a clean sheet at once.
3. **The accompaniment.** It is a reduction of everything between the melody and the bass, not one instrument.

## What PopEx does not do well

- Songs faster than about 180 beats per minute are often counted at half their speed.
- Music whose player stretches time a lot, such as romantic piano music, gets wrong bar lines. Tap the beats for such a piece.
- [Known limitations](../README.md#known-limitations) has the full list.

## How it was measured

A note counts as right when it has the right pitch and starts within 50 milliseconds of the real one (100 milliseconds and 0.8 of a semitone for the singer). A bar line counts as right within 70 milliseconds. The songs, the recordings and the scripts for this are not in the repository, because their licenses do not all allow it. You can measure your own recordings with the [accuracy scoreboard](accuracy-scoreboard.md).
