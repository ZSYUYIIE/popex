## MODIFIED Requirements

### Requirement: The musician can set the tempo
The musician SHALL be able to set the tempo of a recording, typed or tapped, in beats as they count them. Drafting again SHALL follow the beat in the recording at about that tempo for bars, rhythms and chords, keep the saved analysis unchanged, and record the choice in the score. When the recording has no steady beat near that tempo, the score SHALL say which tempo its bars follow instead and SHALL NOT claim that the choice was followed.

#### Scenario: Draft at the wrong speed
- **WHEN** a song at 100 beats per minute was drafted at 134 and the musician sets 102 and drafts again
- **THEN** the bars follow the recording at 100 and the score says the tempo was chosen

#### Scenario: Counted at half its speed
- **WHEN** a song at 197 beats per minute was drafted at 99
- **THEN** the card offers 197 and 49 as buttons beside the tempo, and one click saves the choice without typing

#### Scenario: Tapping
- **WHEN** the musician taps the beat at least four times
- **THEN** the tapped tempo is filled in and nothing changes until they save it

#### Scenario: Back to detection
- **WHEN** the musician chooses to detect the tempo again and drafts again
- **THEN** the score uses the tempo found by the analysis

#### Scenario: A tempo that does not fit
- **WHEN** the musician sets 100 for a recording whose beat is at 84 and drafts again
- **THEN** the bars follow 84, and a review note says that no steady beat was found at 100 and names 84
