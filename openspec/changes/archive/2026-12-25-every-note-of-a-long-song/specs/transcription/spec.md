## ADDED Requirements

### Requirement: A long song keeps all of its notes
Transcription and score SHALL have room for every note and drum hit of half an hour of a dense song. Where a recording holds even more, the longest line SHALL give up its faintest notes and the draft SHALL say how many, so that the recording still gets its score.

#### Scenario: A dense song of six minutes
- **WHEN** the accompaniment of a song holds 3000 notes
- **THEN** all of them are in the transcription and in the score

#### Scenario: Stems of a very long recording
- **WHEN** the notes of all stems together are more than a score can hold
- **THEN** the score is written without the faintest notes of the longest line, and a warning says how many were left out

#### Scenario: A score from before
- **WHEN** a score with thousands of notes was drafted when a line could hold 2400
- **THEN** it is marked as out of date, says that it could have lost its softest notes, and drafting again brings them back
