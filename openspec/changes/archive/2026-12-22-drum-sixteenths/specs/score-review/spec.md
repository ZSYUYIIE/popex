## MODIFIED Requirements

### Requirement: Add missing drum hits
A correction SHALL add a drum hit with a broad voice at a bar and quarter-beat position to a score that has a drum part, marked as added by the musician. Moving a hit SHALL use the same steps. Scores saved before drums could be written on sixteenths take half-beat steps.

#### Scenario: Add a missing snare
- **WHEN** the musician adds a mid drum on beat 2 of bar 3
- **THEN** the corrected drum part and its exports contain the hit, and the original view does not

#### Scenario: Add a kick on a sixteenth
- **WHEN** the musician adds a low drum on the last sixteenth of beat 1
- **THEN** the corrected drum part shows it there, also when the draft wrote the drums on eighths

#### Scenario: No drum part
- **WHEN** the score has no drum part
- **THEN** adding a drum hit is refused with a reason
