## ADDED Requirements

### Requirement: A shorter bar can end in the middle of a beat
For bars of quarter notes, the lengths a musician can give a shorter bar SHALL include those that end in the middle of a beat, each named with its time signature. Drafting again SHALL keep the side called right and place the bars on the other side by that length, also when the tracked beats lose the half beat gradually. Nothing SHALL be written after the half beat, and a triplet there SHALL be refused. The draft SHALL NOT claim to find such bars by itself.

#### Scenario: One bar of 7/8 in a song in 4/4
- **WHEN** bar 17 of a song in 4/4 lacks its last eighth and the musician gives it 3.5 beats, with the bars before it right, and drafts again
- **THEN** bar 17 is written in 7/8, bar 18 returns to 4/4 and the bars after it start on beat 1

#### Scenario: Beats that slide to the new place
- **WHEN** the tracked beats take several beats to lose the half
- **THEN** the next bar line is counted from the start of the marked bar

#### Scenario: A triplet in the half beat
- **WHEN** a musician places a triplet in the half beat at the end of such a bar
- **THEN** the change is refused with the reason and the score stays as it was
