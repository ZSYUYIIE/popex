## Why

Reading the full score of the synthetic test song (C, G, Am, F, with no sharps) on main, the accompaniment reduction shows stray sharps far below and above its grand staff: G#1 under the bass clef and G#6 on ledger lines above the treble.

The saved draft shows all 11 out-of-key accompaniment notes are G#1 or G#6, with confidence around 0.32, sounding for 0.10 to 0.16 s, each in the same written slot as a drum hit. They are the drums heard as pitches: a kick as a low note, a cymbal as a high one. A note model working on a full mix does this often.

In all, 39 of the 233 accompaniment notes are faint, very short and on a drum hit. They make the reduction harder to read and add accidentals the music does not have.

## What Changes

- The accompaniment reading reduction (notation only) leaves out a note that is:
  - below 0.4 confidence;
  - sounding for less than 0.2 s;
  - starting in the same written slot as a drum hit.
- The score data, the review list, and MIDI keep every note, and the raw events are unchanged.
- A review warning counts these notes, separately from the existing count of quieter or repeated notes.
- Melody, bass, vocal and fretted parts are not filtered.
- Existing scores get the cleaner notation at once, because notation is rendered from the saved data. The warning appears when a score is next drafted.

## Capabilities

### Modified Capabilities

- `score-drafting`: adds the requirement "Drum sounds kept out of the accompaniment notation".

## Impact

`app/score_construction.py` (`likely_drum_sound`, `reading_reduction(drum_slots=)`, sounded length carried to the notation), `app/score_pipeline.py` (warning).
