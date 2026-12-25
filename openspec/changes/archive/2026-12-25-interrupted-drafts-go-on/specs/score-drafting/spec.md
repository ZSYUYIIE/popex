## ADDED Requirements

### Requirement: An interrupted draft goes on
When PopEx was stopped in the middle of a recording's first draft, the recording SHALL say so and offer one action that goes on from the last finished step. Drafting SHALL run an analysis that failed again before the other steps.

#### Scenario: Stopped while notes are detected
- **WHEN** PopEx is stopped while notes are detected and started again
- **THEN** the recording says "Draft interrupted", and "Go on drafting" finishes the score without looking for the beat and key again

#### Scenario: Stopped while the beat and key are looked for
- **WHEN** PopEx is stopped during the analysis and started again
- **THEN** "Go on drafting" runs the analysis again and then finishes the score

#### Scenario: The step fails again
- **WHEN** the analysis that is run again fails
- **THEN** drafting stops with a message that the analysis did not finish, and it can be tried again

#### Scenario: Another failure
- **WHEN** a step failed for a reason of its own
- **THEN** the recording names that step and is not called interrupted
