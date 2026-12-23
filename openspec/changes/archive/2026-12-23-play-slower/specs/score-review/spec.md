## ADDED Requirements

### Requirement: Playback can be slowed down
The recording page and the notation view SHALL play the recording, a stem and the written notes at full, three-quarter or half speed without changing the pitch. The chosen speed SHALL hold until the musician changes it or leaves the page.

#### Scenario: A hard bar at half speed
- **WHEN** the musician chooses 50% and plays bar 12 with "Repeat" on
- **THEN** bar 12 plays twice as long, at the same pitch, and starts again each time it ends

#### Scenario: Another sound
- **WHEN** the musician changes from the recording to the written notes, or corrects a note, at half speed
- **THEN** it goes on at half speed
