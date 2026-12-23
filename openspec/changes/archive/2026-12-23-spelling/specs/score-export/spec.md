## ADDED Requirements

### Requirement: Chords and notes are named as musicians write them
The notation, the exports, the review and the comparison SHALL name chords and notes from the key signature, the sounding chord and the circle of fifths. Notes of the key SHALL keep the name the signature gives them, chords outside the key SHALL take the nearest name around the key, and notes of a chord SHALL follow its root. Naming SHALL NOT change any pitch, and a chord the musician typed SHALL keep its spelling.

#### Scenario: A borrowed chord
- **WHEN** a song in C major has the chord that sounds B flat, D and F
- **THEN** it is written Bb, and its notes are B flat, D and F

#### Scenario: A chord that leads elsewhere
- **WHEN** an A7 sounds in C major
- **THEN** its third is written C sharp

#### Scenario: A chord the musician typed
- **WHEN** the musician corrects a chord to A#7
- **THEN** it is shown and exported as A#7

### Requirement: Accidentals are written as in printed music
A sharp, flat or natural sign SHALL be written once a bar for each line or space, and again only when the note there changes. A note that returns to the pitch of the key signature in the same bar SHALL get its sign. A note tied over the bar line SHALL NOT get a new sign.

#### Scenario: The same altered note twice in a bar
- **WHEN** a bar in C major has B flat twice and then B natural in the same octave
- **THEN** the first B has a flat, the second has no sign, and the third has a natural
