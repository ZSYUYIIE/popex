## ADDED Requirements

### Requirement: Drum fills can be written in triplets
The musician SHALL be able to put a drum hit on the thirds and sixths of a beat, by moving, adding, typing or copying it. The notation and the MusicXML SHALL bracket such beats as triplets or sextuplets, and two beats that share three even strokes as a quarter-note triplet; the MIDI file SHALL strike at the same places. A score whose beats already divide in three, or that was drafted before drums could stand on sixteenths, SHALL refuse with a reason. Drafts SHALL keep to eighths and sixteenths.

#### Scenario: A fill in triplets
- **WHEN** the musician chooses eighth triplets as steps and writes six snare hits from beat 1
- **THEN** beats 1 and 2 each show three snare strokes under a 3

#### Scenario: The kick goes on
- **WHEN** the hands play a triplet over a kick on the beat
- **THEN** only the hands are bracketed

#### Scenario: A song in 6/8
- **WHEN** the score is written in 6/8
- **THEN** no triplet steps are offered for its drums
