## ADDED Requirements

### Requirement: One part can be heard alone or left out
When the notation shows one of several parts, it SHALL offer to play that part alone and to play the others without it, in the recording's own time. It SHALL offer this for the written notes, and for the recording only when the part was written from a separated stem. Choosing it SHALL NOT change the score, the stems or the recording.

#### Scenario: Play along without your part
- **WHEN** a separated song shows its bass part and the musician chooses the recording without the bass
- **THEN** the vocals, drums and accompaniment of the recording play and the bass stem does not

#### Scenario: Check one line by ear
- **WHEN** the musician chooses only the written notes of the bass
- **THEN** the bass notes sound at their bars of the recording and no other part does

#### Scenario: A full mix that was never separated
- **WHEN** the shown part was estimated from the full mix
- **THEN** only the choices with written notes are offered

#### Scenario: Another part
- **WHEN** the recording without the bass is chosen and the musician shows the full score
- **THEN** the whole recording is heard again
