## ADDED Requirements

### Requirement: Versions counted twice as fast are compared
Where one draft counts a song twice as fast as the other, the comparison SHALL match two of its bars with one bar of the other, in the bar numbers of each score. It SHALL say which draft counts twice as fast and where to change that. It SHALL ask for a better match than between bars of the same length, and SHALL change no score.

#### Scenario: The live version is counted twice as fast
- **WHEN** the live draft has bars half as long as the album's and the same music
- **THEN** its bars 1 to 48 are shown as bars 1 to 24 of the album, and the live draft is named as counted twice as fast

#### Scenario: Another song with bars half as long
- **WHEN** a different song has bars half as long
- **THEN** joining its bars does not make it a match
