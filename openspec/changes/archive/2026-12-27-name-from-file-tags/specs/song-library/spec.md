## MODIFIED Requirements

### Requirement: Song, arrangement and version
Recordings SHALL be filed privately as Composition, then Arrangement, then Recording version, with a version label and kind (studio, live, acoustic, concert, cover, remix, radio edit, other). The library SHALL suggest the song from the recording's name, and the credits from that name or the artist in an uploaded file.

#### Scenario: File a live version
- **WHEN** the musician files a recording named "Song – Live at X"
- **THEN** it is suggested under the song "Song" with the kind live, and it keeps its own analysis and score

#### Scenario: The file knows the artist
- **WHEN** the musician files an uploaded recording called "Quiet Harbour", whose file names "The Test Band" as its artist
- **THEN** the form starts with the song "Quiet Harbour" and the credits "The Test Band"

#### Scenario: The channel of a video
- **WHEN** the recording came from a video link
- **THEN** the name of the channel is not suggested as the credits
