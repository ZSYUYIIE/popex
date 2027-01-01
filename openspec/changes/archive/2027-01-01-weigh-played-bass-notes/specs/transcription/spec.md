## ADDED Requirements

### Requirement: The bass line weighs how likely a note is played
When the chance that each note of a full mix is played is known, the choice of the bass line SHALL weigh it beside how much the note looks like a bass, so that a low note that is surely played is not left to the chords only because the bass is of an unusual style. No note SHALL be added that way while the line surely holds another one. Notes not chosen SHALL stay in the transcription.

#### Scenario: A bass the trees are unsure of
- **WHEN** low notes look only a little like a bass but are surely played
- **THEN** the bass line has them

#### Scenario: Echoes among the low notes
- **WHEN** a low note looks like a bass but is most likely an echo
- **THEN** the bass line leaves it out

#### Scenario: A piano plays low while the bass holds a note
- **WHEN** the left hand of a piano plays a note up to E3 during a bass note that is surely held
- **THEN** the bass line keeps its held note whole
