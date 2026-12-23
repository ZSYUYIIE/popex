## ADDED Requirements

### Requirement: The musician can tap every beat
The musician SHALL be able to tap every beat while the recording plays, the first tap on beat 1 of a bar, with a finger, the mouse or the keyboard. Drafting again SHALL put bars, rhythms and chords on those beats, each moved to the notes played there, and SHALL record that they were tapped. A note the player holds SHALL stay one beat. The saved analysis SHALL NOT change.

#### Scenario: A player who stretches time
- **WHEN** the musician taps every beat of a piano piece whose tempo swings and stops, and drafts again
- **THEN** each bar starts on the note played on its beat 1, and a note says how many tapped beats the bars follow

#### Scenario: Going back
- **WHEN** the musician steps back in the recording and taps on
- **THEN** the new taps replace the old ones from there and the earlier ones stay

#### Scenario: Compound time
- **WHEN** the time signature is 6/8 or 12/8
- **THEN** each tap is a dotted quarter

#### Scenario: Tapping stops before the end
- **WHEN** more than eight seconds of music follow the last tap
- **THEN** the bars go on at the tempo of the last beats and a note says so

#### Scenario: The last word counts
- **WHEN** the musician sets a tempo after tapping, or taps after setting a tempo
- **THEN** only the later choice is used
