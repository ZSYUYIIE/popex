## Why

Cycle 77 lets a guitarist choose a capo, and the TAB frets then count from it. The chord symbols do not follow: with a capo on fret 3 the TAB reads as a C shape while the symbol above it says Eb. A guitarist has to transpose every chord by hand. The user asked for capo chord shapes as the next cycle.

## What Changes

- With a guitar capo in the score's tablature request, each chord symbol that the strict parser understands also gets its shape: the chord name to finger behind the capo.
- **Review.** The measure table shows "Eb (C shape)", in edit mode too. The chord field itself stays at concert pitch.
- **Notation and MusicXML.** The guitar part shows each shape in brackets under its staff, where the chord sounds, and the capo mark reads "Capo 3, chord shapes in brackets" ("Guitar: Capo 3, ..." when the score has other parts). If no line has guitar TAB, the shapes sit with the chord symbols instead. Shapes are plain words, not `<harmony>`, so no program plays them.
- **Tuning.** A guitar tuned a half or whole step down is counted in: half a step down with a capo on fret 1 gives shapes equal to the concert chords.
- **Spelling.** Every root moves by one interval on the circle of fifths, chosen from the score's key signature (or, without one, from the chords), so a song's chords keep their relationships.
- The saved-score API gains `capoShapes`. Shapes are derived from the score being shown, so they follow chord corrections; nothing is saved, and no version or schema changes.

**Staying within the product definition.** The README asks not to prioritise chord diagrams, capo recommendations or easy-chord substitutions. This change only renames the score's own chords for a capo the musician chose. It recommends no capo, simplifies no harmony, draws no diagrams and adds no chord-only view.

## Capabilities

### Modified Capabilities

- `chord-symbols`: adds the requirement "Shapes for a chosen capo".

## Impact

`app/chord_shapes.py` (new), `app/score_construction.py`, `app/main.py`, `app/static/app.js`, `app/static/styles.css`.
