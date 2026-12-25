## ADDED Requirements

### Requirement: Sixteenths in fast songs
Lines and drums SHALL be able to have sixteenths up to 200 beats per minute. Above 166 the evidence SHALL be stricter, because every onset is near some sixteenth there: an onset counts only within a quarter of a sixteenth, and at least as many onsets have to be on a sixteenth as fit neither eighths nor sixteenths.

#### Scenario: Double bass drums
- **WHEN** a bass drum plays sixteenths at 180 beats per minute
- **THEN** every stroke that was heard is written on its own sixteenth

#### Scenario: A loosely played fast song
- **WHEN** a song at 180 beats per minute is in eighths that are played loosely
- **THEN** it is written in eighths

#### Scenario: Older drafts are flagged
- **WHEN** a score of a song faster than 160 beats per minute was built by score-pipeline-v59 or earlier
- **THEN** it is marked out of date with the reason `fast-sixteenths` and stays readable
