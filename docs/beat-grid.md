# Bar grid: bars follow the tracked beats

A draft score needs bar lines that sit where a musician counts them. PopEx places them with a beat grid (`beat-grid-v1`, [`app/beat_grid.py`](../app/beat_grid.py)) built from the beats the audio analysis tracked.

## Why not one tempo

Earlier scores used a single tempo for the whole recording and started bar 1 at 0 s. A tempo estimate that is 1% off moves the bar lines by 4 beats over 400 beats, a whole bar in 4/4, and a recording whose tempo moves never fits. On the first real recording measured with the [accuracy scoreboard](accuracy-scoreboard.md), the reported tempo was 0.94% high while the tracked beats themselves were right; bars drifted 6 beats by the end and only 8.6% of them started on a real downbeat. With the beat grid the drift is 0.02 beats and every bar starts on a downbeat.

## How the grid is built

0. **Beats per bar.** The drums and bass decide when they clearly repeat every three or four beats. For each of 3 and 4, and for each of kick-like hits, snare-like hits, and bass-line note onsets (the bass stem, or the full mix's lowest line) with at least 8 hits near a beat, the accent contrast is how far the busiest beat position stands out from the average position, (busiest − average) / busiest. A waltz kick on every third beat scores high for 3 and zero for 4; a rock kick on 1 and 3 with snare on 2 and 4 scores for 4 and not for 3; a kick on every beat says nothing. The contrasts are summed, and a meter is chosen when it scores at least 0.4 and beats the other by at least 0.25 (`meterSource: drums-and-bass`). Otherwise the analysis meter is used, and without one the score falls back to 4/4 and says so. The harmony stage uses the same decision, so chords and bars agree.
0b. **Your choice.** Beside the draft score, *Time signature* can be set to 3/4, 4/4, 6/8 or 12/8 instead of *Detect from the recording*. The choice is saved with the recording and becomes part of the score's inputs, so the saved score is marked out of date until it is drafted again. Drafting again also re-hears the chords on the new bars: their saved grid version carries the choice, for example `beat-grid-v3+m68`. The score records `meterSource: musician` (schema 14) and `sources.meter`, and the recording page shows "(your choice)". For 6/8 the detected pulse is used when there is one; otherwise a tracked beat of 110 per minute or more is taken as the eighth note and a slower one as the quarter note. The first beat of the bar still comes from the recording. A tracker that followed the dotted quarter cannot be turned into 6/8 this way.

   **12/8** has the same pulse question as 6/8. Its grid is built as 6/8 and every two bars are joined into one bar of six quarter beats (twelve eighths). The drums cannot say which bar of each pair comes first: a 12/8 groove (kick on beats 1 and 3, snare on 2 and 4) repeats every half bar. So the pairing that puts more of the chord changes heard in the audio on bar lines than halfway through bars wins. Without such chord changes the first bar starts a pair, and a review note says the bars may be shifted by half a bar. When the second bar of a pair comes first, bar 1 opens with half a bar of lead-in. 12/8 is never chosen automatically, because the same audio is just as correctly 6/8. A detected 6/8 at 66 dotted quarters per minute or slower carries a note suggesting 12/8.
0a. **6/8.** When the drums and bass give three beats per bar, they are also checked for 6/8, where a bar is two beats of three eighths. A beat tracker follows 6/8 at one of three pulses, and each is turned into bars of three quarter-note beats, which last exactly one 6/8 bar:
   - *Quarter notes, on the kick's eighths:* snare hits and bass onsets fall 1.5 beats after the kick (on the "and" of beat 2) at least twice as often as on beats 2 or 3. Positions are counted on half beats within a three-beat cycle from the kick's most common position, so a doubled kick hit does not move it.
   - *Quarter notes between the kick's eighths:* the same, with the kick's most common position on a half beat. The grid moves by half a beat onto the kick.
   - *Eighth notes* (at least 110 per minute): the kick returns every six beats and seldom three beats later (at most a quarter as often), and most snare hits fall three beats after it. The grid keeps every other beat, the ones the kick falls on. A fast waltz's kick on every bar returns every three beats and stays 3/4.

   - *Without drums* (fewer than eight kick-like hits, as with a separated drum stem that is silent): the bass alone can mark the quarter-pulse cases. It needs at least eight onsets on each of two half-beat positions 1.5 beats apart (root and fifth on the two dotted quarters), together at least twice as many as on the positions of beats 2 and 3 of a 3/4 bar. The lower-pitched position is the downbeat. In the full mix, bass and chord attacks are usually heard as low hits themselves, so the drum rules apply there.
   - *Eighth pulse without drums:* a 6/8 tracked at the eighth note cannot be told from a fast waltz with an alternating root and fifth bass, so it is not claimed. Instead, any score with three tracked beats per bar at 130 per minute or more that is not written in 6/8 says that the bars could be half of a 6/8 bar.

   With drums, at least eight kicks are needed. The score records `timing.compound` and is written in 6/8: MusicXML time signature 6/8 with a dotted-quarter tempo mark, and a MIDI 6/8 time signature. Note positions and durations are unchanged, since three quarter notes are six eighths.
1. **Tracked beats.** The analysis beat times are checked (finite, increasing, between 20 and 300 beats per minute). Where the tracker skipped beats, evenly spaced beats are filled in.
2. **Steady or following.** If one straight line explains the beats (residual spread at most 30 ms), the grid is that line; this removes tracker jitter from a recording made to a click. Otherwise each grid beat is a local straight-line fit over the surrounding beats, so the grid follows a tempo that moves.
3. **Settle on the played beat.** Beat trackers tend to report beats a little late. When at least 16 detected drum onsets fall near grid beats, the grid moves by their median offset (at most a fifth of a beat). Off-beat onsets are ignored, so swung eighths do not pull the grid.
4. **Find beat 1.** In 4/4, snare-like hits on beats 2 and 4 and kick-like hits favouring beat 1 identify the first beat of the bar. In other meters, the beat position with the most kick-like hits, and fewest snare-like hits, is beat 1. If the drums do not settle it, analysis downbeats are used only when the analysis meter confidence is at least 0.5 and at least 80% of them agree. Otherwise the grid starts on the first tracked beat.
5. **Start of the recording.** A first downbeat within half a beat of 0 s starts bar 1. A later first downbeat means the recording opens with a pickup; the pickup then gets its own first bar, shown from 0 s.

Beats before the first tracked beat and after the last are extrapolated at the local tempo.

## What a score records

Score documents use schema 6. `timing.beatGrid` is `null` when too few beats were tracked (the score then uses one constant tempo and warns about it), or:

| Field | Meaning |
| --- | --- |
| `version` | `beat-grid-v3` (`beat-grid-v2` before 6/8 was recognised; `beat-grid-v1` before beats per bar came from the drums and bass) |
| `mode` | `steady` or `following` |
| `barPhaseSource` | `drums`, `analysis`, or `none` |
| `barPhaseConfidence` | 0 to 1, or `null` when the source is `none` |
| `onsetShiftSeconds` | how far detected onsets moved the grid |
| `trackedBeats` | beats the analysis supplied |
| `firstBeatSeconds` | time of beat 1 of bar 1; negative when a pickup bar begins before the recording |

`timing.tempoBpm` is the grid's tempo. Each measure's `startSeconds` and `endSeconds` are the real times of its bar lines, so bars may differ in length. Note and hit `startSeconds`/`rawTimeSeconds` are the detected times and are never changed; `startBeat`/`rawBeat` are positions on the grid and can be slightly negative for sound just before bar 1.

Scores built by `score-pipeline-v5` or earlier stay readable and downloadable and are flagged for rebuild.

## Warnings a musician sees

- the tempo moves and bars follow the tracked beats;
- beat 1 could not be confirmed and bars start on the first tracked beat;
- beat 1 comes from the audio analysis alone;
- too few beats were tracked, so bars use one constant tempo.

## Limits

- Bars are only as good as the beat tracking. Half-tempo or double-tempo tracking, or a lost beat in a free passage, gives wrong bars there.
- The backbeat rule covers 4/4 with a recognisable kick and snare, and the kick accent covers 3/4. Four-on-the-floor without a backbeat and music without drums fall back to the analysis or to "unconfirmed".
- Only 3 and 4 beats per bar are inferred from the drums and bass, and 6/8 only from a three-beat result: without drums only at the quarter-note pulse from a root-and-fifth bass, and never at the eighth-note pulse (those scores carry a note instead). 9/8, 12/8 (usually tracked as four beats of three), 5/4 and 7/8 are not recognised. A 6/8 bar gets one chord symbol; the half-bar chord change at the second dotted quarter is not written.
- Meter is one value for the whole recording; changes of meter are not followed.
- MIDI export carries one tempo, so it plays in notated time rather than following the recording.
