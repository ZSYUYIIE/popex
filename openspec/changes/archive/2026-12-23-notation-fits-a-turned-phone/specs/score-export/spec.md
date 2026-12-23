## ADDED Requirements

### Requirement: Notation fits the page it is on
When the width of the page changes, the notation SHALL lay out the bars it shows for the new width, without loading the score again. Playback SHALL go on, with the playing bar marked in the new drawing.

#### Scenario: Turning the phone while playing
- **WHEN** the musician turns the phone during playback
- **THEN** the lines fill the new width, the music goes on, and the playing bar is marked and in view

#### Scenario: Only the height changes
- **WHEN** the browser's address bar appears or disappears
- **THEN** nothing is drawn again
