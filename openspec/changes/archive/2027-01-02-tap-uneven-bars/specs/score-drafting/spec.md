## ADDED Requirements

### Requirement: Uneven taps in a part in eighths
Where the musician tapped the beats and set a part in 7/8 or 5/8, the draft SHALL read the taps of that part in eighths, so that a tap can stand for one to four of them, and SHALL start its bars where they were tapped. Even quarters tapped through the bars SHALL stay quarters. In other parts every tap SHALL stay one beat. The saved taps SHALL NOT change.

#### Scenario: One, two, one-two-three
- **WHEN** a part in 7/8 is set and each of its bars is tapped at the first, third and fifth eighth
- **THEN** every tap on a first eighth starts a bar

#### Scenario: Even quarters
- **WHEN** the same part is tapped in even quarters
- **THEN** the bars start on a tap and halfway between two taps in turn
