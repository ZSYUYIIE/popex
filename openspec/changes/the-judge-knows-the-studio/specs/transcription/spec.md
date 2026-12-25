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
- **THEN** the notes are judged by what is heard in such recordings, and more of the played ones are kept than by what a plain synthesizer sounds like
