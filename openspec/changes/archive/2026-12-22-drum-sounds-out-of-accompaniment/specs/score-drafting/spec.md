## ADDED Requirements

### Requirement: Drum sounds kept out of the accompaniment notation
The accompaniment reading reduction SHALL leave out a note that is probably a drum heard as a pitch: below 0.4 confidence, sounding for less than 0.2 seconds, and starting in the same written slot as a drum hit. The score data and MIDI SHALL keep the note, and the review warnings SHALL count such notes.

#### Scenario: A cymbal heard as a high G sharp
- **WHEN** the rest of the full mix has a G#6 at 0.33 confidence sounding for 0.14 s on the same eighth as a cymbal hit
- **THEN** the accompaniment notation does not show it
- **AND** the MIDI and the score data still contain it, and a warning counts it

#### Scenario: Real accompaniment notes stay
- **WHEN** an accompaniment note is confident, or rings longer than 0.2 s, or does not start with a drum hit
- **THEN** the notation keeps it under the usual reduction rules

#### Scenario: Other parts are not filtered
- **WHEN** a melody, bass, vocal or fretted note is faint and short on a drum hit
- **THEN** it stays in that part's notation
