## ADDED Requirements

### Requirement: Recording details load when opened
The recordings page SHALL fetch each recording's full step details (analysis, stems, notes, parts, harmony and score measures) only when its review section is opened or one of its steps is running. Collapsed cards SHALL use the step summaries and the score's light detail.

#### Scenario: Open the recordings page with a long song
- **WHEN** the page loads with a 4-minute song whose details are all collapsed
- **THEN** none of its full interpretation, harmony or score measures are downloaded, and its card still shows its draft, downloads and section strip

#### Scenario: Open a recording's review section
- **WHEN** the musician opens "Review, correct and see each step" on a recording
- **THEN** that recording's step details load and its panels appear, without fetching other recordings' details

#### Scenario: A step is running
- **WHEN** a recording is being drafted
- **THEN** its review section opens on its own and its details load as each step finishes
