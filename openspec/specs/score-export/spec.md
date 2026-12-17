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
