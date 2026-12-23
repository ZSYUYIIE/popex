## ADDED Requirements

### Requirement: Notes far below the voice are not sung
In a vocal stem, the transcription SHALL mark up to three notes in a row that lie more than an octave below the notes around them as probably another instrument. Marked notes SHALL stay in the transcription, SHALL be left out of the score, and SHALL be counted in its review notes.

#### Scenario: The bass in the vocal stem
- **WHEN** a voice sings around B4 and one A2 is heard between its notes
- **THEN** the A2 is marked, and the score's vocal line does not have it

#### Scenario: A second singer
- **WHEN** eight notes in a row lie two octaves below the ones before and after
- **THEN** none of them is marked
