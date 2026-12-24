## ADDED Requirements

### Requirement: A chord symbol names a bass that is not its root
Where the bass line written under a chord starts on its third, fifth or seventh and holds that note for most of its time, the symbol SHALL name it after a slash. The symbol SHALL agree with the written bass line. A bass that starts on the root, walks, or plays a note outside the chord SHALL leave the symbol as it is. Key and song sections SHALL be told by the chord without its bass.

#### Scenario: The third in the bass
- **WHEN** the chord of a bar is C and the bass holds E
- **THEN** the symbol is `C/E`, on the page and in the exports

#### Scenario: Root and fifth in turn
- **WHEN** the bass plays C, G, C, G under a C chord
- **THEN** the symbol is `C`

#### Scenario: Two chords in a bar
- **WHEN** a bar holds C and then G, and the bass moves from C to B
- **THEN** the symbols are `C` and `G/B`
