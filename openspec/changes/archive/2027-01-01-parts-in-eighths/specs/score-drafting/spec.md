## ADDED Requirements
### Requirement: A part can be in 7/8 or 5/8
Where a song with drums has a part whose bars have seven or five eighths, that part SHALL get bars of 7/8 or 5/8, not bars of twice that length. A part that only repeats after seven or five quarters SHALL keep bars of 7/4 or 5/4. The sheet, MusicXML and MIDI SHALL print the time signature at each change.

#### Scenario: A middle part in 7/8
- **WHEN** a song plays twelve bars of 4/4, sixteen of 7/8 and goes on in 4/4
- **THEN** the sheet changes to 7/8 and back at those bars, and a review note names them

#### Scenario: A middle part in 7/4
- **WHEN** the middle part repeats after seven quarters and not after half of that
- **THEN** it is written in 7/4
