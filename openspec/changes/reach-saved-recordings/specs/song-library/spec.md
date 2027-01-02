## ADDED Requirements

### Requirement: Saved recordings stay within reach
The start page SHALL show import on first use. On return it SHALL keep the recording list near the top, with import available in one action. The latest completed score SHALL have notation and review actions even when its preview has too few notes. A demo or an older preview SHALL NOT be presented as the latest recording.

#### Scenario: A short recording
- **WHEN** the latest score contains only a few notes or only drums
- **THEN** its title, notation and review are available at the top without waiting for a piano roll

#### Scenario: Returning with recordings
- **WHEN** the musician returns with recordings and no import in progress
- **THEN** the import forms are folded and Add opens them with a keyboard or pointer

#### Scenario: Arriving at Add
- **WHEN** a musician follows a link to #add or opens import while recordings refresh
- **THEN** the forms stay open with the musician's input intact
