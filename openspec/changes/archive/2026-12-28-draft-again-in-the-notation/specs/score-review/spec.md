## ADDED Requirements

### Requirement: An old score is brought up to date where it is read
When the score on the notation page is out of date, the page SHALL say so above the music, with the reason, and SHALL offer to draft the song again there. The old score SHALL stay readable and playable until the new one is shown. When the song cannot be drafted at that moment, the page SHALL say that the score is old without offering it. When drafting fails, the page SHALL say why and keep the score it shows.

#### Scenario: A setting was changed after the score was written
- **WHEN** the bar lines were moved in the review and the notation is opened before drafting again
- **THEN** the page says that something the score is made from has changed, and "Draft it again" shows the score with the moved bar lines

#### Scenario: An older PopEx wrote the score
- **WHEN** the score lacks something this version would write
- **THEN** the page says that an older PopEx wrote it and offers to draft it again

#### Scenario: The recording is busy
- **WHEN** the song is being worked on elsewhere
- **THEN** the line stands without the button
