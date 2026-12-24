## ADDED Requirements

### Requirement: A downloaded score carries the song's name
A downloaded MusicXML or MIDI file SHALL hold the name of the song, and every downloaded file SHALL be named after it, with the part, the instrument it is written for, and "original prediction" where they apply. The name SHALL be that of the song in the library with the label of the version, or else that of the recording. The name of the file SHALL be one that Windows, macOS and Linux can store, and SHALL keep accents and other scripts for programs that can read them.

#### Scenario: Opening in a notation program
- **WHEN** "Fast One" is downloaded as MusicXML
- **THEN** the file is `Fast One.musicxml` and its work title is "Fast One"

#### Scenario: A part for an instrument
- **WHEN** the melody of a version labelled "live" of "Midnight Train" is downloaded for a trumpet
- **THEN** the file is named `Midnight Train (live) - Melody - for Trumpet in B♭.musicxml`

#### Scenario: A name that is not a file name
- **WHEN** a song is called "AC/DC: What?"
- **THEN** the file is `AC DC What.musicxml`, and the title inside keeps every sign

#### Scenario: Renamed later
- **WHEN** a recording is filed under a song after its score was drafted
- **THEN** the next download has the song's name, without drafting again
