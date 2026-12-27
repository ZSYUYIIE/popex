## MODIFIED Requirements

### Requirement: No drums written where none play
A full mix, and a drums stem much quieter than the recording, SHALL get percussion events only where a drum part keeps coming back in more than one voice, and, in a recording that surely has such a part, also where one voice alone clearly keeps coming back. When none does, no percussion events SHALL be saved and the transcription SHALL say why. A drums stem at a drum kit's level SHALL keep every hit.

#### Scenario: A song without drums
- **WHEN** a recording of a strummed guitar and a voice is transcribed without stems
- **THEN** no drum part is written, and the result says that no steady drum part was heard

#### Scenario: A song without drums, separated
- **WHEN** the same recording is transcribed from stems and the guitar leaks faintly into the drums stem
- **THEN** no drum part is written, and the result says that noises in the faint drums stem were left out

#### Scenario: A quiet drummer
- **WHEN** a drums stem is faint but kick, snare and hi-hat keep coming back in it
- **THEN** its hits are saved

#### Scenario: A song that begins with a hi-hat
- **WHEN** only a hi-hat plays for the first half minute of a full mix and the whole kit after it
- **THEN** the hi-hat is written from the start

#### Scenario: Noises before the drums come in
- **WHEN** a few single noises sound like a hi-hat long before the drums begin
- **THEN** they are not written as drums
