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
Percussion hits SHALL be saved as their own events (time, strength, broad kind, confidence), never mixed into pitched notes. One event SHALL hold every drum that sounds at that moment, such as a hi-hat with a kick.

#### Scenario: Drums are heard
- **WHEN** the recording contains drum hits
- **THEN** percussion events are saved separately from pitched notes, with unresolved hits labelled as unresolved

#### Scenario: A hi-hat sounds with the kick
- **WHEN** a hi-hat plays eighth notes over a kick on beats 1 and 3 and a snare on beats 2 and 4, in a drums stem or a full mix
- **THEN** the hi-hat is saved on the beats together with the kick and the snare, and between them on its own

### Requirement: Raw evidence is immutable
Raw transcription SHALL never be modified by later steps or by musician corrections.

#### Scenario: Correcting a note
- **WHEN** a musician corrects a note in the score
- **THEN** the raw transcription file is unchanged

### Requirement: No drums written where none play
A full mix, and a drums stem much quieter than the recording, SHALL get percussion events only where a drum part keeps coming back in more than one voice. When none does, no percussion events SHALL be saved and the transcription SHALL say why. A drums stem at a drum kit's level SHALL keep every hit.

#### Scenario: A song without drums
- **WHEN** a recording of a strummed guitar and a voice is transcribed without stems
- **THEN** no drum part is written, and the result says that no steady drum part was heard

#### Scenario: A song without drums, separated
- **WHEN** the same recording is transcribed from stems and the guitar leaks faintly into the drums stem
- **THEN** no drum part is written, and the result says that noises in the faint drums stem were left out

#### Scenario: A quiet drummer
- **WHEN** a drums stem is faint but kick, snare and hi-hat keep coming back in it
- **THEN** its hits are saved

### Requirement: Drums heard anew by a newer detector
Drafting again SHALL transcribe a recording whose saved transcription came from an earlier detector, and a score with drum hits from it SHALL be marked out of date.

#### Scenario: A score from the earlier detector
- **WHEN** a score was built from `stem-notes-onset-v3` or earlier with drum hits
- **THEN** it is marked out of date with the reason `drum-voices`, stays readable, and drafting again hears the drums anew

### Requirement: A melody keeps notes that ring into the next
When vocals or bass are reduced to one line, a note that still sounds when the next one of the line begins SHALL keep both notes, with the earlier one ending where the next begins. A note that sounds inside a longer and stronger one, such as an overtone, SHALL be left out.

#### Scenario: Legato singing
- **WHEN** each sung note rings up to 300 ms into the next
- **THEN** every note of the phrase is in the line, none overlapping

#### Scenario: Overtone of a long bass note
- **WHEN** a faint octave begins inside a long bass note and fades after it
- **THEN** only the bass note is in the line

#### Scenario: Older score from stems
- **WHEN** a score from separated stems was built from `stem-notes-onset-v5` or earlier
- **THEN** the score is flagged and the musician can draft it again, with corrections kept
