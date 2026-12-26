## MODIFIED Requirements

### Requirement: Setup guidance when separation is off
When separation is not set up, the draft of each recording SHALL offer, closed and near the message about it, what separation improves and the steps to set it up on this computer, without exposing local paths. It SHALL be left out while a draft runs and where stems exist.

#### Scenario: Supported computer
- **WHEN** a Linux or Windows x86-64 computer has no separation runtime
- **THEN** the draft shows the one-time installer command with a button that copies it, says that PopEx finds the runtime after a restart, and names the choice that separates the instruments

#### Scenario: The browser refuses to copy
- **WHEN** the command cannot be put on the clipboard
- **THEN** it is selected, and the page says to copy it with the keyboard

#### Scenario: Unsupported computer
- **WHEN** no installer profile fits the computer
- **THEN** the help says that no ready-made separation setup exists for it yet
