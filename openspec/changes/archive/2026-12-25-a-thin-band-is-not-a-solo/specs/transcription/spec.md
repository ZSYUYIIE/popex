## ADDED Requirements

### Requirement: A band heard thinly is not a solo
A recording without separated stems whose notes reach over more than 30 semitones SHALL be written as one line only when its notes hardly ever sound together. Otherwise it SHALL be written with melody, bass, accompaniment and chord symbols, however few of its notes are heard. The highest and the lowest twentieth of the notes SHALL NOT count, so that single wrong notes change nothing.

#### Scenario: A dense band recording
- **WHEN** a band plays in a dense mix, and PopEx hears bass, chord and melody notes that hardly overlap
- **THEN** the score has the parts of a band and chord symbols

#### Scenario: A violin alone over its whole range
- **WHEN** a violin plays alone over three octaves and its notes hardly ring into each other
- **THEN** the score has one melody part

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes and drums but without chord symbols was built without stems from `stem-notes-onset-v37` or earlier
- **THEN** it is marked out of date with the reason `band-as-line` and stays readable
