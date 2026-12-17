# score-drafting Specification

## Purpose

Builds a saved, versioned, rehearsal-ready draft score for one recording version: bars that follow the recording, parts by source line, a drum part, key signature and sections.

## Requirements

### Requirement: One-action drafting
**Draft the score** SHALL run the remaining steps in order (separation when set up and allowed, transcription, interpretation, harmony, score), reuse steps that are already current, and show each step's progress. Optional steps may be skipped, each with a stated reason.

#### Scenario: Draft a new recording
- **WHEN** a recording is added
- **THEN** drafting starts straight away and ends with a saved draft score, or with a failed step that can be retried while earlier results remain

#### Scenario: Draft again after a change
- **WHEN** the musician drafts again after changing a choice (time signature or tablature line)
- **THEN** only the steps affected by that choice run again

### Requirement: Bars follow the recording
Bar lines SHALL come from the tracked beats, not one global tempo, with the meter (3/4, 4/4, 6/8) taken from where kick, snare and bass repeat. Without that evidence the meter comes from the analysis, or an announced 4/4 fallback is used.

#### Scenario: Drums mark 3/4
- **WHEN** the kick and snare repeat every three beats
- **THEN** the score has bars of three beats and says the bar length came from the drums and bass

#### Scenario: Musician chooses the time signature
- **WHEN** the musician chooses 3/4, 4/4, 6/8 or 12/8 under Time signature and drafts again
- **THEN** the score is written in that time signature, recorded as the musician's choice

### Requirement: Readable rhythm with stated limits
Each source line SHALL be written on an eighth-note grid unless its onsets clearly show sixteenths. Clear swing, triplets, sextuplets and quarter-note triplets SHALL be written as such, and notes moved notably to fit the grid SHALL be counted in warnings.

#### Scenario: Off-grid notes
- **WHEN** notes start more than 50 ms from the written grid
- **THEN** the score says how many note starts moved

### Requirement: Parts by source line
The score SHALL have one part per reliable source line (lead vocal or melody, accompaniment reduction on a grand staff, bass line in bass clef) plus a separate drum part of broad voices, and never claim instruments it did not detect.

#### Scenario: Accompaniment is a reduction
- **WHEN** the accompaniment stem or the middle of the full mix is written
- **THEN** it appears as an explicitly labelled reduction with at most four notes per staff, while the saved data keeps every note

### Requirement: Saved, fingerprinted drafts
Each saved score SHALL record the exact versions of the evidence it used and be flagged out of date, while staying readable, when that evidence or a later pipeline version would change it.

#### Scenario: Evidence changes
- **WHEN** harmony is re-run or a newer score version exists for a recording
- **THEN** the saved score is flagged out of date with a reason, and its downloads still work
