## ADDED Requirements

### Requirement: A groove is copied to other bars
With a drum hit chosen on the piano roll, the page SHALL offer to copy the drums of its bar, or of two or four bars from there, to a range of bars that the musician names. Each of those bars SHALL then hold the same drums on the same beats, repeated in the order of the copied bars. The copy SHALL be one step for undo and redo, and each bar of it SHALL stay with its moment in the recording when the score is drafted again.

#### Scenario: One bar for a whole verse
- **WHEN** the musician chooses a hit in bar 1 and copies one bar to bars 2 to 16
- **THEN** bars 2 to 16 hold the drums of bar 1 on the page, in the notation and in every download, and one "Undo" brings back what they held before

#### Scenario: Two bars that alternate
- **WHEN** the musician copies two bars from bar 1 to bars 3 to 7
- **THEN** bars 3, 5 and 7 hold the drums of bar 1, and bars 4 and 6 those of bar 2

#### Scenario: Hits that were heard rightly
- **WHEN** a bar already has some of the hits of the groove
- **THEN** those hits stay with their recorded time and confidence, the other hits of the bar are left out, and only the missing ones are marked as added by the musician

#### Scenario: A shorter bar
- **WHEN** the range holds a bar of two beats and the groove has four
- **THEN** that bar takes the hits of the first two beats

#### Scenario: Bars that are not there
- **WHEN** the musician names a bar after the last one
- **THEN** nothing is changed and the page says which bars the score has
