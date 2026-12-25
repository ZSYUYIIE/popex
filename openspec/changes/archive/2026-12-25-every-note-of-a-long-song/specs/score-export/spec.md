## MODIFIED Requirements

### Requirement: A song opens whole
The notation page SHALL open with all bars of a score of up to 400 bars, and SHALL play and print them all. A longer score SHALL open with its first 400 bars and SHALL say which bars of how many are shown.

#### Scenario: A song of five and a half minutes
- **WHEN** the musician opens the notation of a score of 162 bars
- **THEN** bars 1 to 162 are drawn, can be played to the end, and are printed in one go

#### Scenario: A song with more notes than the page can draw
- **WHEN** a score of 888 bars holds more notes than the page can draw at once
- **THEN** its first 400 bars are shown, and only a choice of bars that is too dense by itself is refused, with the advice to choose fewer bars or one part
