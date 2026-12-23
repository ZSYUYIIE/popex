## MODIFIED Requirements

### Requirement: Echoes stay out of the score
The score SHALL leave out the notes the transcription marks as probable overtones or echoes, in the notation, the piano roll, MIDI and playback alike, and SHALL say how many. A score from before they were marked SHALL be shown as out of date.

#### Scenario: A band without stems
- **WHEN** a full mix with bass, drums and chords is drafted
- **THEN** the accompaniment holds the notes judged as played, and a review note says how many sounds were left out

#### Scenario: An older draft
- **WHEN** a score was drafted from a full mix or from stems before echoes were marked
- **THEN** it stays readable and suggests drafting again
