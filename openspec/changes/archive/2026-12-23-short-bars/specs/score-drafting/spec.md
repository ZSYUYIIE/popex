## ADDED Requirements

### Requirement: A single bar can be shorter
For bars of quarter notes, the musician SHALL be able to say that one bar has fewer beats than the others, and whether the bars before it or after it are right. Drafting again SHALL give that bar its beats, leave the bars on the right side where they are, move the bars on the other side, hear the chords on the new bars, and name the bar in the review notes. No note or drum hit SHALL be written on a beat the bar does not have. Every marked bar SHALL be listed and SHALL be removable on its own.

#### Scenario: Half a bar before the chorus
- **WHEN** the bars of a song in 4/4 are right up to bar 24 and half a bar off afterwards, and the musician says that bar 24 has two beats, with the bars before it right, and drafts again
- **THEN** bar 24 is a bar of two beats, bars 1 to 23 start where they did, and the bars after it start on beat 1

#### Scenario: Right only after the short bar
- **WHEN** the bars up to bar 24 are half a bar off, those after it are right, and the musician says so when marking bar 24
- **THEN** the bars after it start where they did, and those before it start on beat 1

#### Scenario: Several short bars
- **WHEN** a song has three short bars and the musician marks them one after the other from the start
- **THEN** no mark moves the bars that were already right before it

#### Scenario: Taken back
- **WHEN** the musician removes a marked bar and drafts again
- **THEN** that bar has all its beats and the score is as before

#### Scenario: Not possible
- **WHEN** the bar is the first one, the score is in 6/8 or 12/8, or the beat of the recording could not be followed
- **THEN** the change is refused or not offered, with what to do instead where there is something

#### Scenario: Correcting a note near a short bar
- **WHEN** a note is given a length that reaches over the end of a short bar
- **THEN** the length counts only beats that are there, and a start on a missing beat is not accepted
