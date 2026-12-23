## ADDED Requirements

### Requirement: One instrument playing alone is not a drum part
A piano, guitar or other struck instrument playing a piece by itself SHALL NOT be heard as drums, however loudly it plays. In a full mix, a drum hit with weak evidence SHALL be kept only as a possible one, and only within a steady drum part.

#### Scenario: A loud piano piece
- **WHEN** a piano sonata with loud low octaves and short chords is transcribed from the full mix
- **THEN** no percussion events are written, and the bars are found from the notes

#### Scenario: Quiet drums in a band
- **WHEN** drums play softly under a full band
- **THEN** their hits are written with a low confidence where a steady drum part shows

#### Scenario: Older drafts are flagged
- **WHEN** a score with drum hits was built from `stem-notes-onset-v9` or earlier
- **THEN** it is marked out of date with the reason `struck-notes`, stays readable, and drafting again hears the drums anew
