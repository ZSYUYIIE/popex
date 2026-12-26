## ADDED Requirements

### Requirement: Without drums the beat is followed on the heard notes
When a recording has fewer than eight drum hits and at least 24 notes, the draft SHALL follow the beat on the notes that were heard, low and long ones more than others, and not on the attacks in the sound. A tempo the musician set SHALL be followed on them as well. Beats the musician tapped, and a 6/8 or 12/8 they chose, SHALL be used as before. The saved analysis SHALL NOT change.

#### Scenario: A singer leads the tracker astray
- **WHEN** a song at 76 without drums, with a bass, chords and a tune that comes late, was tracked at 95
- **THEN** the score is written in 4/4 at 76

#### Scenario: The musician sets the tempo
- **WHEN** they set 75 for that song
- **THEN** its beats are followed at 76, where the notes are

#### Scenario: Somebody drums
- **WHEN** the recording has at least eight drum hits
- **THEN** the beat is found as before

#### Scenario: Older drafts are flagged
- **WHEN** a score with chords and at least 24 notes of a recording without drums was built by score-pipeline-v65 or earlier, the musician tapped no beats and chose neither 6/8 nor 12/8, and no other reason applies
- **THEN** it is marked out of date with the reason `free-bars` and stays readable
