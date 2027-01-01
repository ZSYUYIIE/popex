# interface Specification

## Purpose

TBD - created by archiving change quiet-look. Update Purpose after archive.

## Requirements

### Requirement: The music is the loudest thing on the page
Every page SHALL use one neutral visual system with one typeface. The highlighter colour SHALL only mark a place in the music, and part colours SHALL only stand for parts. No state SHALL be told by colour alone.

#### Scenario: A note is chosen
- **WHEN** the musician chooses a note on the piano roll
- **THEN** it is highlighted and outlined, and no button or link has the highlighter colour

### Requirement: Light or dark like the system
Without a choice of the musician, every page SHALL follow the light or dark setting of the system. A choice SHALL be remembered by the browser and apply to every page before it is drawn.

#### Scenario: First visit on a light system
- **WHEN** a musician who chose nothing opens PopEx on a system set to light
- **THEN** every page is light

#### Scenario: An earlier choice
- **WHEN** dark was chosen earlier in this browser
- **THEN** every page is dark, whatever the system says
