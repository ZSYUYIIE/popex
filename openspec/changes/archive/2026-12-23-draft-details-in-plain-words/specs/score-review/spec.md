## ADDED Requirements

### Requirement: What a draft holds is said in plain words
Below the bars, the review SHALL show the parts with their downloads, and one section, closed until it is asked for, that says how the rhythm, the chords, the key, the drums, the tablature and the ranges were written. It SHALL use a musician's words and SHALL NOT name steps of the program. It SHALL show a guess about the key of some bars only when that is at least as likely as not. Notes outside an instrument's range SHALL stay in view.

#### Scenario: Drum hits without a clear place
- **WHEN** 113 drum hits had no clear place in the rhythm
- **THEN** the section says that they stand at the nearest one, and counts of zero are left out

#### Scenario: Weak guesses about the key
- **WHEN** eight bars fit another key with a likelihood of 5%
- **THEN** that key is not shown

#### Scenario: A bass note below the bass
- **WHEN** a line has notes outside its instrument's range
- **THEN** the ranges are shown above the closed section

#### Scenario: A recording without separated stems
- **WHEN** the accompaniment comes from the full mix
- **THEN** no text says that it comes from a stem
