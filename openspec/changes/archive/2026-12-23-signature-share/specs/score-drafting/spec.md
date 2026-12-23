## ADDED Requirements

### Requirement: The key signature holds most of the notes
The score SHALL be written with the key signature whose seven notes hold most of the heard notes when it is clearly likelier than the signature of the best-ranked mode. When another mode ranked higher, the score SHALL NOT name a mode. Music whose notes no single signature holds SHALL NOT be forced into one.

#### Scenario: A misheard mode
- **WHEN** a piece in A flat major is heard with stray notes that make G sharp minor rank first
- **THEN** it is written with four flats and no mode is named

#### Scenario: Music that keeps changing key
- **WHEN** half of a song is in C major and half in D flat major
- **THEN** no key signature is forced on it

#### Scenario: A five-note scale
- **WHEN** a song uses only A, C, D, E and G
- **THEN** its usual reading is kept, since several signatures hold those notes alike

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes was built by score-pipeline-v33 or earlier
- **THEN** it is marked out of date with the reason `signature-share` and stays readable
