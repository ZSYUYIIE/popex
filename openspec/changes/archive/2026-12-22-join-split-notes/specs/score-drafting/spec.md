## ADDED Requirements

### Requirement: One written note per sounded note on a line
A draft SHALL NOT write the same pitch twice at the same written start on one line. Pieces of one held note that the note model split SHALL be written as one note, and the draft SHALL say how many were joined. Raw events SHALL stay unchanged.

#### Scenario: A held bass note heard in two pieces
- **WHEN** the bass line has G1 from 1.683 s to 1.823 s and G1 again from 1.834 s, and both quantize to the same beat
- **THEN** the score writes one G1 from that beat to the later piece's written end
- **AND** the review warnings say one note heard as two pieces was written as one held note
- **AND** the bass tablature can finger it

#### Scenario: Real repeated notes stay separate
- **WHEN** the same pitch is played again on a later written beat, or on another line at the same time
- **THEN** both notes are written

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes was built by score-pipeline-v23 or earlier
- **THEN** it is marked out of date with the reason `joined-notes` and stays readable
