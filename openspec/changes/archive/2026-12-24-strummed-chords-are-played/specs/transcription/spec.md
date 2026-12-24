## ADDED Requirements

### Requirement: Chords struck again and again are played, not echoes
Where an accompaniment strikes the same chord repeatedly while the last one still sounds, as a strummed guitar or a hammered piano does, the notes of the strikes SHALL be judged as played as reliably as those of broken or changing chords, in a full mix and in a separated accompaniment. Notes that only sound on while drums or other instruments strike SHALL still be told apart from them.

#### Scenario: A chord struck on every eighth
- **WHEN** the accompaniment strikes one chord on every eighth for a bar
- **THEN** nearly all of its notes are in the score, each at its own strike

#### Scenario: A chord held under the drums
- **WHEN** a chord is held for a bar while the drums play eighths
- **THEN** it is written as one long chord, and what is heard again at the drum hits is marked as an echo
