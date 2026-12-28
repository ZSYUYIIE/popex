## MODIFIED Requirements

### Requirement: Bars of two beats are found
In a song in 4/4, the draft SHALL look for single bars of two beats, and with drums also for bars of three beats and for a single beat after a whole bar. It SHALL write them where the harmony, the bass and any drums after them clearly start their bars sooner, and without drums also where music that comes again has its bars. The review notes SHALL name each, say that the place can be a bar or two off and where to change it. When none is clear enough, no bar SHALL be shortened.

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

#### Scenario: The band starts anew
- **WHEN** a song has a bar of two beats with a drum fill, after which the drums and the bass start their pattern again
- **THEN** that bar has two beats, and the bars after it start with the pattern

#### Scenario: A held note
- **WHEN** the band waits one beat longer before it goes on
- **THEN** a bar of one beat follows the whole bar, and the bars after it start on beat 1

#### Scenario: Close to the end
- **WHEN** a shorter bar seems to lie within five bars of the start or the end
- **THEN** it is not written

#### Scenario: Half a bar without drums
- **WHEN** a song in 4/4 without drums has a bar of two beats, and its verse and chorus are played both before and after it
- **THEN** that bar has two beats in the draft, the bars on both sides start on beat 1, and a review note names it

#### Scenario: Free playing
- **WHEN** a pianist stretches time in a piece in 4/4 that has only whole bars
- **THEN** bars in which the beat was lost are divided evenly as before, and no bar is written with two beats

#### Scenario: A free drummer
- **WHEN** a drummer varies the bars of a song that has only whole bars, with soft strokes between the beats and long fills
- **THEN** no bar is shortened, and every bar starts on beat 1
