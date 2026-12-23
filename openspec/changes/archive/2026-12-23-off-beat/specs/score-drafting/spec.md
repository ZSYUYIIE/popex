## ADDED Requirements

### Requirement: A beat followed between the notes is moved onto them
When a recording has no usable drums and the tracked beats lie on the off-beats, the draft SHALL move its bars and beats by half a beat, but only when the music fits clearly better there. The score SHALL say that the beat was moved. A bar line the musician set SHALL decide between the two positions.

#### Scenario: A song followed on its off-beats
- **WHEN** the tracker follows a song without drums half a beat late from start to end
- **THEN** the bars start where the harmony changes and the low notes begin, and a review note says that the beat was moved

#### Scenario: A song followed on the beat
- **WHEN** the music fits the tracked beats about as well as the places between them
- **THEN** the tracked beats are kept

#### Scenario: Older drafts are flagged
- **WHEN** a score of a recording without drums was built by score-pipeline-v35 or earlier
- **THEN** it is marked out of date with the reason `free-bars` and stays readable
