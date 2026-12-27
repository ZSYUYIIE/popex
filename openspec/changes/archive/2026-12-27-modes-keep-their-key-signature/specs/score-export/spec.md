## ADDED Requirements

### Requirement: The page shows the key signature of the file
The notation page and its printed sheets SHALL show the same key signature as the MusicXML file on every staff with pitches, whatever the name of the key, also after a key change and in a part written for a transposing instrument.

#### Scenario: A song in Dorian
- **WHEN** a score in F Dorian is opened or printed
- **THEN** three flats stand at the start of every line of its pitched staves

#### Scenario: From a later bar
- **WHEN** only bars 20 to 30 of that score are shown
- **THEN** the three flats stand at their start too
