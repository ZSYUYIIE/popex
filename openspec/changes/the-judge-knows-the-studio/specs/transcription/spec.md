## MODIFIED Requirements

### Requirement: Echoes are told from played notes
The transcription SHALL judge every note of the accompaniment, which is the accompaniment stem or, in a full mix, all that is neither melody nor lowest line: struck where it is, or probably an overtone or an echo of another note. A held note that is only heard again SHALL go on as one note. Any other echo SHALL be kept in the transcription with its evidence and marked.

#### Scenario: A drum hit during a held chord
- **WHEN** a chord is held and a drum makes its notes seem to start again
- **THEN** the chord's notes are one held note each

#### Scenario: The overtone of a bass note
- **WHEN** a loud bass note makes the octave or the twelfth above it sound
- **THEN** that note is in the transcription, marked as a probable overtone

#### Scenario: Few notes
- **WHEN** a recording has fewer notes than can be compared
- **THEN** nothing is marked

#### Scenario: Another instrument in the stem
- **WHEN** a separated accompaniment holds faint remains of the voice or the bass
- **THEN** most of their notes are marked, and nearly all notes of the accompaniment are not

#### Scenario: A band with loud drums and bass
- **WHEN** drums and bass are as loud as the chords and the tune
- **THEN** the echoes they stir up are marked as reliably as when they are far behind, and no fewer played notes are kept

#### Scenario: A song finished in a studio
- **WHEN** instruments are distorted, stand in a room and are compressed, so that echoes and overtones are nearly as loud as the notes
- **THEN** most of the played notes are kept, and most of the echoes and overtones are marked

### Requirement: A tune alone is written as one line
Where a recording without separated stems holds one voice or instrument that sounds one note at a time, its notes SHALL be written as one line, each until the next begins: as a melody, or as a bass line when it is low. No accompaniment SHALL be written. What is probably an echo or an overtone SHALL stay in the raw result, marked, and out of the score. The review SHALL say that one line was heard.

#### Scenario: A hummed tune
- **WHEN** a musician hums a tune into a phone
- **THEN** the score has one melody part and nothing beside it

#### Scenario: A bass alone
- **WHEN** a bass guitar plays alone
- **THEN** its line is written as a bass part with tablature

#### Scenario: A song with an accompaniment
- **WHEN** chords or a second voice sound under the tune
- **THEN** melody, lowest line and chords are written as before

#### Scenario: A low note and its overtone
- **WHEN** a bass plays alone and one of its notes is doubted while the overtone that sounds with it is not
- **THEN** the note is written, and not its overtone
