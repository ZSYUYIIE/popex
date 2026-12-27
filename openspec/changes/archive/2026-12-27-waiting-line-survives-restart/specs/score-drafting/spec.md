## ADDED Requirements

### Requirement: The waiting line survives a restart
After a restart, a saved file that was not ready yet SHALL be made ready, and a draft that only waited for its turn SHALL wait again, in the order the recordings were added. A draft that was at work when PopEx stopped SHALL NOT start by itself.

#### Scenario: Stopped with recordings in line
- **WHEN** PopEx is stopped while the first of five recordings is drafted, and started again
- **THEN** the other four are drafted one after another without being asked for, and the first one says that it was interrupted

#### Scenario: A file that was not saved whole
- **WHEN** PopEx is stopped while a file is still being uploaded
- **THEN** that recording is marked as failed and says that PopEx was stopped before it was ready
