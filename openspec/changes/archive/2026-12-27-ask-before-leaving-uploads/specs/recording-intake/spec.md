## ADDED Requirements

### Requirement: Leaving the page while files are sent
While chosen files are being sent, the browser SHALL ask before the page is left. Once all of them were sent or have failed, it SHALL NOT ask.

#### Scenario: Opening a score too early
- **WHEN** the second of three files is being sent and the musician opens another page
- **THEN** the browser asks first, and all three are added when the musician stays

#### Scenario: Leaving while scores are drafted
- **WHEN** all files were sent and the scores are being drafted
- **THEN** the page can be left without a question, and drafting goes on
