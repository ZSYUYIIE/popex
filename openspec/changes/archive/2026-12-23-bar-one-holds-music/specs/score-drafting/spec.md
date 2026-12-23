## ADDED Requirements

### Requirement: Bar 1 is the bar the music starts in
A score with a beat to follow SHALL open with the bar in which the first written note or drum hit lies. Silence before it SHALL NOT get bars of its own. This SHALL NOT move a bar line, whether it was heard or set by the musician.

#### Scenario: Half a second of silence
- **WHEN** a recording starts with half a second of silence and the music begins on beat 1
- **THEN** bar 1 holds the first notes, and no empty bar stands before it

#### Scenario: An upbeat
- **WHEN** the music begins on beat 4
- **THEN** bar 1 has three beats of rest and the upbeat, and bar 2 is the first full bar

#### Scenario: Older drafts are flagged
- **WHEN** a score of more than one bar was built by score-pipeline-v44 or earlier, and no older reason applies
- **THEN** it is marked out of date with the reason `first-bar` and stays readable
