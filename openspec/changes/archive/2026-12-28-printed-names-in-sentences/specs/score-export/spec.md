## MODIFIED Requirements

### Requirement: Printed notes keep their heads
Printed music SHALL be black, and each note SHALL keep the shape of its head: crosses for cymbals and hi-hat, and triangles for drums that could not be told apart. A score with such triangles SHALL say what they mean in a few words above its first bar.

#### Scenario: A full score with grey notes on the screen
- **WHEN** the musician prints a full score while doubtful notes are shown in grey
- **THEN** the printed notes are black and the hi-hat still has crosses

#### Scenario: What a triangle means
- **WHEN** a drum part holds a hit that could not be told apart
- **THEN** its first bar says "Triangle: unknown drum", clear of the notes beside it
