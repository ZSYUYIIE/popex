## ADDED Requirements

### Requirement: The size of the music fits what is shown
The notation SHALL start a score of several parts in the small size and a single part in the normal size, and on a phone everything in the small size. A size the musician chooses SHALL stay on this device, for single parts and for full scores each. The size of printed sheets SHALL NOT depend on it.

#### Scenario: A full score on a tablet
- **WHEN** the musician opens the full score of a band on an upright tablet
- **THEN** most lines hold about four bars, and a page in full screen shows at least two lines

#### Scenario: From the score to a part
- **WHEN** the musician then chooses the bass part
- **THEN** it is drawn in the normal size, and the full score is small again when it is chosen again

#### Scenario: A chosen size
- **WHEN** the musician has chosen "Large" for one part and opens another song later
- **THEN** its parts are drawn large, and its full score in the size that full scores had
