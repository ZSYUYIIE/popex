## MODIFIED Requirements

### Requirement: The score can be played from the screen
The notation page SHALL offer a view with only the music and its player. In it, page turns by key, pedal or button SHALL move by whole lines of music, and the screen SHALL be kept on where the browser allows it; where it does not, the view SHALL say so. Leaving SHALL bring the page back at the same bars. The view SHALL work in browsers without a full screen or a way to keep the screen on.

#### Scenario: Turning a page
- **WHEN** two and a half lines of music fit in the window and the musician presses the right arrow or a pedal
- **THEN** the third line stands whole at the top, and the left arrow brings the first two back

#### Scenario: A line taller than the window
- **WHEN** one line of a full score is taller than the window
- **THEN** each turn shows its next part, and the next line starts at the top

#### Scenario: Turning ahead of the recording
- **WHEN** the musician turns a page while music plays
- **THEN** the page stays there and does not follow the playing bar until the next Play

#### Scenario: Leaving
- **WHEN** the musician presses Escape or "Leave" at bar 23
- **THEN** the page with its choices is back, bar 23 is still in view, and the keyboard focus is on "Full screen"

#### Scenario: A tablet without keys
- **WHEN** the musician presses the arrow to the right in the player
- **THEN** the page turns as with the right arrow key

#### Scenario: The screen cannot be kept on
- **WHEN** the browser refuses to keep the screen on
- **THEN** the view says for a few seconds that the screen may go dark and what helps, and not again until the page is opened anew
