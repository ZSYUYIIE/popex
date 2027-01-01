## ADDED Requirements
### Requirement: Tapped beats keep the parts
In a song with drums whose every beat the musician tapped, parts with different time signatures SHALL be found as they are without taps. The first tap SHALL start a bar. A song in one time signature SHALL keep its bars, and a time signature that the musician chose SHALL hold for the whole song.

#### Scenario: A tapped song with a middle part in five
- **WHEN** the musician taps every beat of a song that plays twelve bars of 4/4, sixteen of 5/4 and goes on in 4/4
- **THEN** the sheet changes to 5/4 and back at those bars, and the first tap is beat 1 of a bar

## MODIFIED Requirements
### Requirement: Parts keep their own time signature
Where a song with drums clearly has parts of at least four bars with three, four, five or seven beats, each part SHALL get bars of its own length, the score SHALL print the time signature at each change, and a review note SHALL name the bars. A song in one time signature SHALL keep its bars. A time signature that the musician set SHALL be followed instead.

#### Scenario: A middle part in three
- **WHEN** a song plays ten bars of 4/4, sixteen of 3/4 and goes on in 4/4
- **THEN** the sheet, MusicXML and MIDI change to 3/4 and back at those bars, and a review note names them

#### Scenario: The bar lines are moved
- **WHEN** the musician moves the bar lines of such a song and drafts again
- **THEN** a bar starts at the beat they marked, and the parts keep their time signatures

#### Scenario: A time signature is chosen
- **WHEN** the musician chooses 4/4 for such a song
- **THEN** every bar is written in 4/4

#### Scenario: One time signature
- **WHEN** a song keeps its time signature
- **THEN** it has the same bars as without this
