## MODIFIED Requirements

### Requirement: Add missing notes
A correction SHALL add a note to a line of the score, at a bar and beat on a quarter-beat or triplet step, with a pitch and a length. The note is marked as added by the musician, has a stable identity that later corrections can target, and is fingered when its line has tablature.

#### Scenario: Add a missing bass note
- **WHEN** the musician adds E2 on beat 3 of bar 5 to the bass line, lasting one beat
- **THEN** the corrected score and its MusicXML and MIDI contain that note with a tablature position, and the original view does not

#### Scenario: Correct an added note
- **WHEN** the musician changes the pitch of a note they added, or deletes it
- **THEN** the change applies to that note, and undo restores the previous state

#### Scenario: Line or position not in the score
- **WHEN** an added note names a line that this kind of draft does not have, a bar beyond the score, or a beat that is on neither a quarter-beat nor a triplet step
- **THEN** the correction is refused with a reason and nothing changes

## ADDED Requirements

### Requirement: Triplets can be written
Notes of a score that does not count in threes already SHALL be added, moved and lengthened also in thirds and sixths of a beat. Three notes that follow each other within two beats of a bar SHALL become one even triplet with one action, which one undo takes back. What was heard as triplets SHALL be kept apart from what the musician wrote.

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

