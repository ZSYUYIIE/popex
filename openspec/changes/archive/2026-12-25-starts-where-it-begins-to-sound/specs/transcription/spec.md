## MODIFIED Requirements

### Requirement: Notes start where they are struck
Every pitched note SHALL start at the moment its own pitch is struck in the audio, looked for near the start the note model reports. A note that begins softly and swells SHALL start where it begins to sound, not where it rises the most. Where no attack can be heard, the reported start SHALL stay.

#### Scenario: Late or early start
- **WHEN** the model reports a plucked bass note 80 ms late
- **THEN** the saved note starts within 25 ms of the pluck

#### Scenario: A voice that swells
- **WHEN** a sung note begins softly and reaches its full strength 120 ms later
- **THEN** the saved note starts within 25 ms of its soft beginning

#### Scenario: A held note that wavers
- **WHEN** the same pitch sounded until just before a note is heard again
- **THEN** its start does not go back into the note before

#### Scenario: Another instrument is struck
- **WHEN** another instrument plays a different pitch while a note is held
- **THEN** the held note's start does not move to it

#### Scenario: Older score
- **WHEN** a score with notes was built from `stem-notes-onset-v6` or earlier
- **THEN** the score is flagged and the musician can draft it again, with corrections kept
