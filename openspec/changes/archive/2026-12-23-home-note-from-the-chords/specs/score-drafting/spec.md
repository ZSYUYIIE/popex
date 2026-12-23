## ADDED Requirements

### Requirement: The home note follows the chords
Among the notes of the key signature, the score SHALL name the one as home that the order of the chords points to: what the song opens and closes with, where the dominant resolves, how long each chord sounds, and where the melody rests. The confidence SHALL say how often such a call is right. Modes other than major and minor SHALL need clear signs, such as a loop that opens at home and never cadences in the major key. With too few chords the notes SHALL decide.

#### Scenario: A song that stays on its dominant
- **WHEN** a song in C major opens and closes on C and spends half its time on G
- **THEN** its key is C major and not G Mixolydian

#### Scenario: A relative minor
- **WHEN** a song without sharps or flats keeps returning to A minor through E major
- **THEN** its key is A minor

#### Scenario: Older drafts are flagged
- **WHEN** a score with chord symbols was built by score-pipeline-v41 or earlier, and no older reason applies
- **THEN** it is marked out of date with the reason `home-note` and stays readable
