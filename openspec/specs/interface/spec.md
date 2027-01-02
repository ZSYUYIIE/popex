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

### Requirement: The page speaks a musician's language
Labels, hints and messages SHALL say in short, plain words what happened and what the musician can do, without the names of internal steps, files or addresses. Each step behind a draft SHALL be one line with its name, how far it is, a way to repeat it where that is possible, and its data as a download. When a step fails, the page SHALL say so, SHALL offer to try again and SHALL say when earlier results are kept.

#### Scenario: Looking at the steps
- **WHEN** the musician opens "Recording and steps" of a finished draft
- **THEN** beat and key, notes and drums, parts and rhythm, and chords are one line each, with their data as downloads

#### Scenario: A step fails
- **WHEN** listening for chords stops although there were chords before
- **THEN** the line says that it did not finish and that what was there before is kept, and offers to try again

#### Scenario: A file that could not be prepared
- **WHEN** the musician presses "Choose the file again"
- **THEN** the dialog for adding a recording opens, ready for the file

### Requirement: Long rests keep the section letters
On the notation page and in print, silent bars joined into one long rest SHALL be cut where a section starts, so that every section letter is shown. While the recording plays, a long rest SHALL be shaded as long as any of its bars plays.

#### Scenario: A section starts while the part is silent
- **WHEN** a part is silent for eight bars without chord symbols and a section starts at the fifth
- **THEN** two rests of four bars are drawn, the second with the letter of the section
