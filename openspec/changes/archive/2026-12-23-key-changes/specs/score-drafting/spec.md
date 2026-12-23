## ADDED Requirements

### Requirement: The key signature changes with the song
When a song stays in another key for at least eight bars and its notes clearly fit another key signature there, the score SHALL change the key signature at that bar and SHALL name chords and notes for the key of their bar. The key of the song SHALL be judged from the bars in its first key. A review note SHALL say in which bar the signature changes, to how many sharps or flats, and that the place can be a bar or two off.

#### Scenario: The last chorus a semitone up
- **WHEN** a song in C major plays its last chorus in D flat major
- **THEN** the score starts without sharps or flats and has five flats from that chorus on, with its chords named D flat and G flat

#### Scenario: A borrowed chord or a short excursion
- **WHEN** a few bars use notes outside the key and the song returns
- **THEN** the key signature stays and those notes carry accidentals

#### Scenario: There and back
- **WHEN** a long middle part is in another key and the first key returns
- **THEN** the signature changes twice and the last part is named for the first key
