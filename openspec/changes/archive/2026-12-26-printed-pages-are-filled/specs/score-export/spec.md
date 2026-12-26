## ADDED Requirements

### Requirement: Printed pages are filled and stay in order
Printed music SHALL use the paper within its margins, and all pages of a sheet SHALL have staves of one size. The music MAY be printed smaller, down to staves of 5 mm, where this saves clearly more of the pages than it takes from the size. A sheet of several pages SHALL name the song, what is on it and the page at the foot of each. No control of the screen SHALL be printed.

#### Scenario: One line too many
- **WHEN** a drum part would need a second page for its last line
- **THEN** it is printed slightly smaller on one page

#### Scenario: A long score
- **WHEN** smaller notes would save one page of twelve
- **THEN** the notes keep their size

#### Scenario: Loose sheets
- **WHEN** a full score takes three pages
- **THEN** each says which of the three it is

### Requirement: Printing is found from the top of the notation
The notation page SHALL lead to printing and the downloads from above the music, without a scroll through the whole score.

#### Scenario: A song of 48 bars
- **WHEN** the musician opens the notation and wants it on paper
- **THEN** one press above the music leads to the paper size, the print buttons and the downloads
