## ADDED Requirements

### Requirement: Half beats at a tempo the musician gives
Where the musician gives a tempo of up to 110 beats a minute for a song without drums, the draft SHALL follow half beats and let the bars decide which of them are beats. The time signature SHALL be chosen as it was from whole beats. The score SHALL be written at the given tempo and SHALL NOT say that beats were counted twice.

#### Scenario: A slow syncopated song
- **WHEN** the musician types the real tempo of a song without drums at 76 beats a minute whose tune falls between the beats
- **THEN** the bars have whole beats at 76 a minute that lie on the beats of the song

#### Scenario: Other ways of counting
- **WHEN** the tempo is above 110, or the musician chose 5/8, 7/8, 6/8 or 12/8
- **THEN** the beats are followed as before
