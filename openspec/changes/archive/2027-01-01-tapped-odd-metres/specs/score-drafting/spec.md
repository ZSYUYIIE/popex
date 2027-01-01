## ADDED Requirements

### Requirement: Bars of five and seven on tapped beats
Where the musician tapped the beats of a song with drums and left the time signature on automatic, the draft SHALL look for bars of five and seven beats as it does without taps. The tapped beats SHALL stay, and the first of them SHALL start a bar.

#### Scenario: A tapped song in 7/4
- **WHEN** the musician taps every beat of a song with drums that repeats every seven beats
- **THEN** the draft is in 7/4 with bars counted from the first tap
