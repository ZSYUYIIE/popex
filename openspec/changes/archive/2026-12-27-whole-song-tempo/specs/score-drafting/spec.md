## MODIFIED Requirements

### Requirement: Slow songs keep their own tempo
When the tracked beats are the eighths of a slower song, bars SHALL be built from every other tracked beat. In 4/4 with drums, the whole of drums, bass and harmony SHALL decide this together with the start of the bar. Without drums the notes SHALL decide it: where they fall in the bar, how the harmony moves and how long the bar lasts. A long song SHALL be judged in stretches. In doubt the tracked tempo SHALL stay. The score SHALL name the tempo read first.

#### Scenario: A ballad tracked in eighths
- **WHEN** a 70 beats per minute ballad with eighth hi-hats and the snare on beats 2 and 4 is tracked at 140
- **THEN** the score is written at 70 with the snare on beats 2 and 4, and a review note names 140

#### Scenario: A slow song with sixteenth hi-hats
- **WHEN** a 72 beats per minute song with hi-hats in sixteenths, a syncopated kick and the snare on beats 2 and 4 is tracked at 144
- **THEN** the score is written at 72 with the snare on beats 2 and 4

#### Scenario: A fast song in quarters
- **WHEN** a song at 140 has nothing between its beats and the snare on every second beat
- **THEN** its tempo is kept

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes was built by score-pipeline-v26 or earlier from a tracked tempo of 110 or more
- **THEN** it is marked out of date with the reason `beat-level` and stays readable

#### Scenario: A ballad without drums
- **WHEN** a song in 4/4 at 60 with a tune, a bass and chords, but no drums, is tracked at 120
- **THEN** the score is written in 4/4 at 60, and a review note names 120

#### Scenario: A ballad that is sung
- **WHEN** a song in 4/4 at 60 without drums, with a tune sung a little late over broken chords in sixteenths, is tracked at 120 and one note in five is not heard
- **THEN** the score is written in 4/4 at 60

#### Scenario: A song without drums at 120
- **WHEN** a song in 4/4 without drums at 120, with a tune in eighths and a chord struck on every beat, is tracked at 120
- **THEN** its tempo is kept

#### Scenario: Only held chords
- **WHEN** notes start on fewer than half of the tracked beats
- **THEN** its tempo is kept

#### Scenario: Older drafts without drums are flagged
- **WHEN** a score with notes and no drum hits was built by score-pipeline-v64 or earlier from a tracked tempo of 96 or more that the musician did not set, and no other reason applies
- **THEN** it is marked out of date with the reason `beat-level` and stays readable

#### Scenario: A long ballad with half a bar in it
- **WHEN** a song in 4/4 at 60 without drums, 48 bars long and with half a bar in the middle, is tracked at 120
- **THEN** the score is written at 60

#### Scenario: A beat lost in a long song with drums
- **WHEN** the tracker loses half a beat in the middle of a song with drums whose beats it follows
- **THEN** the song keeps its tempo

#### Scenario: Older drafts of long songs are flagged
- **WHEN** a score in 4/4 or 2/4 of 125 beats or more was built by score-pipeline-v71 or earlier from a tracked tempo of 96 or more that the musician did not set, and no other reason applies
- **THEN** it is marked out of date with the reason `beat-level` and stays readable
