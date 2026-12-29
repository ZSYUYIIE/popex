## ADDED Requirements

### Requirement: Table edits follow the destination bar
The table SHALL offer only starts inside the selected bar for new notes and hits. Timing controls SHALL check the destination bar before submitting a move and preserve the entered beat when it falls outside that bar.

#### Scenario: Add in a short bar
- **WHEN** a two-beat bar interrupts a song in 4/4
- **THEN** note and sixteenth-capable drum choices end at 2.75, older eighth-only drum choices end at 2.5, and the following full bar offers its full range

#### Scenario: Move to a shorter bar
- **WHEN** a musician changes the destination of a note or hit from a four-beat bar to a two-beat bar while Beat reads 3
- **THEN** Beat stays at 3 and saving is blocked locally until the musician chooses a valid beat or changes the bar back
