# transcription Specification

## Purpose

Turns the recording, or its stems, into raw pitched-note events and percussion events, kept separate and never rewritten, as the evidence every score is built from.

## Requirements

### Requirement: Pitched notes per source line
The system SHALL transcribe pitched notes locally: from each separated vocal, bass and accompaniment stem when stems exist, otherwise from the full mix split by register into a top line, a lowest line and the chords between. Each note SHALL keep its confidence and source line.

#### Scenario: Transcribe with stems
- **WHEN** transcription runs on a separated recording
- **THEN** notes are saved per stem, with bass and vocals reduced to one line each and the accompaniment keeping its chords

#### Scenario: Transcribe without stems
- **WHEN** transcription runs on a recording without stems
- **THEN** the full mix is split into three labelled estimated lines, and the result says the lines are estimates of the mix

### Requirement: Percussion events kept apart
Percussion hits SHALL be saved as their own events (time, strength, broad kind, confidence), never mixed into pitched notes.

#### Scenario: Drums are heard
- **WHEN** the recording contains drum hits
- **THEN** percussion events are saved separately from pitched notes, with unresolved hits labelled as unresolved

### Requirement: Raw evidence is immutable
Raw transcription SHALL never be modified by later steps or by musician corrections.

#### Scenario: Correcting a note
- **WHEN** a musician corrects a note in the score
- **THEN** the raw transcription file is unchanged
