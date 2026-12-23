## ADDED Requirements

### Requirement: A repeated bass note is written as often as it is struck
In a full mix, the lowest line SHALL have a note for every time its pitch is struck again, and one note while it is held, also when a drum sounds during it. A strike SHALL only be written when it is clearly likelier than a held note.

#### Scenario: A bass that repeats one note
- **WHEN** a bass plays the root of the chord in even eighths under a singer and drums
- **THEN** the bass line has the eighths and not one long note

#### Scenario: A kick during a held bass note
- **WHEN** a bass note is held for a bar while a kick plays every beat
- **THEN** the bass line has one note

#### Scenario: Older drafts are flagged
- **WHEN** a score of a full mix was built from `stem-notes-onset-v15` or earlier, and no older reason applies
- **THEN** it is marked out of date with the reason `bass-strikes` and stays readable
