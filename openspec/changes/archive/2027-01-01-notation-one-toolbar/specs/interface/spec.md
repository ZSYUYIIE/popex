## ADDED Requirements

### Requirement: The sheet music page reads like a music stand
The notation page SHALL keep the ways to edit, to print or download and to fill the screen together beside the title, at every width. On a laptop, what stands above the music SHALL be at most three rows: the title, the choices, and the sections. The player SHALL be one line on a laptop. A switch in the player SHALL show whether it is on by more than colour.

#### Scenario: On a laptop
- **WHEN** the notation opens in a window of 1280 by 800
- **THEN** the music starts within the upper 30 percent of the window and the player takes one line at the bottom

#### Scenario: On a phone
- **WHEN** the notation opens on a phone
- **THEN** editing, printing and full screen are above the music, without a scroll

#### Scenario: Repeating the bars
- **WHEN** the musician switches Repeat on with the mouse or the keyboard
- **THEN** its button is filled and outlined, and a screen reader says that it is checked
