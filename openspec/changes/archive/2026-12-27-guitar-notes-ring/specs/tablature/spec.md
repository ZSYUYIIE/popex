## ADDED Requirements

### Requirement: Notes keep their string while they sound
Fingering SHALL weigh the loss of a note that is cut off by a later one on its string against the way of the hand, and SHALL use another string where that is easy to reach. The same note struck again and an overlap of up to a tenth of a second SHALL NOT count.

#### Scenario: A broken chord
- **WHEN** the notes of an E flat chord are played one after another and all last to the end of the bar
- **THEN** each has a string of its own, within reach of one hand

#### Scenario: The same notes, each ending with the next
- **WHEN** none of them lasts
- **THEN** two may lie on one string, in a lower position

#### Scenario: Older scores with a guitar line
- **WHEN** a score with a guitar line was built by score-pipeline-v69 or earlier and no other reason applies
- **THEN** it is marked out of date with the reason `ringing-notes` and stays readable
