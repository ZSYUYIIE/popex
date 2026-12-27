## ADDED Requirements

### Requirement: The piano roll stays readable in contrast themes
When the system replaces the colours of the page, the piano roll and its legend SHALL keep their colours together with the ground they are made for.

#### Scenario: A light contrast theme
- **WHEN** a light contrast theme is active
- **THEN** chord names, notes, drum hits and bar lines can be seen, and the legend shows the colour of each line

### Requirement: Two windows on one score
When a score has been corrected in another window, a correction based on the older state SHALL NOT be saved. The window SHALL then show the latest state, and say so without asking for a step that it has already done.

#### Scenario: The second window
- **WHEN** a note is changed in one window and then another one in a second window
- **THEN** the second window shows the change of the first, says why nothing was changed, and the next try is saved
