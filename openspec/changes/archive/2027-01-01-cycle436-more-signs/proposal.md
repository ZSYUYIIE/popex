## Why

Sheets for practice carry more signs at a note than staccato, tenuto and accent. Classical music and ballads need fermatas, trills, mordents and turns; horn parts need marcato. A musician could not write any of them.

## What Changes

- Any note can have a marcato, a fermata, a trill, a mordent with the note below or above, or a turn.
- The sheet and the MusicXML show the sign once for a chord and a tied note; a fermata stands where the tied note ends.

## Impact

- `app/playing_techniques.py`, the list in the note editor of `app/static/app.js`, docs and tests.
- PopEx does not hear these signs, and the MIDI file stays as it is.
