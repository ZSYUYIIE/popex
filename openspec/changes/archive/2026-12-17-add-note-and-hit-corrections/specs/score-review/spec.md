## ADDED Requirements

### Requirement: Add missing notes
A correction SHALL add a note to a score line that already exists, at a bar and beat on a quarter-beat step, with a pitch and a length. The note is marked as added by the musician, has a stable identity that later corrections can target, and is fingered when its line has tablature.

#### Scenario: Add a missing bass note
- **WHEN** the musician adds E2 on beat 3 of bar 5 to the bass line, lasting one beat
- **THEN** the corrected score and its MusicXML and MIDI contain that note with a tablature position, and the original view does not

#### Scenario: Correct an added note
- **WHEN** the musician changes the pitch of a note they added, or deletes it
- **THEN** the change applies to that note, and undo restores the previous state

#### Scenario: Line or position not in the score
- **WHEN** an added note names a line the score does not have, a bar beyond the score, or a beat that is not on a quarter-beat step
- **THEN** the correction is refused with a reason and nothing changes

### Requirement: Add missing drum hits
A correction SHALL add a drum hit with a broad voice at a bar and half-beat position to a score that has a drum part, marked as added by the musician.

#### Scenario: Add a missing snare
- **WHEN** the musician adds a mid drum on beat 2 of bar 3
- **THEN** the corrected drum part and its exports contain the hit, and the original view does not

#### Scenario: No drum part
- **WHEN** the score has no drum part
- **THEN** adding a drum hit is refused with a reason
