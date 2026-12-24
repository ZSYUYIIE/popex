## ADDED Requirements

### Requirement: Notes are compared by ear while correcting
On the piano roll of a score that can be corrected, a note SHALL sound at its written pitch when it is chosen, when its pitch changes and when a missing one is proposed. It SHALL NOT sound over music that plays, and the musician SHALL be able to switch it off for this browser. Corrections SHALL work the same where the browser cannot make a sound.

#### Scenario: Finding the right pitch
- **WHEN** the musician presses the up arrow three times on a chosen note
- **THEN** each new pitch sounds, and each ends the one before it

#### Scenario: Comparing with the recording
- **WHEN** a note is chosen and the musician presses Space
- **THEN** its bar plays with the sound chosen for the review, and Space stops it

#### Scenario: Switched off
- **WHEN** "Notes sound" is switched off and the page is opened again later
- **THEN** notes stay silent until it is switched on
