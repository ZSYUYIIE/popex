## ADDED Requirements

### Requirement: A dead address leads back
A browser that opens an address with nothing behind it SHALL get a readable page that says so, names the likely reason and links to the recordings. The page SHALL NOT repeat the address. The status SHALL stay 404, and the API SHALL keep answering in JSON.

#### Scenario: A bookmarked score of a deleted recording
- **WHEN** a musician opens the notation of a recording that was deleted
- **THEN** a page says that the recording is no longer in PopEx and links to the recordings

#### Scenario: A program asks
- **WHEN** a program asks the API for a recording that does not exist
- **THEN** it gets status 404 with JSON
