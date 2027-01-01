## ADDED Requirements
### Requirement: A shorter bar counts for its own part
In a song whose parts have different time signatures, a bar that the musician marks as shorter SHALL change the bars of its own part only. The bars on the side the musician called right SHALL stay, and those on the other side SHALL be counted from the mark up to the next part. The other parts SHALL keep their time signature and their bar lines, and each part SHALL be able to have marks of its own.

#### Scenario: One short bar in the middle part
- **WHEN** a song goes from 4/4 to 5/4 and back, and the musician marks a bar of three beats in the middle part
- **THEN** the next draft still has 4/4, 5/4 and 4/4, with one bar of three beats and the bars after it counted from its end

#### Scenario: Two parts that start late
- **WHEN** two parts start two beats late and the musician marks a shorter bar at the start of each
- **THEN** the bar lines of both parts are right

## MODIFIED Requirements
### Requirement: Parts keep their own time signature
Where a song with drums clearly has parts of at least four bars with three, four, five or seven beats, each part SHALL get bars of its own length, the score SHALL print the time signature at each change, and a review note SHALL name the bars. A song in one time signature SHALL keep its bars. A time signature or beats that the musician set SHALL be followed instead.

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
