## MODIFIED Requirements

### Requirement: Triplets can be written
Notes of a score that does not count in threes already SHALL be added, moved and lengthened also in thirds and sixths of a beat. Three notes that follow each other within two beats of a bar, or spread over four, SHALL become one even triplet with one action, which one undo takes back. What was heard as triplets SHALL be kept apart from what the musician wrote.

#### Scenario: Three notes become a triplet
- **WHEN** the musician chooses an eighth and two sixteenths on beat 1 and presses "Even triplet"
- **THEN** the three notes start on the thirds of beat 1, the MusicXML has them as one bracketed group, and "Undo" brings all of them back

#### Scenario: Triplet steps
- **WHEN** the musician chooses steps of eighth triplets and moves a note later
- **THEN** it goes to the next third of a beat, and its new place is read as such

#### Scenario: A triplet note grows
- **WHEN** a note on a third of a beat is made longer
- **THEN** it keeps its start and ends on the next third

#### Scenario: A song that swings
- **WHEN** a triplet is written in a song that swings
- **THEN** its three notes sound evenly spaced, and the eighths still swing

#### Scenario: Halfway to a triplet
- **WHEN** a beat holds a note on a third and another on a sixteenth
- **THEN** every note in the MusicXML still has a written value

#### Scenario: A score in 6/8
- **WHEN** a correction asks for a third of a beat in a score in 6/8 or 12/8, or in one drafted before triplets were written
- **THEN** it is refused with the reason, and the page does not offer it

#### Scenario: Three notes over four beats
- **WHEN** the musician spreads three notes evenly over beats 1 to 4
- **THEN** the sheet has three half notes under one bracket, without ties
