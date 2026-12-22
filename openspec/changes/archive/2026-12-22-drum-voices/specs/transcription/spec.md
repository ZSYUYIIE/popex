## MODIFIED Requirements

### Requirement: Percussion events kept apart
Percussion hits SHALL be saved as their own events (time, strength, broad kind, confidence), never mixed into pitched notes. One event SHALL hold every drum that sounds at that moment, such as a hi-hat with a kick.

#### Scenario: Drums are heard
- **WHEN** the recording contains drum hits
- **THEN** percussion events are saved separately from pitched notes, with unresolved hits labelled as unresolved

#### Scenario: A hi-hat sounds with the kick
- **WHEN** a hi-hat plays eighth notes over a kick on beats 1 and 3 and a snare on beats 2 and 4, in a drums stem or a full mix
- **THEN** the hi-hat is saved on the beats together with the kick and the snare, and between them on its own

## ADDED Requirements

### Requirement: No drums written where none play
A full mix SHALL get percussion events only where a drum part keeps coming back in more than one voice. When none does, no percussion events SHALL be saved and the transcription SHALL say that no steady drum part was heard.

#### Scenario: A song without drums
- **WHEN** a recording of a strummed guitar and a voice is transcribed without stems
- **THEN** no drum part is written, and the result says that no steady drum part was heard

### Requirement: Drums heard anew by a newer detector
Drafting again SHALL transcribe a recording whose saved transcription came from an earlier detector, and a score with drum hits from it SHALL be marked out of date.

#### Scenario: A score from the earlier detector
- **WHEN** a score was built from `stem-notes-onset-v3` or earlier with drum hits
- **THEN** it is marked out of date with the reason `drum-voices`, stays readable, and drafting again hears the drums anew
