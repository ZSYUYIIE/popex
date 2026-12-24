## ADDED Requirements

### Requirement: The review ends with what a musician does next
After the review of a saved score, opening the notation and downloading MusicXML and MIDI SHALL be offered in the same order as at the top of the recording. The score data, the draft without corrections and a rebuild SHALL be in one folded line, with a sentence that says what a rebuild does. Building or retrying a score that is not there yet SHALL NOT be folded away.

#### Scenario: A finished review
- **WHEN** a musician has gone through a draft
- **THEN** Open notation, Download MusicXML and Download MIDI are there, and nothing asks for a decision about a rebuild

#### Scenario: Rebuild with the keyboard
- **WHEN** "Rebuild score" is pressed with the keyboard
- **THEN** the focus goes to the heading of the review, above the progress, and is not lost

#### Scenario: A failed score
- **WHEN** a score could not be built
- **THEN** "Retry score" is in plain sight
