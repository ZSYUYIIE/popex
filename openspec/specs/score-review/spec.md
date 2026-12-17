# score-review Specification

## Purpose

Lets the musician check the draft against the recording, bar by bar, and correct it without losing the original prediction.

## Requirements

### Requirement: Synchronized review
The recording page and the notation view SHALL play any bar or range of bars of the recording (or of a stem) and mark the bar that is playing.

#### Scenario: Play a bar
- **WHEN** the musician plays bar 12 from the measure table
- **THEN** the recording plays from bar 12's saved start time, and bar 12 is marked as playing

### Requirement: Corrections separate from predictions
Corrections SHALL be kept as a versioned, revision-checked log, separate from the saved prediction. Supported corrections are note pitch, note timing, deleting a note, tablature position, chord symbol, drum voice and timing, and deleting a drum hit.

#### Scenario: Correct a chord
- **WHEN** the musician saves a new chord symbol for a bar
- **THEN** the corrected view shows it, the original view and the saved prediction keep the predicted chord, and the change can be undone

#### Scenario: Stale revision
- **WHEN** a correction is sent against an older revision than the current one
- **THEN** it is refused with 409 and nothing changes

### Requirement: Corrections survive redrafting
Corrections SHALL be re-applied by stable event IDs when the score is drafted again, and any whose target disappeared SHALL be reported rather than dropped silently.

#### Scenario: Redraft after corrections
- **WHEN** the score is drafted again after notes were corrected
- **THEN** corrections whose notes still exist are applied, and the rest are listed as not applied

### Requirement: Add missing notes
A correction SHALL add a note to a score line that already exists, at a bar and beat on a quarter-beat step, with a pitch and a length. The note is marked as added by the musician, has a stable identity that later corrections can target, and is fingered when its line has tablature.

#### Scenario: Add a missing bass note
- **WHEN** the musician adds E2 on beat 3 of bar 5 to the bass line, lasting one beat
- **THEN** the corrected score and its MusicXML and MIDI contain that note with a tablature position, and the original view does not

#### Scenario: Correct an added note
- **WHEN** the musician changes the pitch of a note they added, or deletes it
- **THEN** the change applies to that note, and undo restores the previous state

#### Scenario: Line or position not in the score
- **WHEN** an added note names a line the score does not have, a bar beyond the score, or a beat that is not on a quarter-beat step
- **THEN** the correction is refused with a reason and nothing changes

### Requirement: Add missing drum hits
A correction SHALL add a drum hit with a broad voice at a bar and half-beat position to a score that has a drum part, marked as added by the musician.

#### Scenario: Add a missing snare
- **WHEN** the musician adds a mid drum on beat 2 of bar 3
- **THEN** the corrected drum part and its exports contain the hit, and the original view does not

#### Scenario: No drum part
- **WHEN** the score has no drum part
- **THEN** adding a drum hit is refused with a reason

### Requirement: Recording details load when opened
The recordings page SHALL fetch each recording's full step details (analysis, stems, notes, parts, harmony and score measures) only when its review section is opened or one of its steps is running. Collapsed cards SHALL use the step summaries and the score's light detail.

#### Scenario: Open the recordings page with a long song
- **WHEN** the page loads with a 4-minute song whose details are all collapsed
- **THEN** none of its full interpretation, harmony or score measures are downloaded, and its card still shows its draft, downloads and section strip

#### Scenario: Open a recording's review section
- **WHEN** the musician opens "Review, correct and see each step" on a recording
- **THEN** that recording's step details load and its panels appear, without fetching other recordings' details

#### Scenario: A step is running
- **WHEN** a recording is being drafted
- **THEN** its review section opens on its own and its details load as each step finishes
