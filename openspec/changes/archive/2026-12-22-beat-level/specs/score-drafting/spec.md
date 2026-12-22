## ADDED Requirements

### Requirement: Slow songs keep their own tempo
When the tracked beats are the eighths of a slower song, bars SHALL be built from every other tracked beat. That SHALL need both that hardly anything plays between the tracked beats and that a bar takes eight of them, shown by the snare or, without drums, by the length of the chords. The score SHALL say which tempo was read first.

#### Scenario: A ballad tracked in eighths
- **WHEN** a 70 beats per minute ballad with eighth hi-hats and the snare on beats 2 and 4 is tracked at 140
- **THEN** the score is written at 70 with the snare on beats 2 and 4, and a review note names 140

#### Scenario: A fast song in quarters
- **WHEN** a song at 140 has nothing between its beats and the snare on every second beat
- **THEN** its tempo is kept

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes was built by score-pipeline-v26 or earlier from a tracked tempo of 110 or more
- **THEN** it is marked out of date with the reason `beat-level` and stays readable
