# Rhythm grids

A draft score writes each source line (lead vocal, bass, accompaniment, or the melody, lowest line and chords of a full mix) in a rhythm that people can read. For every beat of every line PopEx decides whether it is divided in one, two, four, three or six, and puts the notes on the places of that division ([`app/beat_rhythm.py`](../app/beat_rhythm.py), since `score-pipeline-v61`).

## The rule

People do not play on a grid. They come in a little early or late, lean on one note and hurry the next, and every player does so in their own way. Until `score-pipeline-v60` a note counted as a sixteenth or a triplet when it was within 30 ms of its place. That works for notes that are played exactly, and fails for people: a loose eighth passes for a sixteenth, and a triplet played with feeling for nothing at all.

Now each beat gets the division that explains its notes best. These things count:

- **How far each note is from a place** of the division, compared with how exactly this line is played. A line played within 10 ms can show a rare triplet that a line played within 40 ms cannot.
- **How many places stay empty.** A finer division always has a place near a note. But where a beat really is in sixteenths, something starts on most of them, and above all on the beat itself.
- **Two notes on one place** are unlikely, so quick notes ask for a finer division.
- **The beats before and after.** Most beats are divided like the one before, and a change between twos and threes is rarer still.
- **The other lines and the drums** at the same moment. Lines that play together seldom play three against two.

How exactly a line is played, how late or early it is as a whole (up to 60 ms) and how often it uses each division are learned from the line itself, in three rounds over all its beats. The first round tries five values for the lateness, because triplets that all come 50 ms late look much like loose sixteenths. Notes that are marked doubtful have no say.

A sixteenth or a sixteenth triplet lasts at least 75 ms (200 BPM), a triplet eighth at least 90 ms. A line needs at least two beats in three or six, so a single slip never becomes a triplet.

The numbers were set on 163 songs of the OpenScore Lieder corpus (CC0) with made-up human timing, and checked on 82 others and on 115 real piano performances of music by 13 composers, with known beats (the ASAP dataset, used for evaluation only). Notes written on the place where the printed music has them:

| | Before | Now |
| --- | --- | --- |
| Lieder, played exactly | 94.1% | 98.2% |
| Lieder, played as people do | 93.8% | 97.7% |
| Lieder, played loosely | 89.3% | 94.9% |
| Real performances | 78.8% | 83.5% |
| of these Chopin | 70.7% | 81.6% |
| of these Liszt | 60.4% | 66.3% |

What is still missed in the real performances is mostly ornaments, runs in fives and sevens, thirty-second notes and wide rubato inside a beat.

**Note ends.** The end of a note is heard less surely than its start. In a line on sixteenths, a note that starts on an eighth and seems to stop on a sixteenth is written up to the nearest eighth, unless another note of the line starts on that sixteenth.

**Short gaps.** The end of a note is heard too early more often than not: a plucked string and a piano key fade long before they are let go, and a player lifts a finger or takes a breath that printed music does not write. Where a draft had a gap of up to a beat between two notes of a line, the real note was nearer to lasting until the next one than to ending there in 69 to 97 cases of 100, in every line of four sets of songs. So a note is held until the next of its line starts, across a gap of at most a beat (Cycle 200; a sixteenth since Cycle 165). In the accompaniment each hand does the same with its chords, in the notation.

- A longer gap stays a rest.
- No note is held over a bar line because of a gap.
- Where the note or the next one starts between the eighths, a rest on a beat between them stays. A tie would only take its place.
- Nothing is tied into or out of a triplet beat for it.
- A note held a sixteenth past a beat, before a longer rest, ends on the beat.
- What was heard, and a length the musician has set, never change.

Written lengths that are more than a quarter of a beat off, in drafts from a full mix:

| Songs | Accompaniment | Melody | Bass |
| --- | --- | --- | --- |
| 16 famous pop songs | 32 → 19% | 24 → 17% | 16 → 13% |
| 24 pop songs | 39 → 27% | 36 → 27% | 23 → 21% |
| 36 printed pieces | 29 → 22% | 32 → 22% | 34 → 24% |
| 20 graded pieces | 26 → 11% | 25 → 12% | 26 → 7% |

The accompaniment of the pop songs went from 3.9 rests in a bar to 1.8. Printed piano parts have 1.3. Its ties went from one in two bars to nearly one in each.

Short, detached playing cannot be told from held notes by how long they are heard, and it is not marked with dots. So it can sound shorter than it looks.

## Swing

Swung eighths are played with the offbeat late, at about two thirds of the beat, and musicians read them as straight eighths under a "Swing" marking. PopEx writes them that way when the recording clearly swings:

1. **Evidence.** The confident note onsets and drum hits, measured on the tracked beats.
2. **Rule.** At least 16 offbeat onsets fall between 0.58 and 0.72 of the beat, they are at least 70% of the offbeats (the rest sitting within 0.06 of the straight half beat), and onsets near the sixteenth after the beat are under 15% of the swung ones, since a line of real sixteenths is not swung eighths. Where many onsets lie on the first third of the beat as well (more than a quarter as many as the swung ones), the beats are triplets, and where many lie between 0.72 and 0.80 (more than half as many) the rhythm is dotted; neither is swing. The swing ratio is the median swung position.
3. **Writing.** Every line, and the drum part, is quantized against the swung offbeat: a note played at the swung offbeat is written on the half beat. Every line uses the eighth-note grid, with the reason `swing`. Timing warnings measure each note from where its written position is played, so a well-played swung note is not reported as moved.
4. **Marking and playback.** The MusicXML gets a "Swing" marking with the tempo on bar 1. The MIDI file plays the offbeats at the swing ratio. Saved scores record `timing.swing` (`ratio`, `swungOnsets`, `straightOnsets`, or `null` when straight); the score notes say how many offbeats swung and where.

