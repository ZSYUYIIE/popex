## ADDED Requirements

### Requirement: The music gets the room
On a laptop the notation page SHALL give the music more than half of the window's height when it opens. What stands around it SHALL keep to single lines, and controls that lose a visible word for this SHALL keep their full name for screen readers. Stopping by hand SHALL leave the bar ready to go on from.

#### Scenario: On a laptop
- **WHEN** the notation of a song with many sections opens in a window of 1280 by 800
- **THEN** its name and facts share one line, its sections one line that slides sideways, its playback controls one line, and the music has more than half of the height

#### Scenario: Stopping and going on
- **WHEN** the musician stops playback in bar 12 and presses "From here"
- **THEN** it goes on from bar 12

#### Scenario: On paper
- **WHEN** the shown bars are printed
- **THEN** the pages keep the margins of a sheet of music
