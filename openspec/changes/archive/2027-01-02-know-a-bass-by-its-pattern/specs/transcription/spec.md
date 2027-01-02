## ADDED Requirements
### Requirement: A bass is known by its pattern
In a full mix the choice of the bass line SHALL also weigh whether a low note stands where the bass plays in the rounds of its pattern before and after, and whether it has the same pitch there. The bass line MAY take notes that were heard only softly. Such a note SHALL be in no other line.

#### Scenario: A bass note under a kick drum
- **WHEN** a low note is heard softly where the same bass note is clearly played in the bars around it
- **THEN** it counts as more likely to be the bass

#### Scenario: An echo beside the pattern
- **WHEN** a low note stands at a place where the bass never plays
- **THEN** it counts as less likely to be the bass

#### Scenario: A song too short to compare
- **WHEN** the song ends before any pattern could come again
- **THEN** the bass is chosen without an error

## MODIFIED Requirements
### Requirement: The bass line weighs how likely a note is played
When the chance that each note of a full mix is played is known, the choice of the bass line SHALL weigh it beside how much the note looks like a bass, so that a low note that is surely played is not left to the chords only because the bass is of an unusual style. A note that sounds while the line surely holds another one SHALL count as less likely. Notes not chosen SHALL stay in the transcription, unless they were heard only softly.

#### Scenario: A bass the trees are unsure of
- **WHEN** low notes look only a little like a bass but are surely played
- **THEN** the bass line has them

#### Scenario: Echoes among the low notes
- **WHEN** a low note looks like a bass but is most likely an echo
- **THEN** the bass line leaves it out

#### Scenario: A piano plays low while the bass holds a note
- **WHEN** the left hand of a piano plays a note up to E3 during a bass note that is surely held
- **THEN** the bass line keeps its held note whole in most cases
