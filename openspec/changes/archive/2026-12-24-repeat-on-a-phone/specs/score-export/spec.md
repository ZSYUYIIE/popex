## ADDED Requirements

### Requirement: A phone can go over a passage
On a phone the player SHALL offer to repeat the shown bars. The page SHALL follow the music there without offering a choice, until the musician scrolls. The player SHALL keep to two lines on phones at least 360 pixels wide, also in full screen.

#### Scenario: Practising a section on a phone
- **WHEN** the musician chooses a section, turns on "Repeat" and presses "Play"
- **THEN** the section goes round until "Stop" is pressed

#### Scenario: Follow was turned off on a wider window
- **WHEN** the same browser window is as narrow as a phone and "Play" is pressed
- **THEN** the page follows the music
