## ADDED Requirements

### Requirement: A file names its recording
An uploaded recording SHALL be named by the title in its file, and its artist SHALL be shown with it. Without a title, or with a placeholder or unreadable text there, the file name SHALL be used. When only the file name tells which version of the song it is, the name SHALL say that too. The name of the file SHALL still be shown, and nothing SHALL be looked up online.

#### Scenario: A numbered track
- **WHEN** `03 Track 3.mp3` is added, whose title is "Quiet Harbour" and whose artist is "The Test Band"
- **THEN** the recording is called "Quiet Harbour", with the artist and the file name beside it

#### Scenario: A placeholder
- **WHEN** the title in the file is "Track 03" and the artist "Unknown Artist"
- **THEN** the recording is called after its file, and no artist is shown

#### Scenario: The file name tells the version
- **WHEN** `Yellow (Live in Osaka).mp3` is added, whose title is only "Yellow"
- **THEN** the recording is called "Yellow (Live in Osaka)"

### Requirement: The musician's name for a recording stays
A name the musician gave to a recording SHALL NOT be replaced by a later step.

#### Scenario: Renamed while the file is prepared
- **WHEN** a file was just added, and it is renamed "Midnight Train" before its audio is ready
- **THEN** it is still called "Midnight Train" when the score is drafted
