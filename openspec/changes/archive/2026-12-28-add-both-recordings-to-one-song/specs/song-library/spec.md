## MODIFIED Requirements

### Requirement: A new version of a song is recognised by its sound
For a drafted recording in no song, PopEx SHALL say which other drafted recording is of the same song, with its song and the distance in semitones, by the notes of both drafts in any key. It SHALL say nothing when no recording is surely alike. It SHALL offer the song's title for the form, or to file both when neither is in a song, and SHALL NOT file, rename or merge anything by itself. The comparison SHALL run on this computer only.

#### Scenario: A file without a name
- **WHEN** "Track 07.wav" is drafted and "Evening Song" is in the library, two semitones higher
- **THEN** the recording says that it sounds like "Evening Song", but 2 semitones lower, and one press puts that title into the form

#### Scenario: A song the library does not have
- **WHEN** no draft is surely alike
- **THEN** no hint is given and the form keeps the guess from the name

#### Scenario: The first version is in no song either
- **WHEN** the recording that is alike is in no song yet
- **THEN** it is named, and one press adds both to the song in the form, the other with the version and label its own name suggests

#### Scenario: Only one of the two can be added
- **WHEN** the other recording cannot be filed
- **THEN** the page says which one was added and why the other was not
