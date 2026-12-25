## Why

Three notes over a bar of four, a half-note triplet, are common in slow pop songs. PopEx placed them on the right thirds but wrote them as a quarter tied to a triplet eighth, a half-note triplet, and a triplet eighth tied to a quarter, under a bracket over beats 2 and 3 only. A musician has to work out that this is three even notes.

## What Changes

- Four beats from beat 1 or 3 of a bar in four whose notes and rests all fall on thirds of two half notes, with a note or a rest across their middle, are written as one half-note triplet group (3:2) in MusicXML.
- The rhythm documentation, the README and the spec say what is written and how often a half-note triplet is found.

## Non-goals

- Finding more half-note triplets. Which beats are in three is decided as before.
- Quintuplets and other tuplets. Half-note triplets across a bar line.

## Impact

- `app/score_construction.py` (MusicXML export only). Saved scores do not change, so no version changes and older scores get the new writing when they are downloaded.
