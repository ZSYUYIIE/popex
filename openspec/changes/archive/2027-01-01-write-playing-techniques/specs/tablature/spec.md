## ADDED Requirements

### Requirement: Playing techniques are written by the musician
The system SHALL let a musician say how a note of a guitar or bass part is played (tapped, palm muted, muted, harmonic, vibrato, half or full bend) and how it goes on to the next note of its string (hammer-on or pull-off, slide). It SHALL keep these apart from the predictions and SHALL NOT claim to have heard them.

#### Scenario: A tapped note pulled off
- **WHEN** the musician marks a note as tapped and joined to a lower fret that follows on its string
- **THEN** the TAB shows a tap and a pull-off, and one undo takes back the last mark

#### Scenario: A palm-muted riff
- **WHEN** the musician chooses several notes and marks them as palm muted
- **THEN** all of them are marked in one step

#### Scenario: Nothing to join
- **WHEN** no other fret follows soon after on the string of a note
- **THEN** a hammer-on, pull-off or slide is refused and the score stays as it is

#### Scenario: Copied bars
- **WHEN** a bar of a fretted line is copied to other bars
- **THEN** its techniques are copied with the notes
