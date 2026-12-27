## MODIFIED Requirements

### Requirement: The musician goes through the doubtful chords
The page SHALL lead from one doubtful chord to the next and say how many are left. It SHALL count chords, not bars, so that the number is the one the notation page gives. Choosing an offered chord, writing the chords of the bar or saying that they are right SHALL settle the bar as a correction that can be undone. Every step SHALL work with a press and with the keyboard.

#### Scenario: One press puts it right
- **WHEN** the musician presses "Am" beside a doubtful C on beat 3
- **THEN** the bar has Am from beat 3 and keeps its other chords, the next doubtful chord is chosen, and "Undo" brings C back with its mark

#### Scenario: The chord is right
- **WHEN** the musician says that a doubtful chord is right
- **THEN** its mark goes and nothing else in the score changes

#### Scenario: Two doubtful chords in one bar
- **WHEN** nine chords in seven bars are doubtful and nothing is chosen
- **THEN** the review offers to check nine doubtful chords, and settling a bar with two of them leaves seven
