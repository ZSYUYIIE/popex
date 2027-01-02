## ADDED Requirements

### Requirement: Late taps are judged by the bars
When the draft looks for the common delay of tapped beats, the first tap of every bar SHALL count more than the others where clearly more is struck on it. Where no beat stands out, or the bars end between two beats, all taps SHALL count alike.

#### Scenario: Wireless headphones
- **WHEN** a song at 120 with chords at the bar lines and eighths between the beats is tapped 0.2 s late
- **THEN** the beats lie on the notes that were tapped, and not on the eighths beside them
