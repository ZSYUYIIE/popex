## ADDED Requirements

### Requirement: A link to a section leads to its heading
A link to a section of the start page, from the page itself or from another one, SHALL end with the heading of that section in full view below the header, also when recordings arrive later. The page SHALL NOT move once the musician scrolls, and reloading or going back SHALL return to where they were.

#### Scenario: From the notation to the library
- **WHEN** the musician chooses "Library" on the notation page
- **THEN** the start page opens with the heading of the library below the header

#### Scenario: Recordings arrive late
- **WHEN** the start page is opened at a section and the list of recordings loads a second later
- **THEN** the heading of the section stays where it is

#### Scenario: Scrolled meanwhile
- **WHEN** the musician scrolls while the page still loads
- **THEN** the page does not jump back to the section
