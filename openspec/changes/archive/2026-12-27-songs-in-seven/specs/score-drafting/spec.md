## RENAMED Requirements

- FROM: `### Requirement: Two and five beats per bar can be chosen`
- TO: `### Requirement: Two, five and seven beats per bar can be chosen`

## MODIFIED Requirements

### Requirement: Two, five and seven beats per bar can be chosen
The time signature choice SHALL offer 2/4, 5/4 and 7/4 beside the others. A draft made with one of them SHALL be written, exported and played with that many beats in every bar, and its chords SHALL be heard on those bars.

#### Scenario: A song in 2/4
- **WHEN** a song in 2/4 was drafted in 4/4, and the musician chooses 2/4 and drafts again
- **THEN** every bar holds two beats in the score, the MusicXML file and the MIDI file

#### Scenario: A song in 5/4
- **WHEN** the musician chooses 5/4 and drafts again
- **THEN** bars hold five beats and start where drums and harmony say

#### Scenario: Four beats without drums
- **WHEN** a recording without drums is drafted in 4/4 because of its notes
- **THEN** a review note says that 2/4 can be chosen

#### Scenario: A song in 7/4
- **WHEN** the musician chooses 7/4 and drafts again
- **THEN** every bar holds seven beats in the score, the MusicXML file and the MIDI file

#### Scenario: A song in 7/8
- **WHEN** a song in 7/8 with 120 quarter notes per minute is drafted in 7/4
- **THEN** a review note says that each bar holds two of its bars, and that a tempo of 240 gives one bar each

