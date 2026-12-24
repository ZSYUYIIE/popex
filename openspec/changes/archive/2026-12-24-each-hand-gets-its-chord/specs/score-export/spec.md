## ADDED Requirements

### Requirement: An accompaniment is divided between two hands
Where the accompaniment is written on two staves, each note SHALL stand on the staff of the hand that a pianist would likely take it with. A chord that fits in one hand SHALL mostly stay in one, no hand SHALL be asked to reach further than an octave where the other can take a note, and the hands SHALL not jump from note to note. The saved score and the MIDI file SHALL NOT change.

#### Scenario: A chord across middle C
- **WHEN** the accompaniment plays G3, B flat 3 and D4 over a low G
- **THEN** the chord stands on the upper staff and the low G on the lower one

#### Scenario: A figure that dips below middle C
- **WHEN** a figure of the right hand touches single notes below middle C
- **THEN** it stays on the upper staff

#### Scenario: A score drafted before
- **WHEN** a score saved by an earlier version is opened or downloaded
- **THEN** its accompaniment is divided the same way, and it is not marked out of date for it
