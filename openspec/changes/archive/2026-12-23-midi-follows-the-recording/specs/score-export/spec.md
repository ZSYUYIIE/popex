## ADDED Requirements

### Requirement: MIDI keeps time with the recording
The MIDI file SHALL change its tempo at bar lines where the recording does, so that every bar line lies within 0.02 seconds of the recording's. A score whose bars all fit one tempo SHALL have one. The musician SHALL be told how far apart the MIDI file and the recording start.

#### Scenario: A player who slows down
- **WHEN** the musician puts the MIDI file and the recording of a freely played piece side by side in a DAW, at the distance the page names
- **THEN** the bars stay together to the end

#### Scenario: One steady tempo
- **WHEN** the bars of the score all fit one tempo
- **THEN** the MIDI file has a single tempo, the one the score shows

#### Scenario: A recording that opens inside a bar
- **WHEN** the recording starts in the middle of bar 1
- **THEN** bar 1 of the MIDI file has all its beats at the length of those of bar 2, and the page says how far into the file the recording starts
