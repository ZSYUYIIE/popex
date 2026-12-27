## ADDED Requirements

### Requirement: Works without the internet
Once PopEx is installed, starting it, adding a file, drafting, correcting, showing the sheet and exporting it SHALL need no internet connection. The start script SHALL install only the first time and when an update needs other packages. Only adding a recording from a link, and getting optional programs or models, need the internet.

#### Scenario: On a train
- **WHEN** PopEx was started before on this computer, and there is no internet
- **THEN** the documented command starts it, and a file becomes a score

#### Scenario: An installation broke off
- **WHEN** the connection ended while packages were being installed
- **THEN** the next start installs again
