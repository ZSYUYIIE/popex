## ADDED Requirements

### Requirement: The message under the form ends with the work
The message that a new recording is being prepared or drafted SHALL go once that recording is neither prepared nor drafted any more. A newer message under the form SHALL stay.

#### Scenario: The draft is done
- **WHEN** the draft of an uploaded recording finishes
- **THEN** the form no longer says that it is being drafted, and the list of recordings says that the score is ready
