## ADDED Requirements

### Requirement: Drums of a phone recording are heard
A full mix whose drums are blurred by a phone, a room, a hall or a poor copy SHALL still get its drum part when it goes through much of the recording. The transcription SHALL then say that the drums sound far away or dull and that some hits are missing. Recordings whose drums are heard well SHALL keep the hits they have, and music without drums SHALL NOT get any this way.

#### Scenario: A memo from the rehearsal
- **WHEN** a band is recorded with a phone in the room
- **THEN** the draft has kicks, snares and hi-hats on their beats, and its bars follow them

#### Scenario: A guitar on a phone
- **WHEN** one instrument without drums is recorded with a phone
- **THEN** no drums are written

#### Scenario: A few bars that sound like drums
- **WHEN** something like a drum part is heard in a fifth of the recording only
- **THEN** no drums are written
