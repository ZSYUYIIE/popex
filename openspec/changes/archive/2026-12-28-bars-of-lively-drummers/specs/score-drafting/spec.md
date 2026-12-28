## MODIFIED Requirements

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

#### Scenario: A drummer who varies
- **WHEN** the drummer plays soft strokes, fills and no two bars alike, and the tracked beats lie on the beat or halfway between the beats
- **THEN** the bars start on beat 1

#### Scenario: Songs that measure PopEx
- **WHEN** the model that weighs the ways to count is made
- **THEN** no song that PopEx is measured with teaches it
