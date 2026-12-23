## MODIFIED Requirements

### Requirement: Beats per bar heard from the notes without drums
When a recording has no usable drums, the draft SHALL take the beats per bar from where harmony, low notes and long notes repeat, and SHALL write the tempo of the beat and not of its eighths. The score SHALL record that the notes decided and how likely it is, and SHALL ask the musician to check it. A time signature or tempo the musician set SHALL come first.

#### Scenario: A lullaby in 3/4 followed in eighths
- **WHEN** a song in 3/4 at 76 without drums is tracked at 152
- **THEN** it is drafted in 3/4 at 76, and a review note names 152

#### Scenario: Notes between the beats
- **WHEN** a song without drums at 152 has notes between most of its beats
- **THEN** its tempo is kept

#### Scenario: Drums are present
- **WHEN** a recording has at least eight drum hits
- **THEN** its bars are found as before

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes of a recording without drums was built by score-pipeline-v31 or earlier
- **THEN** it is marked out of date with the reason `note-metre` and stays readable

#### Scenario: Two beats in a bar
- **WHEN** a song without drums changes its harmony and starts its low notes every two beats of ordinary speed
- **THEN** it is drafted in 2/4

#### Scenario: Eighths in threes
- **WHEN** a song without drums is tracked in eighths, and its bars are six of them in two groups of three
- **THEN** it is drafted in 6/8

## ADDED Requirements

### Requirement: Bars follow a player who stretches time
When a recording has no usable drums, the draft SHALL find the start of every bar from the music around it, so that a beat the tracker lost or counted twice does not move the bars after it. A bar in which that happened SHALL be divided evenly into its beats, and the score SHALL record how many such bars there are and tell the musician. The bar start SHALL count as confirmed only when it is likely enough. A time signature, tempo or bar line the musician set SHALL be kept.

#### Scenario: A lost beat
- **WHEN** the tracker misses a beat in the middle of a piano piece in 4/4
- **THEN** the bars after it start on the right beats again, and a review note says that one bar was divided evenly

#### Scenario: Steady playing
- **WHEN** no beat was lost or counted twice
- **THEN** no bar is reported as slipped

#### Scenario: A bar line the musician set
- **WHEN** the musician moved the bar lines before drafting
- **THEN** a bar starts at that moment and the bars around it follow

#### Scenario: Older drafts are flagged
- **WHEN** a score of more than one bar, with notes of a recording without drums, was built by score-pipeline-v34 or earlier
- **THEN** it is marked out of date with the reason `free-bars` and stays readable
