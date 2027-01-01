## ADDED Requirements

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
