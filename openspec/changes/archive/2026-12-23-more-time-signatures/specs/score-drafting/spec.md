## ADDED Requirements

### Requirement: Two and five beats per bar can be chosen
The time signature choice SHALL offer 2/4 and 5/4 beside the others. A draft made with one of them SHALL be written, exported and played with that many beats in every bar, and its chords SHALL be heard on those bars.

#### Scenario: A song in 2/4
- **WHEN** a song in 2/4 was drafted in 4/4, and the musician chooses 2/4 and drafts again
- **THEN** every bar holds two beats in the score, the MusicXML file and the MIDI file

#### Scenario: A song in 5/4
- **WHEN** the musician chooses 5/4 and drafts again
- **THEN** bars hold five beats and start where drums and harmony say

#### Scenario: Four beats without drums
- **WHEN** a recording without drums is drafted in 4/4 because of its notes
- **THEN** a review note says that 2/4 can be chosen
