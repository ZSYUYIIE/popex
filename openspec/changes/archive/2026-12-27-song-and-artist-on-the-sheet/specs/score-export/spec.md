## ADDED Requirements

### Requirement: The sheet names the song and who it is by
The notation page and every printed sheet SHALL call the song what its downloads are called, and SHALL say who it is by where that is known: the credits of the song in the library, or else the artist in the uploaded file. The MusicXML file SHALL hold the same as its artist. The channel of a video SHALL NOT be given as the artist, and nobody SHALL be called a composer on that ground.

#### Scenario: A song in the library
- **WHEN** a recording called "03 Track 3" is filed as version "live" of "Midnight Train" by "Night Owls", and its notation is printed
- **THEN** the page and the sheet are headed "Midnight Train (live)" and say "Night Owls"

#### Scenario: An uploaded file
- **WHEN** a recording in no song came from a file whose artist is "The Test Band"
- **THEN** its page, its printed sheets and its MusicXML file say "The Test Band"

#### Scenario: Nobody is known
- **WHEN** a recording in no song came from a video link
- **THEN** its sheet has the title alone
