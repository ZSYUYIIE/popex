# chord-symbols Specification

## Purpose

Puts chord symbols above the score: heard in the audio, placed on the bars where they sound, and left out wherever the evidence is not clear.

## Requirements

### Requirement: Chords heard in the audio
The harmony step SHALL listen to the recording on every beat of the bar grid, from the separated accompaniment and bass when they sound and the harmonic part of the full mix otherwise. It SHALL name major, minor, 7, maj7, m7 or no chord, each with a confidence, and leave weak segments unnamed.

#### Scenario: A clear progression
- **WHEN** a recording plays a clear progression of triads
- **THEN** the heard chords follow the progression, and drum-only or silent stretches get no chord

#### Scenario: Sevenths need the stems
- **WHEN** a recording has no separated accompaniment
- **THEN** no seventh is claimed, and every heard chord is a triad or no chord

### Requirement: Chords placed on bars only where clear
The score SHALL show at most one chord per bar when one chord covers at least half of the bar without a rival covering a quarter. Otherwise it SHALL show changes at the bar's halves, on a 6/8 bar's second dotted quarter, or on beats, but only where each half or beat has one clear chord; anything else shows no symbol.

#### Scenario: Mid-bar change
- **WHEN** a 4/4 bar plays Am for two beats and F for two
- **THEN** the bar shows "Am then F from beat 3"

#### Scenario: Unclear bar
- **WHEN** a bar's harmony is split without a clear winner in any half or beat
- **THEN** the bar shows no chord symbol, its harmony windows stay visible as review evidence, and it is counted in the review notes

### Requirement: Chords export as structured harmony
Chord symbols SHALL export as MusicXML harmony (root, kind, printed text, slash bass) placed where they sound in the bar, and a symbol the strict parser does not understand SHALL be exported unchanged as words.

#### Scenario: Unknown chord text
- **WHEN** a musician enters a chord such as `Cmaj7#11`
- **THEN** the MusicXML keeps it exactly as words above the bar instead of guessing a kind
