## ADDED Requirements

### Requirement: Versions are compared bar by bar
The comparison SHALL say for every later version which of its bars go with which of the first drafted one, what is extra or left out, and in which matched bars both write other chords, with links to these bars in each score. Bars SHALL be matched by what sounds in them, in one key where the distance is sure. Versions that do not match SHALL be named as such. No score SHALL be changed.

#### Scenario: A live version repeats a part
- **WHEN** a live version plays eight bars twice that the album has once
- **THEN** the comparison names eight bars as extra and matches the bars after them with their place in the album

#### Scenario: Another chord in the bridge
- **WHEN** both scores have a chord in a matched bar and no chord in common there
- **THEN** both chords are named with their bars, as a real difference or a mistake in one draft

#### Scenario: Another song in the same place
- **WHEN** a recording was filed under the wrong song
- **THEN** the comparison says that its bars could not be matched
