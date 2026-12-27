## ADDED Requirements

### Requirement: A version reads the same everywhere
The tempo of a version SHALL be the same whole number on its card, in the library, in the comparison and in its score, and so SHALL be the number of its drum hits. The kind of a version SHALL be left out where its label already says it. A song SHALL offer to compare versions only from two versions on.

#### Scenario: A tempo just below a half
- **WHEN** a score is written at 62.48 beats per minute
- **THEN** the card, the library, the comparison and the printed score all say 62

#### Scenario: A tempo kept by an earlier version of the app
- **WHEN** the app starts with a tempo kept as 62.5 for a score at 62.48
- **THEN** the library says 62, and the recording does not count as changed

#### Scenario: Drum hits on one place
- **WHEN** a score writes 660 drum hits, and 51 more were heard on places it writes already
- **THEN** the comparison counts 660, as the review does

#### Scenario: A label that says the kind
- **WHEN** a live version is labelled "Live in Osaka"
- **THEN** it is listed as "Live in Osaka", and a live version labelled "Osaka 2019" as "Osaka 2019 · Live"

#### Scenario: One version
- **WHEN** a song has one version
- **THEN** its button to compare versions cannot be pressed
