## ADDED Requirements

### Requirement: Several files can be added in one go
The musician SHALL be able to choose or drop several files at once, and each SHALL become a recording of its own. Files that PopEx does not read SHALL be left out and said so. A file that cannot be added SHALL keep none of the others back and SHALL stay chosen, with the reason. If PopEx is gone, all files that were not added SHALL stay chosen.

#### Scenario: Songs for a set
- **WHEN** the musician drops ten songs and a picture on the page and presses "Upload and prepare"
- **THEN** ten recordings are made and drafted one after another, and the page says that the picture was left out

#### Scenario: One of them fails
- **WHEN** the second of three files cannot be saved
- **THEN** the first and the third are added, and the second stays chosen with the reason
