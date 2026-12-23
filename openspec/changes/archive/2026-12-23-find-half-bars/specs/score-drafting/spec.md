## ADDED Requirements

### Requirement: Bars of two beats are found
In a song in 4/4 with a tracked beat and drums, the draft SHALL look for single bars of two beats and write them where the music after them clearly starts its bars two beats earlier. Each SHALL be named in the review notes, which say that the place can be a bar or two off and where to change it, and SHALL be listed as found in the recording. When none is clear enough, no bar SHALL be shortened.

#### Scenario: Half a bar before the chorus
- **WHEN** a song in 4/4 has one bar of 2/4 before its second chorus and its harmony moves with the bars
- **THEN** the draft writes that bar with two beats and the bars on both sides of it start on beat 1

#### Scenario: A song without one
- **WHEN** every bar of a song has four beats
- **THEN** no bar is shortened

#### Scenario: Beat 1 left open
- **WHEN** the kick plays beats 1 and 3 alike and the chord changes do not settle which of them starts the bar
- **THEN** bars start on the beat that the harmony, bass and held notes of the whole song favour, and the score says that it is not confirmed

#### Scenario: Half time
- **WHEN** the kick falls on one beat of the bar and the snare two beats later throughout
- **THEN** bars start on the kick

#### Scenario: Found where there is none
- **WHEN** the musician removes a bar that was found and drafts again
- **THEN** that bar has four beats, the others in the list stay, and nothing is searched until they ask to detect again

#### Scenario: The bar lines are moved
- **WHEN** the musician moves the bar lines of a score in which a bar of two was found
- **THEN** that bar moves with them, and no other bar is shortened because of the move
