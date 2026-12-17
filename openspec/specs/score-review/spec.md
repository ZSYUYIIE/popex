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
