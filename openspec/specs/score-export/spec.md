# score-export Specification

## Purpose

Gives the musician the score in the formats they rehearse and work with: MusicXML, MIDI, JSON, single parts, an on-screen notation view and printable pages.

## Requirements

### Requirement: Standard downloads
Every saved score SHALL download as MusicXML 3.1, MIDI (one named track per part, drums on channel 10) and JSON, each in a corrected view and an original view.

#### Scenario: Download corrected MusicXML
- **WHEN** the musician downloads MusicXML after making corrections
- **THEN** the file contains the corrections, and the original view's file does not

### Requirement: Individual parts
Every pitched, tablature and drum part SHALL be downloadable as its own MusicXML file.

#### Scenario: Download the bass part
- **WHEN** the musician downloads the bass part
- **THEN** the file holds only that part, with its tablature staff when the part is tabbed

### Requirement: Local notation and printing
The local notation page SHALL render the saved MusicXML (full score or one part, corrected or original) for a chosen range of bars, without network access, and lay it out on A4 or US Letter pages for printing or saving as PDF.

#### Scenario: Print a range
- **WHEN** the musician renders bars 1–32 and chooses Print or save as PDF
- **THEN** the bars are laid out on pages without breaking a system across pages

### Requirement: Printed pages use the chosen paper
Printing SHALL lay out and print on the paper the musician chose (A4 or US Letter), and the first page SHALL hold the title line together with the first systems of music.

#### Scenario: Print on US Letter
- **WHEN** the musician chooses US Letter and prints a 13-bar score
- **THEN** the printout or PDF uses Letter pages and page 1 holds the title and the first systems

#### Scenario: Print on A4
- **WHEN** the musician chooses A4 and saves as PDF
- **THEN** the PDF pages are A4 and no page holds only the title

### Requirement: Rhythms read like printed music
MusicXML exports and the notation view SHALL write rests for the gaps in the main voice of each staff, a whole-bar rest for a bar with nothing written, each note's value with dots and ties, and beams by beat. Writing the rhythm SHALL NOT change when any note sounds. A rest SHALL mean that nothing is written there, not that the recording is silent.

#### Scenario: Off-beat notes in 4/4
- **WHEN** a bar holds only an eighth on the "and" of beat 1 and a quarter on beat 3
- **THEN** it reads eighth rest, eighth, quarter rest, quarter, quarter rest

#### Scenario: Eighths in 6/8
- **WHEN** a 6/8 bar holds six eighths
- **THEN** they are beamed in two groups of three

#### Scenario: A length across the middle of the bar
- **WHEN** a note in 4/4 lasts from the "and" of beat 2 to beat 4
- **THEN** it is written as an eighth tied to a quarter

#### Scenario: A rock drum bar
- **WHEN** hi-hats play eighths over a kick on beats 1 and 3 and a snare on beats 2 and 4
- **THEN** the hi-hats and snares are beamed in fours and the kicks are quarter notes

#### Scenario: An older score
- **WHEN** a score saved by an earlier version is downloaded or opened in the notation view
- **THEN** its rhythms are written this way without drafting again
