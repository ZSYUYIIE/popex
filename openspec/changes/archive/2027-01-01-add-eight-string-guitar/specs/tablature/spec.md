## MODIFIED Requirements

### Requirement: Instruments with more strings
The musician SHALL be able to choose a 7-string guitar, in standard tuning or with its lowest string dropped to A, an 8-string guitar, also with its lowest string dropped to E, and a 5-string or 6-string bass. Fingering, corrections and the MusicXML TAB staff SHALL use all its strings. A hint about notes without a place SHALL name such an instrument only when each string more gives at least three more low notes a place than another tuning of the strings chosen now.

#### Scenario: A seven-string guitar
- **WHEN** the musician chooses the 7-string guitar and the guitar line plays a low B
- **THEN** it is the open seventh string, and the TAB staff has seven lines

#### Scenario: A song in drop C with stray notes
- **WHEN** many notes of the guitar line are a low C and one or two lie below
- **THEN** the hint names Drop C, not a guitar with seven strings

#### Scenario: The seventh string by hand
- **WHEN** the musician moves a note to string 7 or copies a bar that uses it
- **THEN** the correction is saved and the TAB shows the note there

#### Scenario: An eight-string guitar
- **WHEN** the musician chooses the 8-string guitar and the guitar line plays a low F#
- **THEN** it is the open eighth string, and the TAB staff has eight lines
