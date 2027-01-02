## ADDED Requirements
### Requirement: A repeated passage can get faster
While Repeat is on, the player of the notation page SHALL offer to play what repeats 5% faster each time round, from the chosen speed up to full speed and at the same pitch. The speed shown SHALL follow, and a speed chosen meanwhile SHALL be where the next round goes on from. While Repeat is off, the choice SHALL not be shown.

#### Scenario: From slow to full speed
- **WHEN** the musician repeats bars 9 to 12 at 80% with "Faster each time" on
- **THEN** they play at 80, 85, 90, 95 and 100%, and then stay at 100%

#### Scenario: Too fast
- **WHEN** the musician goes back to 70% during a round
- **THEN** the round goes on at 70% and the next one plays at 75%

#### Scenario: Nothing repeats
- **WHEN** Repeat is off
- **THEN** the player does not show the choice
