## ADDED Requirements

### Requirement: Every beat is divided as it was played
Each beat of each pitched line SHALL be divided in one, two, four, three or six, by which division explains its notes best. This SHALL take into account how exactly and how late the line is played as a whole, how the beats around it are divided, and what the other lines and the drums do. Notes that may not have been played SHALL have no say. A line SHALL have triplets only when it has at least two beats of them.

#### Scenario: A tune played by a person
- **WHEN** a person plays eighths, sixteenths, a dotted rhythm and triplets, each note a little beside its place
- **THEN** nearly all notes are written where the music has them

#### Scenario: A bass that comes in late
- **WHEN** a bass plays every eighth 55 ms late
- **THEN** it is written on the eighths

#### Scenario: Calm bars of a busy line
- **WHEN** a line has bars of sixteenths and bars of eighths, and one eighth of a calm bar comes early
- **THEN** that note is written on its eighth

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes was built by score-pipeline-v60 or earlier
- **THEN** it is marked out of date with the reason `beat-rhythm` and stays readable

### Requirement: Triplets and dotted rhythms are not swing
A song SHALL NOT be written as swing when many notes lie on the first third of the beat, or beyond the swung place towards the last sixteenth.

#### Scenario: A triplet accompaniment
- **WHEN** a piano plays three equal notes on every beat
- **THEN** the score has triplets and no "Swing" marking

#### Scenario: A dotted accompaniment
- **WHEN** a piano plays a dotted eighth and a sixteenth on every beat
- **THEN** the score has them and no "Swing" marking

## MODIFIED Requirements

### Requirement: Readable rhythm with stated limits
Each source line SHALL be written on eighths unless its notes show sixteenths. Clear swing, triplets, sextuplets and quarter-note triplets SHALL be written as such, and notes moved notably to fit the written rhythm SHALL be counted in warnings.

#### Scenario: Off-grid notes
- **WHEN** notes start more than 50 ms from the written grid
- **THEN** the score says how many note starts moved
