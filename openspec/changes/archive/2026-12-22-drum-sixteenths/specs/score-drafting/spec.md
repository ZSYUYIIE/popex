## ADDED Requirements

### Requirement: Drums on sixteenths when heard
The drum part SHALL be written on sixteenths when its hits clearly show them, by the evidence a pitched line needs, and on eighths otherwise or when the recording swings. The saved score SHALL record which grid was used.

#### Scenario: Sixteenth hi-hats
- **WHEN** hi-hats play sixteenths at 104 beats per minute
- **THEN** every stroke is written on its own sixteenth, beamed by beat, and MIDI plays each one

#### Scenario: A few stray strokes
- **WHEN** hi-hats play eighths and two strokes fall between them
- **THEN** the drum part stays on eighths and the strokes far from it are counted in a warning

#### Scenario: Older drafts are flagged
- **WHEN** a score with drum hits was built by score-pipeline-v25 or earlier
- **THEN** it is marked out of date with the reason `drum-sixteenths` and stays readable
