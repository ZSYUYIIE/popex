## ADDED Requirements

### Requirement: Versions in different keys are compared by the place of their chords
Where two versions are in different keys and the distance is sure, the comparison SHALL say how many semitones a version is higher or lower than the first drafted one, and SHALL compare their chords by their place in the key and say so. Where the distance is not sure, it SHALL claim none and compare the chords by what sounds. Chords SHALL be shown as their own score writes them, and no score SHALL be changed.

#### Scenario: A live version two semitones lower
- **WHEN** the studio version uses C, G, Am and F and the live version Bb, F, Gm, Eb and Ab
- **THEN** the live version is "2 semitones lower", and only its Ab is a chord of this version alone

#### Scenario: The chords do not say it clearly
- **WHEN** a version has only two different chords, or its key signature is another distance away than its chords
- **THEN** no distance is said, and the chords are compared as they sound

#### Scenario: The same chord by two names
- **WHEN** one version writes F# and the other Gb
- **THEN** neither counts as a chord of one version alone
