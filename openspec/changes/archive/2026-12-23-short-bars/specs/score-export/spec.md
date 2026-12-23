## ADDED Requirements

### Requirement: Short bars in every format
A bar with fewer beats SHALL be written with its own time signature, followed by the usual one, in every MusicXML part and in the notation view. MIDI SHALL carry the same time signatures and SHALL play no silence for the missing beats. A note held through a short bar SHALL be tied across it.

#### Scenario: One bar of 2/4
- **WHEN** a score in 4/4 with one bar of two beats is downloaded as MusicXML
- **THEN** each part changes to 2/4 for that bar and back to 4/4 after it, and the file is valid MusicXML 3.1

#### Scenario: Played as MIDI
- **WHEN** the same score is downloaded as MIDI
- **THEN** the bar after the short bar starts two beats after the short bar's beginning
