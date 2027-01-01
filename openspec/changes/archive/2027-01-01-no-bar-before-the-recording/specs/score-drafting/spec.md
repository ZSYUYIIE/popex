## ADDED Requirements

### Requirement: No bar is over before the recording starts
When a song in four is written in 6/8 and the first half of its first bar lies before the recording, the draft SHALL begin with the next bar of 6/8, so that every bar has a length and the score is built.

#### Scenario: The first bar begins early
- **WHEN** a song whose bars of four beats are written as two bars of 6/8 has its first bar line 1.5 seconds before the recording and the next 6/8 bar line at 0
- **THEN** the score is built and its first bar starts at 0
