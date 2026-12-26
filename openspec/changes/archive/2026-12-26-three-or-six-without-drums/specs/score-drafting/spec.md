## ADDED Requirements

### Requirement: Three or six pulses to the bar without drums
Where a song without drums is counted in threes, the score SHALL be written in 6/8 when its pulses are most likely the eighths of 6/8, and in 3/4 when they are more likely its quarters or its eighths. Where 3/4 and 6/8 are both likely, a review note SHALL name the other one and the setting that changes it. A bar line the musician sets SHALL move the bars and not change the metre.

#### Scenario: A song in 6/8 followed in eighths
- **WHEN** a song in 6/8 without drums, with bass on both dotted quarters, is followed at its eighths
- **THEN** it is written in 6/8 with bars of six of them

#### Scenario: A waltz
- **WHEN** a waltz with its bass on beat 1 and chords on 2 and 3 is followed at 95
- **THEN** it is written in 3/4 at 95

#### Scenario: Older drafts are flagged
- **WHEN** a score with chords and at least 24 notes of a recording without drums was built by score-pipeline-v66 or earlier, is in 3/4 or 6/8 by detection or in a chosen 6/8 or 12/8, the musician tapped no beats, and no other reason applies
- **THEN** it is marked out of date with the reason `note-metre` and stays readable

### Requirement: The eighths of a chosen 6/8 are looked for
When the musician chooses 6/8 or 12/8 for a recording without drums, the draft SHALL look for the eighths on the heard notes at the tracked tempo and at one and a half, two and three times it, up to 300 a minute, and SHALL take those at which the song sounds most like 6/8. A tempo they set SHALL say how long the eighths are; where those are faster than 300 a minute, the quarters SHALL be followed.

#### Scenario: Any usual speed
- **WHEN** the musician chooses 6/8 for a song whose eighths go at 110, 150, 200 or 260 a minute
- **THEN** its bars hold six of those eighths and start where the song's bars do

## MODIFIED Requirements

### Requirement: Without drums the beat is followed on the heard notes
When a recording has fewer than eight drum hits and at least 24 notes, the draft SHALL follow the beat on the notes that were heard, low and long ones more than others, and not on the attacks in the sound. A tempo the musician set SHALL be followed on them as well. Beats the musician tapped SHALL be used as before. The saved analysis SHALL NOT change.

#### Scenario: A singer leads the tracker astray
- **WHEN** a song at 76 without drums, with a bass, chords and a tune that comes late, was tracked at 95
- **THEN** the score is written in 4/4 at 76

#### Scenario: The musician sets the tempo
- **WHEN** they set 75 for that song
- **THEN** its beats are followed at 76, where the notes are

#### Scenario: Somebody drums
- **WHEN** the recording has at least eight drum hits
- **THEN** the beat is found as before

#### Scenario: Older drafts are flagged
- **WHEN** a score with chords and at least 24 notes of a recording without drums was built by score-pipeline-v65 or earlier, the musician tapped no beats and chose neither 6/8 nor 12/8, and no other reason applies
- **THEN** it is marked out of date with the reason `free-bars` and stays readable
