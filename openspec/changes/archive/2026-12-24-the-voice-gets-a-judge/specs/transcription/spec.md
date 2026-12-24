## ADDED Requirements

### Requirement: The melody of a voice stem is its likeliest line
The notes of a voice stem SHALL be judged by how likely each is sung, and the melody SHALL be the line of notes that is together the likeliest, one at a time. A note that is probably not sung SHALL be left out even where nothing else sounds, and the transcription SHALL say how many were. Soft notes that are heard only at a lower limit MAY join the line with their mark. With too few notes to compare, the stronger of two notes that sound together SHALL stay.

#### Scenario: An interlude
- **WHEN** the voice rests for four bars and the separation leaves the band faintly in its stem
- **THEN** the melody has rests there

#### Scenario: A wavering note
- **WHEN** a held note is heard in two pieces because the voice wavers
- **THEN** it is one note from its first start on

#### Scenario: A backing instrument louder than the voice
- **WHEN** a remaining note of another instrument is stronger than the sung note at the same time
- **THEN** the sung note is in the melody
