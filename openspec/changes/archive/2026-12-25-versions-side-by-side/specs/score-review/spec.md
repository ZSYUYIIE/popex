## MODIFIED Requirements

### Requirement: Regions can be told apart by name
Each region of the page SHALL have a name that no other region has, so that the parts of one recording can be told from those of another without seeing them. Whatever scrolls SHALL be reachable with the keyboard.

#### Scenario: Two recordings in full
- **WHEN** someone lists the regions of a page with "Fast One" and "Dandelion Promise"
- **THEN** there is a "Draft score Fast One" and a "Draft score Dandelion Promise"

#### Scenario: A long command on a phone
- **WHEN** the setup command is wider than the screen
- **THEN** it can be focused and scrolled with the arrow keys

#### Scenario: Files and setup of two recordings
- **WHEN** two recordings are open on the page
- **THEN** the saved files, the setup command, the piano roll and the bar by bar table of each are named with their recording
