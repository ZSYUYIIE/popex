## ADDED Requirements

### Requirement: The library can be saved in one file
The musician SHALL be able to save every recording with its scores, corrections and songs as one ZIP file from the page, also when PopEx runs in Docker. The file SHALL hold corrections up to the last one, and SHALL say inside how to bring it back. Unpacked into an empty data folder, on this computer or another one, it SHALL open as the same library.

#### Scenario: Another computer
- **WHEN** a backup is unpacked into the empty data folder of another PopEx, and that PopEx is started
- **THEN** its recordings, scores, corrections and songs are those of the backup, and the last correction can be undone

#### Scenario: A step is working
- **WHEN** a recording is being drafted and the musician presses "Save a backup"
- **THEN** no file is saved, and the page says to do it when the work has finished

#### Scenario: Only what belongs to the library
- **WHEN** the data folder also holds a model, compiled code or a link to a file elsewhere
- **THEN** the backup holds none of them
