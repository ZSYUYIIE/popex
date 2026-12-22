## MODIFIED Requirements

### Requirement: No drums written where none play
A full mix, and a drums stem much quieter than the recording, SHALL get percussion events only where a drum part keeps coming back in more than one voice. When none does, no percussion events SHALL be saved and the transcription SHALL say why. A drums stem at a drum kit's level SHALL keep every hit.

#### Scenario: A song without drums
- **WHEN** a recording of a strummed guitar and a voice is transcribed without stems
- **THEN** no drum part is written, and the result says that no steady drum part was heard

#### Scenario: A song without drums, separated
- **WHEN** the same recording is transcribed from stems and the guitar leaks faintly into the drums stem
- **THEN** no drum part is written, and the result says that noises in the faint drums stem were left out

#### Scenario: A quiet drummer
- **WHEN** a drums stem is faint but kick, snare and hi-hat keep coming back in it
- **THEN** its hits are saved
