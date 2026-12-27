## ADDED Requirements

### Requirement: Recordings that lie beside zero are heard like others
When the samples of a recording lie beside zero by more than a tenth of what sounds in it, PopEx SHALL centre each side in its working copy before listening. The uploaded file SHALL NOT change, and any other recording SHALL be used as it is.

#### Scenario: A sound card with an offset
- **WHEN** a song is uploaded that was recorded with a constant offset larger than the music
- **THEN** its score has the drums and notes of the same song without the offset

#### Scenario: Nothing but an offset
- **WHEN** a recording holds a constant offset and no sound
- **THEN** its card says that PopEx hears no sound in it, and no score is drafted
