## ADDED Requirements

### Requirement: Beats per bar heard from the notes without drums
When a recording has no usable drums, the draft SHALL take the beats per bar from where harmony, low notes and long notes repeat, when that is likely enough, and SHALL write the tempo of the beat and not of its eighths. The score SHALL record that the notes decided and how likely it is, and SHALL ask the musician to check it. A time signature or tempo the musician set SHALL come first.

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
