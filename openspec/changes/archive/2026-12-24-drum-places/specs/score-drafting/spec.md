## ADDED Requirements

### Requirement: Drum hits are judged by the bars of the score
What a score says about how well its drum hits fit SHALL be measured on its own bars and beats. It SHALL NOT repeat how an earlier step placed them on other beats. A saved score SHALL NOT show such a message either.

#### Scenario: The first count was wrong
- **WHEN** the recording was first counted at 118 per minute, the score follows it at 89, and most hits fall on its sixteenths
- **THEN** the review notes name only the hits that are written noticeably earlier or later than played

#### Scenario: A score saved before
- **WHEN** a saved score whose bars follow the recording holds the old message
- **THEN** it is shown without it, and is not marked out of date for it
