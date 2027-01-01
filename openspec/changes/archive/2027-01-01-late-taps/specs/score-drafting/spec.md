## ADDED Requirements

### Requirement: Late taps with hi-hats between the beats
When the draft looks for the common delay of tapped beats, strokes on hi-hats and cymbals SHALL count less than those on kick and snare, so that eighths on a hi-hat do not pull the taps between the beats.

#### Scenario: Wireless headphones
- **WHEN** a song has kick and snare on the beats and hi-hats between them, and every tap comes 0.18 s late
- **THEN** the beats of the draft lie on kick and snare
