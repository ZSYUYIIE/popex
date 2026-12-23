## ADDED Requirements

### Requirement: The notation follows the music that plays
While the shown bars play, the notation page SHALL keep the line of music that plays in view, unless the musician switched following off. Scrolling by the musician SHALL take precedence until playback is started again. The page SHALL NOT animate the movement for people who asked for less motion. Before the first playback the page SHALL say at which bar it starts.

#### Scenario: A score longer than the window
- **WHEN** playback reaches a bar on a line of music below the window
- **THEN** the page moves so that this line is in view above the playback controls

#### Scenario: The musician looks elsewhere
- **WHEN** the musician scrolls while the music plays
- **THEN** the page stays where they scrolled to until they press Play again

#### Scenario: Switched off
- **WHEN** the musician switches following off and opens another score later in the same browser
- **THEN** the page does not follow until they switch it on
