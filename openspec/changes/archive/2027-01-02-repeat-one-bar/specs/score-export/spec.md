## ADDED Requirements

### Requirement: One bar repeats
With Repeat on, playing one bar alone on the notation page SHALL go round that bar until playback is stopped or Repeat is switched off.

#### Scenario: A hard bar
- **WHEN** Repeat is on and the musician plays only bar 12
- **THEN** bar 12 starts again at its end, and the rest of the music stays on the page

#### Scenario: Repeat is switched off meanwhile
- **WHEN** Repeat is switched off while bar 12 goes round
- **THEN** playback stops at the end of the bar
