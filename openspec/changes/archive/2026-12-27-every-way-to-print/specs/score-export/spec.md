## ADDED Requirements

### Requirement: Every way to print gives the same pages
Printing with the keyboard or the browser's menu SHALL give the same laid-out pages as the page's own button, for the part, the bars and the paper that are chosen at that moment. If the pages cannot be laid out, the music as shown SHALL be printed within the width of the paper, below its title.

#### Scenario: Ctrl+P
- **WHEN** the musician opens the notation of an 87-bar score and presses Ctrl+P
- **THEN** the first page holds the title and the first systems, no page is empty, and no system is cut

#### Scenario: Another choice after printing
- **WHEN** the musician has printed on A4, then chooses US Letter and another part, and presses Ctrl+P
- **THEN** that part is printed on Letter pages

#### Scenario: Every part
- **WHEN** the musician presses "Print every part"
- **THEN** the sheets of all parts are printed, not only the part that is shown
