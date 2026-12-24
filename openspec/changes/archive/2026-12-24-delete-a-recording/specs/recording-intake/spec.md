## ADDED Requirements

### Requirement: A recording can be deleted
The musician SHALL be able to delete a recording with its files, analysis, scores and corrections. The page SHALL say beforehand what is deleted and that it cannot be undone, and SHALL need a second press. Deleting SHALL be all or nothing, SHALL NOT touch another recording, the song it was filed under or files outside PopEx's own folder, and SHALL be refused while a step works on the recording.

#### Scenario: Deleting
- **WHEN** the musician opens "Delete this recording" and presses the button that names it
- **THEN** its files and corrections are gone from the computer's PopEx folder, it is gone from the list and the library, and the song it was filed under is still there

#### Scenario: Changing one's mind
- **WHEN** the musician presses "Keep it"
- **THEN** nothing was changed

#### Scenario: A step is running
- **WHEN** a recording is being drafted or separated
- **THEN** the page does not offer to delete it, and a request is refused with 409

#### Scenario: A file is in use
- **WHEN** another program holds a file of the recording open and the system does not allow it to be moved
- **THEN** nothing is deleted, and the page says so in plain words

#### Scenario: The program stops halfway
- **WHEN** PopEx is stopped while it deletes
- **THEN** at the next start the recording is either whole or gone
