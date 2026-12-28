## ADDED Requirements

### Requirement: A shorter bar is marked by ear
While something plays on the recording page, the player SHALL name the bar that sounds, and keep it when the sound is stopped. The setting for a shorter bar SHALL offer that place as the first bar where the count is wrong, or the first where it is right. Either SHALL fill in the bar before it and the side that is right, and SHALL save nothing. A number the musician types SHALL stay until then.

#### Scenario: The count comes right
- **WHEN** the musician hears the count, stops it in bar 13 and presses "The count comes right here"
- **THEN** bar 12 is filled in with the bars after it right, and "Make it shorter" has the keyboard's focus

#### Scenario: The count goes wrong
- **WHEN** the musician stops it in bar 13 and presses "The count goes wrong here"
- **THEN** bar 12 is filled in with the bars before it right

#### Scenario: Nothing heard yet
- **WHEN** nothing has been played, or the sound is in bar 1 or 2
- **THEN** the two buttons are not shown, since the first bar cannot be shorter
