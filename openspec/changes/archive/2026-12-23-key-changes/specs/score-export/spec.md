## ADDED Requirements

### Requirement: Key changes in every format
A change of key signature SHALL be written at its bar in every pitched MusicXML part and in the notation view, and SHALL be a key signature event in MIDI. The lines of a tablature staff SHALL carry no key signature. Accidentals SHALL be written against the signature of their own bar.

#### Scenario: A new signature
- **WHEN** a score that changes from no sharps or flats to five flats is downloaded as MusicXML
- **THEN** each pitched part has the new signature in that bar, notes that belong to it need no accidentals, and the file is valid MusicXML 3.1
