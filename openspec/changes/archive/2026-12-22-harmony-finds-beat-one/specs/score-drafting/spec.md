## ADDED Requirements

### Requirement: Beat 1 found from drums and harmony
Bars SHALL start on the beat that the kick and snare pattern and the changes of harmony in the transcribed notes support together. The score SHALL record which evidence decided it. When neither settles it, bars SHALL start on the likeliest beat and the score SHALL say that the first beat is unconfirmed.

#### Scenario: The kick plays beats 1 and 3 alike
- **WHEN** the kick plays beats 1 and 3, the snare beats 2 and 4, and the chord changes every bar
- **THEN** bars start where the chord changes

#### Scenario: No drums
- **WHEN** a recording has no drums and one chord per bar
- **THEN** bars start where the chord changes, and a review note asks to check it

#### Scenario: Two chords in every bar
- **WHEN** the kick plays beats 1 and 3 and the chord changes on both
- **THEN** bars start on one of those two beats, never on beat 2 or 4, and the score says the first beat is unconfirmed

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes was built by score-pipeline-v24 or earlier
- **THEN** it is marked out of date with the reason `bar-start` and stays readable
