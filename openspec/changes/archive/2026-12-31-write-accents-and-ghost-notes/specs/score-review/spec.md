## ADDED Requirements

### Requirement: Accents and ghost notes can be written
The musician SHALL be able to mark a drum hit as an accent or a ghost note, or make it plain again, as a correction that undo takes back. An accent SHALL get its sign and a ghost note a notehead in parentheses, on the page, in print and in the MusicXML. In the MIDI file and the written notes an accent SHALL be louder than every plain hit and a ghost note softer. PopEx SHALL NOT claim either by itself, and the measured strength SHALL stay unchanged.

#### Scenario: A backbeat with ghost notes
- **WHEN** the musician marks the snare on beat 2 as an accent and the one after it as a ghost note
- **THEN** the notation shows an accent sign and a head in parentheses, and the MIDI file plays one louder and one softer than the plain hits

#### Scenario: The strokes of a groove are copied
- **WHEN** a bar with accents is copied to other bars
- **THEN** the hits there have the same accents

#### Scenario: What PopEx hears
- **WHEN** a score is drafted
- **THEN** no hit is an accent or a ghost note
