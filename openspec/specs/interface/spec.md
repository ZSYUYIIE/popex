# interface Specification

## Purpose

How every page of PopEx looks and is laid out: what stands out, what a page is for, and where things are found.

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

### Requirement: The start page is a list
The start page SHALL open on the musician's recordings, with their songs one press away, and with one search that looks through both. Adding a recording SHALL be one press away from everywhere on the page, and files dropped anywhere on it SHALL be taken. Theme, backup and use on another device SHALL be in one menu. The page SHALL hold no introduction beyond one sentence while there are no recordings.

#### Scenario: Coming back
- **WHEN** a musician with saved recordings opens PopEx
- **THEN** the newest recordings are at the top, without scrolling past anything else

#### Scenario: The first time
- **WHEN** there are no recordings
- **THEN** the page says so in one line and offers to add the first

#### Scenario: On a phone
- **WHEN** the page is opened on a narrow screen
- **THEN** both lists, the search and the button to add are shown, each at least 44 pixels high

### Requirement: A recording has a page of its own
Each recording SHALL have an address of its own, where it is reviewed, corrected, filed, drafted again and deleted. An address of a recording that does not exist SHALL say so and lead to the list.

#### Scenario: Keeping the place
- **WHEN** the musician reloads the page of a recording or opens its address in another tab
- **THEN** the same recording is shown

#### Scenario: Deleted meanwhile
- **WHEN** the recording is deleted in another tab
- **THEN** the page says that it is not here any more and leads to all recordings
