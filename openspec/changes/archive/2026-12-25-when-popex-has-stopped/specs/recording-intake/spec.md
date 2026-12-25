## ADDED Requirements

### Requirement: The page outlives a stop of PopEx
When PopEx does not answer, the page SHALL say in its header that it has stopped, that nothing saved is lost, and that the page goes on once it is started again. The recordings on the page SHALL stay. The page SHALL look for PopEx by itself and SHALL load the recordings again when it answers. A single request that fails while PopEx runs SHALL NOT count as a stop.

#### Scenario: The terminal is closed
- **WHEN** PopEx is stopped and the musician presses "Refresh"
- **THEN** the recordings stay on the page and the header says that PopEx has stopped

#### Scenario: Started again
- **WHEN** PopEx is started again
- **THEN** the page finds it within seconds, says so, and shows the recordings as they are now

#### Scenario: A cut-off upload
- **WHEN** PopEx stops during an upload
- **THEN** the page says that the upload was cut off and keeps the chosen file
