## ADDED Requirements

### Requirement: The musician can set the key signature
While editing, the musician SHALL be able to choose the key signature, from seven flats to seven sharps, from any bar on. It SHALL hold to the next change of key, SHALL apply at once to accidentals and to the names of notes and predicted chords in every view and download, and SHALL be undoable with the prediction kept.

#### Scenario: The wrong signature
- **WHEN** a score has two sharps and the musician sets three flats from bar 1
- **THEN** every part is written with three flats up to the next change of key, and the original prediction can still be downloaded

#### Scenario: A change taken back
- **WHEN** the score changes its key in bar 66 and the musician sets the key of the bars before it from bar 66
- **THEN** the score has one key signature again

#### Scenario: A change placed two bars late
- **WHEN** the musician sets the new key two bars before the change
- **THEN** the signature changes once, two bars earlier
