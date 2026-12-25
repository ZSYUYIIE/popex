## MODIFIED Requirements

### Requirement: Drums and chords are corrected on the roll
The drum hits and chords of the piano roll SHALL be corrected in the roll like its notes, with a press or with the keyboard, and one undo for all of them. A press in the drum lane SHALL mean the beat at which a hit would be drawn there. A bar SHALL offer one field for each of its beats, so that it can hold the chords the musician hears, each where it starts; the page SHALL say that an empty beat keeps the chord before it. The table SHALL offer the same fields.

#### Scenario: A snare heard as a tom
- **WHEN** the musician presses the hit in the roll and chooses "Snare or middle drum"
- **THEN** the hit is a snare in the roll, the table and the notation, it stays chosen, and "Undo" takes it back

#### Scenario: A kick is missing
- **WHEN** the musician presses the row of the kick right under a snare and then "Add hit"
- **THEN** a kick is added on the beat of that snare

#### Scenario: A wrong chord
- **WHEN** the musician presses the only chord of bar 7, types "Dsus4" and presses Enter
- **THEN** bar 7 has that chord

#### Scenario: One of two chords is wrong
- **WHEN** a bar holds C and then Am from beat 3, and the musician presses the second one and types "F"
- **THEN** the bar holds C and then F from beat 3, on the page, in the notation and in every download

#### Scenario: A chord that starts inside the bar
- **WHEN** the musician writes a chord on beat 3 only and the bar before ends with G
- **THEN** the bar goes on with G until beat 3; where no chord comes before, the page asks for one on beat 1

#### Scenario: Removing the chords
- **WHEN** the musician empties every beat of a bar that held two chords
- **THEN** the bar has no chord any more, and "Undo" brings both back

#### Scenario: Merged hits
- **WHEN** two hits are written as one
- **THEN** the roll shows and chooses one hit, and the table still lists both
