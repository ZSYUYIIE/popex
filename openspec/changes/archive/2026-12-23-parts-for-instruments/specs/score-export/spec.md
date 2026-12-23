## ADDED Requirements

### Requirement: Parts for transposing instruments
The musician SHALL be able to have a line of one voice written for a transposing instrument, on the notation page, in print and as MusicXML. Key signature, notes and chord symbols SHALL move together, and the file SHALL say how the instrument sounds. A line that mostly lies outside the instrument's range SHALL be moved by whole octaves, and the page SHALL say so. The saved score SHALL NOT change.

#### Scenario: A melody for alto saxophone
- **WHEN** the musician shows the melody of a song in B major for alto saxophone
- **THEN** it is written in A flat major with its chord symbols a sixth higher, and sounds as in the recording

#### Scenario: A low voice for trumpet
- **WHEN** most of a line lies below what a trumpet plays
- **THEN** it is written an octave higher and the page says that it sounds an octave higher than in the recording

#### Scenario: Print and download
- **WHEN** the musician prints or downloads the part they see
- **THEN** it is the part for the chosen instrument

#### Scenario: A part with two staves
- **WHEN** the accompaniment, a tablature part, the drums or the full score is shown
- **THEN** no instrument can be chosen
