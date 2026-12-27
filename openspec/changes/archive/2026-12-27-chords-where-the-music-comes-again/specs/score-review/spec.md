## ADDED Requirements

### Requirement: A chord is corrected wherever the same music comes again
After the chords of a bar are corrected, the page SHALL name the other bars where the same music is played and the old chords still stand, right where the correction was made. The musician SHALL be able to play each bar, leave some out, and write the new chords in the rest with one press. No bar SHALL change without that press. The offer SHALL go with the next correction or when the musician leaves it.

#### Scenario: A wrong chord in every chorus
- **WHEN** bars 18, 42 and 50 have the same music and all show F#m then D, and the musician corrects bar 18 to F#m then A
- **THEN** the page offers bars 42 and 50, and one press writes F#m then A in both

#### Scenario: One of them is different
- **WHEN** the musician unticks bar 50 before writing
- **THEN** only bar 42 changes

#### Scenario: Another chord is written there
- **WHEN** a bar sounds the same but shows another chord than the corrected bar did
- **THEN** it is not offered

#### Scenario: Already seen to
- **WHEN** the musician has corrected one of the bars before, or said that its chord is right
- **THEN** it is not offered

#### Scenario: Made with one press
- **WHEN** the chords were written in several bars with one press and the musician presses "Undo"
- **THEN** all of those bars show the old chords again, and "Redo" writes them all once more

#### Scenario: Corrections from before
- **WHEN** a correction log was saved before corrections could belong together
- **THEN** it is read as before, and each correction is undone by itself
