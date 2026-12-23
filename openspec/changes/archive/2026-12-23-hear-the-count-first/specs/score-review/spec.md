## ADDED Requirements

### Requirement: What sounds wrong leads to what mends it
The settings for how a song is counted SHALL be reached by what a musician hears. The group SHALL start with a way to hear the count over the recording, and each setting SHALL be one line that names what sounds wrong, with its controls under it when opened. A choice the musician made SHALL be written on its line, and opened lines SHALL stay open until the song is drafted again.

#### Scenario: Hearing the count
- **WHEN** a draft has its recording and the musician presses "Hear the count"
- **THEN** the recording plays with its clicks from the first bar shown to the end of the song, whatever sound was chosen for the review

#### Scenario: The clicks are twice as fast
- **WHEN** the musician opens "The clicks are too fast or too slow" and presses "Half as fast, 99"
- **THEN** the line says "You set 99" and "Draft again" stands in the same group

#### Scenario: No recording to click over
- **WHEN** the recording's file is missing
- **THEN** the lines are there and "Hear the count" is not
