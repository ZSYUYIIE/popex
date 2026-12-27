## ADDED Requirements

### Requirement: On a phone, corrections stay in reach
On a narrow, upright screen, what is chosen on the piano roll and what can be done with it SHALL stay at the lower edge of the screen while the roll is in sight. What is chosen SHALL NOT lie under it. Each choice SHALL be ended with a press.

#### Scenario: A low bass note
- **WHEN** a musician presses the lowest note of the roll on a phone
- **THEN** its name and first buttons are on the screen, and the note is seen above them

#### Scenario: The bar plays
- **WHEN** the player opens while a note is chosen
- **THEN** the note, its first buttons and the player are all seen

#### Scenario: Done
- **WHEN** the musician presses "Done"
- **THEN** nothing is chosen and the whole roll can be seen again

#### Scenario: A phone held sideways
- **WHEN** the screen is too low for the roll and the buttons
- **THEN** the buttons stand under the roll
