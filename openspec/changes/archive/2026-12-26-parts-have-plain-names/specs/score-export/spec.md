## ADDED Requirements

### Requirement: Parts have plain names
Exported and shown parts SHALL be named as musicians name them, the same on the page, in MusicXML and in MIDI, without terms of the program. An accompaniment that is reduced SHALL be labelled a reduction. The MusicXML file SHALL say once, where notation programs show it, that the music is a draft to check against the recording, and each printed sheet SHALL say in its heading that it is a draft.

#### Scenario: A full score opened in a notation program
- **WHEN** a musician opens the MusicXML file of a song with a melody, a bass with tablature and drums
- **THEN** the parts are called Melody, Bass and Drum kit, and the draft note stands under the title

#### Scenario: A score drafted before
- **WHEN** a score saved with the earlier names is downloaded
- **THEN** its parts have the plain names without drafting again

#### Scenario: One part on paper
- **WHEN** the musician prints the drum part alone
- **THEN** the heading says that it is a draft