## Triplets

Beats in three or six are found with all the others ([the rule](#the-rule)). Three equal notes over two beats, a quarter-note triplet, are two beats in three: the first holds its last third, the second its first. Three equal notes over four beats, a half-note triplet, are found the same way: the second note starts on a third of the second beat, the third on a third of the third beat.

A swung recording has no triplets, since swing already explains offbeats at two thirds of the beat.

1. **Writing.** In a triplet beat, note starts and ends are placed on thirds (sixths in a sixteenth-triplet beat); other beats keep their own division. In MusicXML each eighth-note triplet beat is one bracketed group ("3", `time-modification` 3:2), each sixteenth-triplet beat one sextuplet ("6", 6:4), and two triplet beats joined by a note across the beat between them one quarter-note triplet group over both ("3", 3:2). Four beats from beat 1 or 3 of a bar in four whose notes and rests all start and end on thirds of two half notes, with a note or a rest across the middle of the four, are one half-note triplet group ("3", 3:2), so three notes over a bar are written as three bracketed half notes, not as quarters tied to triplet eighths (Cycle 226). A note crossing into or out of a group is split there and tied, and a length inside a group that is not one written value (five sixteenth triplets, say) is split into written values and tied. A gap inside a triplet beat is written as a rest so the group reads as three, while gaps elsewhere stay invisible spacers. MIDI places triplets exactly (160 ticks of 480).
2. **Saved data.** Each line's `rhythmGrids` entry records `tripletBeats` (schema 12). The validator allows notes on thirds only in lines with triplet beats, and in no more beats than recorded. The review table writes positions as ⅙, ⅓, ⅔ and ⅚, for example "beat 2⅓ · ⅓ beat".

## What is saved

Each line's decision is saved with the score as `rhythmGrids`: the grid unit, the number of confident onsets, the number within 30 ms of an "e" or "a", the number near neither grid (`strayOnsets`, from schema 22), and the reason (`beat-rhythm` for a line with sixteenths, `off-eighth-onsets` and `close-notes` in older scores, `insufficient-evidence`, `tempo-too-fast`, or `swing` for every line when the recording swings). The standard-notation layer note on the recording says which lines use sixteenths.

Before a score is saved, every predicted note is checked against its own line's grid. Musician corrections can still move any note in sixteenth steps, whatever its line's grid, and the original prediction is kept.

The drum part has one grid for the whole song. Drums are played more exactly than other lines, so a fixed rule does: every moment with a recognised drum counts once, and sixteenths need at least three moments within 30 ms of an "e" or "a" that make up at least 15% of all. Between 166 and 200 BPM any moment is near a sixteenth, so it has to be within a quarter of one, and at least as many moments have to be on a sixteenth as fit neither grid. Otherwise drums stay on eighths. They swing like the pitched lines when the recording swings, and never use triplets. Hits far from the grid are counted and warned about.

## Limits

- Triplets are written as eighth-note triplets and sextuplets within one beat, quarter-note triplets across two beats and half-note triplets across four. A half-note triplet is often missed when it is not played close to exactly: in made-up songs at 70 to 120 BPM it was written as one group in 53 of 62 bars played exactly, 40 of 62 played within about 15 ms and 11 of 62 within about 30 ms, and the missed ones are written on eighths. No bar of straight eighths and quarters became one. Quintuplets and other tuplets are not detected, a beat whose triplet notes merge into one long note may be missed, and fast sixteenth triplets are often split between the top line and the accompaniment of a full mix. Thirty-second notes are not detected. These are written on the nearest grid, and the score warns when notes shift by more than 50 ms.
- A beat whose notes mix thirds with sixteenths cannot be one triplet group; corrections can create that mix (they move notes in quarter-beat steps), and such a beat is written with plain durations.
- Swing is one feel for the whole recording: a song that swings only in one section, or a swung sixteenth feel, is written straight. A hard swing past 0.72 of the beat (close to a dotted eighth and sixteenth) is not claimed.
- MusicXML 3.1 has no swing element, so the marking is text; notation software plays the score straight unless told to swing. The MIDI file plays it swung.
- Ornaments (trills, grace notes, runs that fit no division) are written on the nearest places.

## One voice, one note at a time

A singer sliding into a note, or a finger touching a bass string on the way, makes a sound of a tenth of a second before the note that is meant. Both round to the same place in the bar. Until `score-construction-v10` they were written as a chord, which no voice can sing. For the vocal and bass stems and for the melody and the lowest line of a full mix ([`app/one_voice.py`](../app/one_voice.py)):

1. A sound shorter than 0.13 s that starts less than 0.15 s before a clearly longer note is left out.
2. Otherwise one of the two moves to the next place of the line's grid, if that place is free and the note was played near it (three quarters of a step). Nothing moves into or out of triplet beats.
3. Otherwise the longer note stays.
4. Every note ends where the next begins.

The review notes say how many notes were left out; the transcription keeps them. On 32 well-known songs from stems, 42 of 3,750 sung notes were written as such a pair. Now none are, 92.1% instead of 91.4% of the written notes are right, and as many of the sung ones are found (88.1%, 88.3% before). In music too fast for its grid, such as runs at 200 beats per minute, real notes are lost this way.
