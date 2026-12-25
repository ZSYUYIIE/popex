## ADDED Requirements

### Requirement: The keys of the piano roll are listed beside it
Every key that works in the piano roll SHALL be listed under it, grouped by what the keys are for, in a list that is folded until the musician opens it. A score that cannot be corrected and a phone SHALL NOT show the list.

#### Scenario: Which key was it
- **WHEN** the musician opens "Keys" while correcting
- **THEN** all keys of the roll are listed with what they do, and the list stays open through the corrections that follow

#### Scenario: What to do first
- **WHEN** nothing is chosen and the draft has doubtful chords or notes
- **THEN** the buttons that lead through them are the first thing under the roll
