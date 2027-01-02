## ADDED Requirements
### Requirement: Beats lie on the sixteenth that makes likely bars
In 4/4 with drums, the beats of a whole song SHALL move by a quarter, a half or three quarters of a beat where only the moved beats make likely bars, and a note on the score SHALL say so. Swing, and beats under a bar line that the musician set, SHALL stay.

#### Scenario: Funk with many ghost notes
- **WHEN** a funk song is tracked at its tempo with every beat a sixteenth late
- **THEN** its beats move to the real ones and a note says that they were moved

#### Scenario: Dance music with a busy bass
- **WHEN** another sixteenth looks only a little likelier and its bars are not likely in themselves
- **THEN** the beats stay
