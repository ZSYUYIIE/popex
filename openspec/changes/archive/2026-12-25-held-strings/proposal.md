## Why

The tablature chose every note's string without looking at the notes still sounding. A note held on the open G string was cut short by the next note fretted on the same string, though the D string could play it. A guitarist reading such tablature cannot let the first note ring. On made-up fingerstyle lines whose notes ring over each other, 1,119 of 3,840 notes were cut so.

## What Changes

- Playing a note on a string whose note is still held costs the fingering as much as a move of a few frets, less when the held note would end soon, and nothing within 0.1 s of its end or for the same fret struck again.
- `tab-fingering-v3`. Saved scores keep the fingering they were drafted with until they are drafted again.

## Non-goals

- Techniques, let-ring markings, or blocking strings by chord shapes held with the fretting hand.
- Flagging older scores as out of date: their fingering is still playable.

## Impact

- `app/tablature.py`. On the same made-up lines 678 notes are cut, the hand sits a little higher (mean fret 4.05 instead of 3.42), and one note in 3,840 gets no position.
