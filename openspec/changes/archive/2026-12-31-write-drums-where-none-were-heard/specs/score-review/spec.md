## MODIFIED Requirements

### Requirement: Add missing drum hits
A correction SHALL add a drum hit with a broad voice at a bar and quarter-beat position to a score that can hold drums, marked as added by the musician. Moving a hit SHALL use the same steps. Scores saved before drums could be written on sixteenths take half-beat steps.

#### Scenario: Add a missing snare
- **WHEN** the musician adds a mid drum on beat 2 of bar 3
- **THEN** the corrected drum part and its exports contain the hit, and the original view does not

#### Scenario: Add a kick on a sixteenth
- **WHEN** the musician adds a low drum on the last sixteenth of beat 1
- **THEN** the corrected drum part shows it there, also when the draft wrote the drums on eighths

#### Scenario: No drum part
- **WHEN** no drums were heard and the musician adds a drum hit
- **THEN** the corrected score, its MIDI and its MusicXML have a drum part with that hit, the page says that the musician wrote it, and "Undo" takes the part away again

#### Scenario: A score from before drum notation
- **WHEN** the saved score was drafted before scores could hold drums
- **THEN** adding a drum hit is refused with the advice to draft it again

## ADDED Requirements

### Requirement: Drums can be written where none are shown
The piano roll SHALL show a drum lane wherever hits can be added, also when no shown bar has a hit, and SHALL say what the lane is for in a score without drum hits. The keyboard SHALL write drum hits as well as the mouse does.

#### Scenario: The lane of a score without drums
- **WHEN** the musician presses the empty drum lane of a score without drums and then "Add hit"
- **THEN** the hit is written at the bar and beat that was pressed

#### Scenario: Drums with the keyboard
- **WHEN** the musician presses `D` on the piano roll of a score without drum hits, then Enter, then `N`
- **THEN** a hit is added in the bar of what was chosen, and the next one is proposed half a beat after it
