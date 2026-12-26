## ADDED Requirements

### Requirement: Prints alike in every browser
Printing SHALL use as many sheets of paper as pages were laid out, in browsers built on Chromium, Firefox and WebKit, with the margins of the printer as well as with those of the page. On every sheet the title and the name of the part SHALL stand clear of each other.

#### Scenario: Every part from Safari
- **WHEN** a musician prints the four parts of a short song from a WebKit browser that keeps the printer's margins
- **THEN** four sheets come out, none of them empty, each with the title above the name of the part

#### Scenario: Other browsers keep their page
- **WHEN** the same song is printed from Firefox or a Chromium browser
- **THEN** the pages have the full height within margins of 10 mm
