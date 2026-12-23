## MODIFIED Requirements

### Requirement: The review comes first
An opened recording SHALL lead with what the musician needs to check and correct the score, in this order: listening and the piano roll, the corrections, the bars, the review notes and how the song is counted. It SHALL NOT repeat what the card above it says. How the draft was made SHALL follow, closed until it is asked for. Notes that say what the musician can do SHALL come before the others.

#### Scenario: Open a recording to correct it
- **WHEN** the musician opens "Review and correct"
- **THEN** the controls to listen and the piano roll are on the first screen, its settings follow, and the technical steps are one closed line below them

#### Scenario: A choice makes the score out of date
- **WHEN** the musician sets a tempo, a time signature or the bar lines
- **THEN** the same group says that the score is out of date and offers to draft it again

#### Scenario: Many review notes
- **WHEN** a draft has twelve review notes
- **THEN** three are shown, those that ask for a choice first, and the others open on request
