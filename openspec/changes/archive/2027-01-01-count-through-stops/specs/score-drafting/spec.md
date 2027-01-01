## ADDED Requirements

### Requirement: A song that stops is counted on by its groove
When a song with drums is silent for 1.5 seconds or more, the draft SHALL count its bars after the silence so that the groove before it goes on, whatever part of a beat the silence lasts. Every note and bar line SHALL keep the time it has in the recording, and a review note SHALL name the place. Beats that the musician tapped and music without drums SHALL stay as they are.

#### Scenario: A silence that is no whole number of beats long
- **WHEN** a song stops after a whole bar for 2.63 seconds and goes on with the first beat of a bar
- **THEN** the bar lines on both sides lie where the drums play them

#### Scenario: Long notes
- **WHEN** a slow piece has a new note every four seconds
- **THEN** its beat is followed as one piece
