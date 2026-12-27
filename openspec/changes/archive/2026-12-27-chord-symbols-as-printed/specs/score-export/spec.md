## ADDED Requirements

### Requirement: Chord symbols look like printed music
The notation page and its printed sheets SHALL draw chord symbols, and the chord shapes for a capo, with flat and sharp signs instead of letters and number signs, and SHALL otherwise write a chord as it is written in the score. Files SHALL NOT change.

#### Scenario: A chord on a flat
- **WHEN** a score with the chords Bb7, F#m7b5 and Eb6 is shown or printed
- **THEN** they read B♭7, F♯m7♭5 and E♭6

#### Scenario: A chord without a name in MusicXML
- **WHEN** the musician writes C7b9 over a bar
- **THEN** it reads C7♭9

#### Scenario: Other words
- **WHEN** a sheet says "Swing" or "Capo 2"
- **THEN** these words are not changed
