## ADDED Requirements

### Requirement: A forgotten tap is filled in
Where the musician tapped every beat and one or two are missing between even taps, the draft SHALL fill them in when something is struck on each missing beat, and SHALL say where. A gap in which nothing is struck SHALL stay one beat.

#### Scenario: One tap left out
- **WHEN** one of 48 even taps is missing while the music goes on
- **THEN** the draft has all 48 beats and a review note names the moment

#### Scenario: A held note
- **WHEN** the player waits for twice the usual beat and nothing is struck meanwhile
- **THEN** that is still one beat
