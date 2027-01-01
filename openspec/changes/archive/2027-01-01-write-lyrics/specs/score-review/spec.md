## ADDED Requirements

### Requirement: Lyrics under the melody
The musician SHALL be able to type lyrics for one or several bars of a score with a melody, to change them and to take them away. Each syllable SHALL stand under the next note of the melody that starts in its bar, and syllables without a note SHALL stand at the last one. The sheet and the MusicXML SHALL show the lyrics, and words that go on over a bar line SHALL be written as one word. The draft SHALL NOT contain any of its own.

#### Scenario: A line of a verse
- **WHEN** the musician types "we are to-|ge-ther now" from bar 5 on
- **THEN** bars 5 and 6 have three syllables each, "to" and "ge" and "ther" are parts of one word, and one undo takes both bars back

#### Scenario: A note too few
- **WHEN** a bar with two melody notes gets three syllables
- **THEN** the second note has the last two
