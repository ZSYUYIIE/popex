## MODIFIED Requirements

### Requirement: Beats per bar heard from the notes without drums
When a recording has no usable drums, the draft SHALL take the beats per bar from where harmony, low notes and long notes repeat, and SHALL write the tempo of the beat and not of its eighths. The score SHALL record that the notes decided and how likely it is, and SHALL ask the musician to check it. Of two beats and four, a slow song SHALL get four unless two are clearly likelier, and the review note SHALL say how to choose the other. A time signature or tempo the musician set SHALL come first.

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
- **WHEN** the harmony and the low notes of a slow song without drums start anew every two beats, and bars of four are unlikely beside them
- **THEN** it is drafted in 2/4, and a review note says to choose 4/4 if the musician counts four

#### Scenario: Two chords to a bar of four
- **WHEN** a song in 4/4 at 58 without drums has low notes on beats 1 and 3, tracked at 58 or set to it
- **THEN** it is drafted in 4/4

#### Scenario: Older drafts in two are flagged
- **WHEN** a score with notes and no drum hits was built in 2/4 by score-pipeline-v63 or earlier, and the musician did not choose it
- **THEN** it is marked out of date with the reason `note-metre` and stays readable

#### Scenario: Eighths in threes
- **WHEN** a song without drums is tracked in eighths, and its bars are six of them in two groups of three
- **THEN** it is drafted in 6/8
