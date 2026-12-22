## MODIFIED Requirements

### Requirement: Corrections survive redrafting
Corrections SHALL be re-applied to the same sounded note, drum hit or bar when the score is drafted again, also when a new transcription or bar grid numbers them differently. Each stored correction SHALL keep a description of its target from the prediction it was made on. A correction whose target no longer exists SHALL be reported, and SHALL NOT be applied to another note, hit or bar.

#### Scenario: Redraft after corrections
- **WHEN** the score is drafted again after notes were corrected
- **THEN** corrections whose notes still exist are applied, and the rest are listed as not applied

#### Scenario: New transcription with other numbers
- **WHEN** a drum hit was deleted and the recording is transcribed again, so that hit has another number
- **THEN** the same hit stays deleted, and the hit that now has the old number is kept

#### Scenario: Bar lines moved
- **WHEN** a chord was corrected and a new draft starts its bars half a bar later
- **THEN** the correction is listed as not applied, and no other bar's chord changes

#### Scenario: Corrections from an earlier version
- **WHEN** PopEx starts with corrections saved before targets were described
- **THEN** each one is described from the saved score it was made on, and applies as before
