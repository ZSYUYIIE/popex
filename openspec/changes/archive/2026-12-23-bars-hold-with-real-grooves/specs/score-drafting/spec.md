## ADDED Requirements

### Requirement: Bars hold with the grooves drummers play
In 4/4 with drums, the draft SHALL weigh every way to count the tracked beats by where kicks, snares, other drums, bass notes and changes of harmony fall in the bar over the whole song, not only by a kick on 1 and 3 and a snare on 2 and 4. It SHALL call the bar start confirmed only when it is likely enough. A tempo, time signature, bar line or beats the musician set SHALL decide first.

#### Scenario: A syncopated kick
- **WHEN** the kick plays beat 1 and the "and" of 2 and 3, the hi-hat sixteenths and the snare beats 2 and 4
- **THEN** bars start on beat 1

#### Scenario: A snare off the beat
- **WHEN** the kick plays every beat and the snare falls between the beats, with one chord per bar
- **THEN** bars start where the chord changes

#### Scenario: A tempo the musician set
- **WHEN** the musician set a tempo of 144 for a song that would be counted at 72
- **THEN** the score keeps 144, and only the start of the bar is looked for

#### Scenario: Older drafts are flagged
- **WHEN** a score in 4/4 with drums was built by score-pipeline-v43 or earlier, and no older reason applies
- **THEN** it is marked out of date with the reason `groove-bars` and stays readable

## MODIFIED Requirements

### Requirement: Slow songs keep their own tempo
When the tracked beats are the eighths of a slower song, bars SHALL be built from every other tracked beat. In 4/4 with drums, the whole of drums, bass and harmony SHALL decide this together with the start of the bar. Without drums it SHALL need both that hardly anything plays between the tracked beats and that a bar takes eight of them, shown by the length of the chords. The score SHALL say which tempo was read first.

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
