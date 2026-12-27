## ADDED Requirements

### Requirement: A file without high sounds is named when no drums are heard
When no drums are heard in a file with at most 11,025 samples per second, the score SHALL say up to which pitch the file holds sound, that drums are often missed in such files, and that a better copy helps. It SHALL NOT say so about other files without drums.

#### Scenario: A band over the phone
- **WHEN** a song from a file with 8,000 samples per second is drafted and no drums are heard
- **THEN** the notes on the score say that the file holds no sounds above 4,000 hertz and to look for a better copy if somebody drums

#### Scenario: A piano recorded well
- **WHEN** a piano piece in an ordinary file is drafted
- **THEN** the notes say nothing about missing drums

## MODIFIED Requirements

### Requirement: Drums of a phone recording are heard
A full mix whose drums are blurred by a phone, a room, a hall or a poor copy SHALL still get its drum part when it goes through much of the recording. The transcription and the score SHALL then say that the drums sound far away or dull and that some hits are missing. Recordings whose drums are heard well SHALL keep the hits they have, and music without drums SHALL NOT get any this way.

#### Scenario: A memo from the rehearsal
- **WHEN** a band is recorded with a phone in the room
- **THEN** the draft has kicks, snares and hi-hats on their beats, and its bars follow them

#### Scenario: A guitar on a phone
- **WHEN** one instrument without drums is recorded with a phone
- **THEN** no drums are written

#### Scenario: A few bars that sound like drums
- **WHEN** something like a drum part is heard in a fifth of the recording only
- **THEN** no drums are written
