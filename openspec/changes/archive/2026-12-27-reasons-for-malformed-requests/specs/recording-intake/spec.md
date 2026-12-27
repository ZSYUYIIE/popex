## ADDED Requirements

### Requirement: A malformed request gets a reason
A request that does not have the expected form SHALL be refused with a client error that names the field and the reason, whatever it holds, and never with a server error. The answer SHALL NOT repeat what was sent.

#### Scenario: A file where JSON belongs
- **WHEN** a program sends a file to an address that expects JSON
- **THEN** the answer has status 422 and says what is wrong

#### Scenario: A name with half an emoji
- **WHEN** a recording is renamed to a text that holds only the first half of an emoji
- **THEN** the name is refused with a sentence and the old one stays
