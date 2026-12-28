## ADDED Requirements

### Requirement: The count is checked first where it may be wrong
Where nothing confirmed beat 1 and the tempo moves, the card of a draft SHALL ask to check the count first, SHALL say how often the bar lines of such songs are off, and SHALL play the count with one press beside the settings that mend it. It SHALL NOT ask when the musician has set something about the count, corrected something or marked a bar as checked, nor on a draft that is out of date.

#### Scenario: A song whose bars may be off
- **WHEN** a draft follows a moving tempo and nothing confirmed beat 1, and the musician presses "Hear the count" on its card
- **THEN** the review opens at "How the song is counted" and the recording plays with clicks

#### Scenario: A steady song
- **WHEN** the tempo of a draft holds, or its drums and chords confirm beat 1
- **THEN** the card does not ask, and the count can be heard in the review as before

#### Scenario: The musician has heard it
- **WHEN** the musician has moved the bar lines, set the tempo, corrected a note or marked a bar as checked
- **THEN** the card no longer asks
