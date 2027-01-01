## ADDED Requirements
### Requirement: Written chords follow the count
A chord that a musician wrote SHALL stay over the same music when the song is drafted again with other bar lines, another tempo or time signature, also when that music is now a part of two bars or several bars long. The rest of these bars SHALL keep its chords. A key signature or a section SHALL go with its bar line when that moved by less than about half a bar. What fits no beat or no bar line SHALL be reported.

#### Scenario: Chord over a moved bar line
- **WHEN** a bar was corrected to C, the bar lines are moved one beat later and the song is drafted again
- **THEN** C stands on the last beat of one bar and on the first three beats of the next, beside the chords these bars have

#### Scenario: Chord at twice the tempo
- **WHEN** a bar was corrected to C and the song is drafted again at twice the tempo
- **THEN** both bars that the old bar has become have C

## MODIFIED Requirements
### Requirement: Corrections survive redrafting
Corrections SHALL be re-applied to the same sounded note, drum hit or moment when the score is drafted again, also when a new transcription or bar grid numbers them differently. Each stored correction SHALL keep a description of its target from the prediction it was made on. A correction whose target no longer exists SHALL be reported, and SHALL NOT be applied to another note, hit or moment.

#### Scenario: Redraft after corrections
- **WHEN** the score is drafted again after notes were corrected
- **THEN** corrections whose notes still exist are applied, and the rest are listed as not applied

#### Scenario: New transcription with other numbers
- **WHEN** a drum hit was deleted and the recording is transcribed again, so that hit has another number
- **THEN** the same hit stays deleted, and the hit that now has the old number is kept

#### Scenario: Bar lines moved
- **WHEN** a chord was corrected and a new draft has its beats half a beat later
- **THEN** the correction is listed as not applied, and no other chord changes

#### Scenario: Corrections from an earlier version
- **WHEN** PopEx starts with corrections saved before targets were described
- **THEN** each one is described from the saved score it was made on, and applies as before
