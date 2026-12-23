## ADDED Requirements

### Requirement: The music plays from the bar that is pressed
A click or a tap on a bar of the notation SHALL play the chosen sound from that bar to the end of the shown bars. The player SHALL offer the same without a pointer, and the page SHALL say that a bar can be pressed. Scrolling and selecting SHALL NOT start playback, and a page whose recording cannot be played SHALL show the music without this.

#### Scenario: From the middle of a song
- **WHEN** the musician clicks bar 23 while bar 5 plays
- **THEN** the sound goes on from bar 23 at once

#### Scenario: Repeating
- **WHEN** "Repeat shown bars" is on and playback started in the middle
- **THEN** it goes back to the first shown bar at the end

#### Scenario: Keyboard
- **WHEN** a bar is chosen in the player and "From here" is pressed
- **THEN** the sound starts at that bar and does not stop at its end

#### Scenario: A turned phone
- **WHEN** the bars are laid out again for a new width
- **THEN** a tap plays the bar that now stands there
