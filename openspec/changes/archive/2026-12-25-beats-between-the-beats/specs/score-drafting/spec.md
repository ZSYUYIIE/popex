## ADDED Requirements

### Requirement: Beats between the tracked beats are found
In 4/4 with drums, the moments halfway between the tracked beats SHALL be tried as beats. The score SHALL stand on them only when the drums, bass and harmony fit clearly better there than on the tracked beats, whether these are counted as beats or as eighths. A review note SHALL say so.

#### Scenario: A tracker that follows the hi-hats
- **WHEN** a song has the kick on beat 1, the snare on beats 2 and 4, and the tracked beats all lie halfway between its beats
- **THEN** the bars start on beat 1 and the review notes say that the beat was first followed half a beat off

#### Scenario: Beats that are right
- **WHEN** the tracked beats are the beats, under a plain, syncopated, busy or four on the floor pattern
- **THEN** the score stands on them as before

#### Scenario: What the musician said comes first
- **WHEN** the musician tapped every beat, or set a bar line on a tracked beat
- **THEN** the score stands on the tapped or tracked beats
