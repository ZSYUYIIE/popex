## ADDED Requirements

### Requirement: Doubtful chords come with what else they could be
A chord symbol heard in the recording whose chance of being right as it is named, its third included, is low SHALL be marked as doubtful in the piano roll and in the table, and SHALL offer the next likely chords, up to three.

#### Scenario: Major or minor
- **WHEN** the root of a chord is clear and its third is not
- **THEN** the chord is doubtful, and the other one on the same root is offered

#### Scenario: Chords from before
- **WHEN** a score with chord symbols was drafted before chords were marked
- **THEN** it stays readable, and says that drafting again shows which chords may be wrong and what else they could be

### Requirement: The musician goes through the doubtful chords
The page SHALL lead from one doubtful chord to the next and say how many are left. Choosing an offered chord, writing the chords of the bar or saying that they are right SHALL settle the bar as a correction that can be undone. Every step SHALL work with a press and with the keyboard.

#### Scenario: One press puts it right
- **WHEN** the musician presses "Am" beside a doubtful C on beat 3
- **THEN** the bar has Am from beat 3 and keeps its other chords, the next doubtful chord is chosen, and "Undo" brings C back with its mark

#### Scenario: The chord is right
- **WHEN** the musician says that a doubtful chord is right
- **THEN** its mark goes and nothing else in the score changes
