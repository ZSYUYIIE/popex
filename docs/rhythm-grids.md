# Rhythm grids

A draft score writes each pitched source line (lead vocal, bass, accompaniment, full-mix melody, or the full mix's top line, lowest line and chords) on its own rhythm grid. Eighth notes are the default. A line moves to a sixteenth-note grid only when its note onsets clearly show sixteenths.

## The rule

For each line, PopEx looks at the onsets of its confident notes (confidence at least 0.50) and counts how many sit on an off-eighth sixteenth, the "e" or "a" of a beat:

- an onset counts when it is within **30 ms** of that position;
- positions are measured on the score's own bar grid, which follows the tracked beats, so a recording whose tempo moves is judged against its own beats rather than one constant tempo.

The line gets a sixteenth-note grid when all of these hold:

- at least **3** confident onsets count;
- they are at least **15%** of the line's confident onsets;
- a sixteenth lasts at least **90 ms** at the score's tempo (up to about 166 BPM). Faster than that, sixteenths are hard to read and easy to mis-detect, so the line keeps eighths and the score says the tempo was too fast. When the tempo moves, an onset only counts where the local sixteenth lasts 90 ms, so a fast passage cannot earn sixteenths that would be unreadable there.

Otherwise the line keeps the eighth-note grid, so a few stray early or late notes never turn a straight line into a busy one.

## Swing

Swung eighths are played with the offbeat late, at about two thirds of the beat, and musicians read them as straight eighths under a "Swing" marking. PopEx writes them that way when the recording clearly swings:

1. **Evidence.** The confident note onsets and drum hits, measured on the tracked beats.
2. **Rule.** At least 16 offbeat onsets fall between 0.58 and 0.72 of the beat, they are at least 70% of the offbeats (the rest sitting within 0.06 of the straight half beat), and onsets near the sixteenth after the beat are under 15% of the swung ones, since a line of real sixteenths is not swung eighths. The swing ratio is the median swung position.
3. **Writing.** Every line, and the drum part, is quantized against the swung offbeat: a note played at the swung offbeat is written on the half beat. Every line uses the eighth-note grid, with the reason `swing`. Timing warnings measure each note from where its written position is played, so a well-played swung note is not reported as moved.
4. **Marking and playback.** The MusicXML gets a "Swing" marking with the tempo on bar 1. The MIDI file plays the offbeats at the swing ratio. Saved scores record `timing.swing` (`ratio`, `swungOnsets`, `straightOnsets`, or `null` when straight); the score notes say how many offbeats swung and where.

## Triplets

A beat of one line is written as a triplet when its onsets clearly divide it in three:

1. **Line offset.** The line's own timing offset is removed first: the median of its confident onsets within a tenth of a beat of a downbeat. A note detector that hears every note slightly early would otherwise push the middle third toward the sixteenth.
2. **Rule for a beat.** Its confident onsets sit at two or more distinct positions. One of them is within 30 ms of the first third of the beat and closer to a third than to any sixteenth. None sits on the "e", "and" or "a". The beat's triplet eighth lasts at least 90 ms.
3. **Rule for a line.** It needs at least two such beats, so a single late note never becomes a triplet. A swung recording has none, since swing already explains offbeats at two thirds of the beat.
4. **Writing.** In a triplet beat, note starts and ends are placed on thirds; other beats keep the line's eighth or sixteenth grid. In MusicXML each triplet beat is one bracketed group of three ("3", with `time-modification` 3:2). A note crossing into or out of a triplet beat is split there and tied. A gap inside a triplet beat is written as a rest so the group reads as three, while gaps elsewhere stay invisible spacers. MIDI places triplets exactly (160 ticks of 480).
5. **Saved data.** Each line's `rhythmGrids` entry records `tripletBeats` (schema 12). The validator allows notes on thirds only in lines with triplet beats, and in no more beats than recorded. The review table writes positions as ⅓ and ⅔, for example "beat 2⅓ · ⅓ beat".

## What is saved

Each line's decision is saved with the score as `rhythmGrids`: the grid unit, the number of confident onsets, the number that sat on an "e" or "a", and the reason (`off-eighth-onsets`, `insufficient-evidence`, `tempo-too-fast`, or `swing` for every line when the recording swings). The standard-notation layer note on the recording says which lines use sixteenths.

Before a score is saved, every predicted note is checked against its own line's grid. Musician corrections can still move any note in sixteenth steps, whatever its line's grid, and the original prediction is kept.

Drum notation stays on an eighth-note grid with broad voices, swung like the pitched lines when the recording swings, with off-grid hits counted and warned about.

## Limits

- Triplets are written per beat, only as triplet eighths (three to a beat): quarter-note triplets across two beats, sixteenth triplets and other tuplets are not detected, and a beat whose two triplet notes merge into one long note may be missed. Thirty-second notes are not detected. These are written on the nearest grid, and the score warns when notes shift by more than 50 ms.
- A beat whose notes mix thirds with sixteenths cannot be one triplet group; corrections can create that mix (they move notes in quarter-beat steps), and such a beat is written with plain durations.
- Swing is one feel for the whole recording: a song that swings only in one section, or a swung sixteenth feel, is written straight. A hard swing past 0.72 of the beat (close to a dotted eighth and sixteenth) is not claimed.
- MusicXML 3.1 has no swing element, so the marking is text; notation software plays the score straight unless told to swing. The MIDI file plays it swung.
- The decision is per line for the whole recording, not per section.
- Onset evidence comes from the note model, so a line whose notes are poorly detected gets an eighth-note grid.
