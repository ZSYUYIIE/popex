# Rhythm grids

A draft score writes each pitched source line (lead vocal, bass, accompaniment, full-mix melody, or the full mix's melody, lowest line and chords) on its own rhythm grid. Eighth notes are the default. A line moves to a sixteenth-note grid only when its note onsets clearly show sixteenths.

## The rule

For each line, PopEx looks at the onsets of its confident notes (confidence at least 0.50) and counts how many sit on an off-eighth sixteenth, the "e" or "a" of a beat:

- an onset counts when it is within **30 ms** of that position;
- positions are measured on the score's own bar grid, which follows the tracked beats, so a recording whose tempo moves is judged against its own beats rather than one constant tempo.

The line gets a sixteenth-note grid when all of these hold:

- enough confident onsets count: either at least **3** that are at least **15%** of the line's confident onsets, or at least **4** that are at least **2%** of them and at least a tenth as many as the *stray* onsets, those within 30 ms of neither an eighth nor a sixteenth;
- a sixteenth lasts at least **75 ms** at the score's tempo (up to 200 BPM). Faster than that, sixteenths are hard to read and easy to mis-detect, so the line keeps eighths and the score says the tempo was too fast. When the tempo moves, an onset only counts where the local sixteenth lasts 90 ms (75 ms in a song faster than 166 BPM), so a fast passage cannot earn sixteenths that would be unreadable there.

A sung line, a melody or a bass gets it for one more reason: it would lose notes otherwise.

- One voice sounds one note at a time, so of two notes on one eighth only one can be written ([below](#one-voice-one-note-at-a-time)).
- PopEx tries the line in eighths. When that leaves out at least **2** notes that are at least **5%** of the line, and sixteenths would keep at least half of those, the line is written in sixteenths (reason `close-notes`, since `score-pipeline-v59`). Slides into a note do not count.
- Here a sixteenth may last as little as **75 ms** (200 BPM): quick notes that are hard to read are still better than notes that are missing.
- A swinging recording stays in eighths.

A person who sings freely seldom lands within 30 ms of a sixteenth, so the first rule alone kept such lines in eighths and dropped their quick notes.

**Fast songs.** Until `score-pipeline-v59` nothing above 166 BPM could have sixteenths, though metal, punk and drum and bass play them there. Between 166 and 200 BPM the sixteenths are so close together that any onset is near one. So an onset has to be within a quarter of a sixteenth, only the share of 15% counts, and there must be at least as many such onsets as strays.

Otherwise the line keeps the eighth-note grid. The comparison with the strays keeps loosely timed notes from turning a straight line into a busy one.

The second way in was added with `score-pipeline-v33`. Most songs have only a few sixteenths in a line, such as a dotted eighth and sixteenth at the end of a phrase, and rounding those away put them on the wrong eighth. On 16 famous pop songs, wrongly written note starts fell from 3.7% to 0.9% of the notes that were heard correctly.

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
2. **Rule.** At least 16 offbeat onsets fall between 0.58 and 0.72 of the beat, they are at least 70% of the offbeats (the rest sitting within 0.06 of the straight half beat), and onsets near the sixteenth after the beat are under 15% of the swung ones, since a line of real sixteenths is not swung eighths. The swing ratio is the median swung position.
3. **Writing.** Every line, and the drum part, is quantized against the swung offbeat: a note played at the swung offbeat is written on the half beat. Every line uses the eighth-note grid, with the reason `swing`. Timing warnings measure each note from where its written position is played, so a well-played swung note is not reported as moved.
4. **Marking and playback.** The MusicXML gets a "Swing" marking with the tempo on bar 1. The MIDI file plays the offbeats at the swing ratio. Saved scores record `timing.swing` (`ratio`, `swungOnsets`, `straightOnsets`, or `null` when straight); the score notes say how many offbeats swung and where.

## Triplets

A beat of one line is written as a triplet when its onsets clearly divide it in three or six, and two beats when they divide the pair in three:

1. **Line offset.** The line's own timing offset is removed first: the median of its confident onsets within a tenth of a beat of a downbeat. A note detector that hears every note slightly early would otherwise push the middle third toward the sixteenth.
2. **Labels.** Each confident onset is labelled with the nearest point of its beat within 30 ms: the downbeat, the "e", "and" or "a", the thirds, or the odd sixths (1/6 and 5/6).
   - *Eighth-note triplet* (three to a beat): onsets at two or more distinct positions, one on the first third, none on the "e", "and", "a" or an odd sixth. The triplet eighth lasts at least 90 ms.
   - *Sixteenth-note triplets* (six to a beat): onsets at three or more distinct positions, one on an odd sixth, none on the "e" or "a" (the thirds and the half are also sixths). The sixteenth triplet lasts at least 75 ms.
   - *Quarter-note triplet* (three over two beats): the first beat has an onset on its second third and otherwise only its downbeat, and the next beat has an onset on its first third and nothing else, not even its downbeat.
3. **Rule for a line.** It needs at least two such units (beats or beat pairs), so a single late note never becomes a triplet. A swung recording has none, since swing already explains offbeats at two thirds of the beat.
4. **Writing.** In a triplet beat, note starts and ends are placed on thirds (sixths in a sixteenth-triplet beat); other beats keep the line's eighth or sixteenth grid. In MusicXML each eighth-note triplet beat is one bracketed group ("3", `time-modification` 3:2), each sixteenth-triplet beat one sextuplet ("6", 6:4), and two triplet beats joined by a note across the beat between them one quarter-note triplet group over both ("3", 3:2). A note crossing into or out of a group is split there and tied, and a length inside a group that is not one written value (five sixteenth triplets, say) is split into written values and tied. A gap inside a triplet beat is written as a rest so the group reads as three, while gaps elsewhere stay invisible spacers. MIDI places triplets exactly (160 ticks of 480).
5. **Saved data.** Each line's `rhythmGrids` entry records `tripletBeats` (schema 12). The validator allows notes on thirds only in lines with triplet beats, and in no more beats than recorded. The review table writes positions as ⅙, ⅓, ⅔ and ⅚, for example "beat 2⅓ · ⅓ beat".

## What is saved

Each line's decision is saved with the score as `rhythmGrids`: the grid unit, the number of confident onsets, the number that sat on an "e" or "a", the number of strays (`strayOnsets`, from schema 22), and the reason (`off-eighth-onsets`, `close-notes`, `insufficient-evidence`, `tempo-too-fast`, or `swing` for every line when the recording swings). The standard-notation layer note on the recording says which lines use sixteenths.

Before a score is saved, every predicted note is checked against its own line's grid. Musician corrections can still move any note in sixteenth steps, whatever its line's grid, and the original prediction is kept.

The drum part gets one grid by the same evidence: every moment with a recognised drum counts once, and sixteenths need at least three clear off-eighth moments that make up at least 15% of all, at a tempo of up to 200 BPM (above 166 BPM with the stricter rule for fast songs). Otherwise drums stay on eighths. They swing like the pitched lines when the recording swings, and never use triplets. Hits far from the grid are counted and warned about.

## Limits

- Triplets are written as eighth-note triplets and sextuplets within one beat, and quarter-note triplets across two beats. Half-note triplets, quintuplets and other tuplets are not detected, a beat whose triplet notes merge into one long note may be missed, and fast sixteenth triplets are only found where the note detector hears at least three of them in one line (in the full mix they are often split between the top line and the accompaniment). Thirty-second notes are not detected. These are written on the nearest grid, and the score warns when notes shift by more than 50 ms.
- A beat whose notes mix thirds with sixteenths cannot be one triplet group; corrections can create that mix (they move notes in quarter-beat steps), and such a beat is written with plain durations.
- Swing is one feel for the whole recording: a song that swings only in one section, or a swung sixteenth feel, is written straight. A hard swing past 0.72 of the beat (close to a dotted eighth and sixteenth) is not claimed.
- MusicXML 3.1 has no swing element, so the marking is text; notation software plays the score straight unless told to swing. The MIDI file plays it swung.
- The decision is per line for the whole recording, not per section.
- Onset evidence comes from the note model, so a line whose notes are poorly detected gets an eighth-note grid.

## One voice, one note at a time

A singer sliding into a note, or a finger touching a bass string on the way, makes a sound of a tenth of a second before the note that is meant. Both round to the same place in the bar. Until `score-construction-v10` they were written as a chord, which no voice can sing. For the vocal and bass stems and for the melody and the lowest line of a full mix ([`app/one_voice.py`](../app/one_voice.py)):

1. A sound shorter than 0.13 s that starts less than 0.15 s before a clearly longer note is left out.
2. Otherwise one of the two moves to the next place of the line's grid, if that place is free and the note was played near it (three quarters of a step). Nothing moves into or out of triplet beats.
3. Otherwise the longer note stays.
4. Every note ends where the next begins.

The review notes say how many notes were left out; the transcription keeps them. On 32 well-known songs from stems, 42 of 3,750 sung notes were written as such a pair. Now none are, 92.1% instead of 91.4% of the written notes are right, and as many of the sung ones are found (88.1%, 88.3% before). In music too fast for its grid, such as runs at 200 beats per minute, real notes are lost this way.
