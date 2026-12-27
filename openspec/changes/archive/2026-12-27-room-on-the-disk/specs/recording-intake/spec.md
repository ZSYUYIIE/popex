## ADDED Requirements

### Requirement: A full disk is told of before the work starts
Before a recording is taken in, prepared or drafted, the system SHALL check that what the step saves fits on the disk with room to spare for the database. If it does not fit, the step SHALL NOT start, and the message SHALL say how much room is needed and how much is free. A recording SHALL NOT stay in progress because its failure could not be saved.

#### Scenario: A long recording on a small disk
- **WHEN** a recording of 29 minutes is added and 200 MB are free
- **THEN** it is not prepared, and the message says about how much room it needs

#### Scenario: The size of the disk is not known
- **WHEN** the data folder is on a drive that does not say how much is free
- **THEN** the step starts as usual

### Requirement: Deleting works on a full disk
A recording SHALL be deletable when the disk is full. Its files SHALL make the room that the database needs.

#### Scenario: No byte is free
- **WHEN** the disk is full and the musician deletes a recording with its files
- **THEN** the recording is gone, and its room is free
