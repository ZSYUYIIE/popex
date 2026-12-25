## ADDED Requirements

### Requirement: One PopEx per data folder
A server SHALL hold its data folder for as long as it runs. Another one that is started on the same folder SHALL stop before it changes anything there, and SHALL say that PopEx is running already and how to run a second one. However a server ends, the folder SHALL be free afterwards. On a drive that knows no locks, PopEx SHALL start as before.

#### Scenario: Started twice by accident
- **WHEN** PopEx is started again while it analyses a recording
- **THEN** the second one stops with that sentence, and the analysis goes on and is completed

#### Scenario: After a crash
- **WHEN** a server was killed while it worked
- **THEN** the next one starts and marks the unfinished work as interrupted

### Requirement: Compiled code is never shared between processes
The compiled code that librosa keeps SHALL be written and read by one process at a time. A folder chosen with `NUMBA_CACHE_DIR` SHALL be respected.

#### Scenario: Damaged files in the installation
- **WHEN** the compiled files beside librosa were damaged by two processes that wrote them at once
- **THEN** PopEx does not read them and drafts scores
