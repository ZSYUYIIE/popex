## ADDED Requirements

### Requirement: The notation page sees a draft through
While a score is written again, the notation page SHALL say which step is running and SHALL wait as long as the draft runs, also when single answers fail to come. The score on the page SHALL stay usable meanwhile: parts, bars and playback. Another request to write the score SHALL wait. A draft that runs when the page opens SHALL be followed. When the page showed all bars of the old score, it SHALL show all bars of the new one.

#### Scenario: A long song on a slow computer
- **WHEN** drafting takes longer than five minutes
- **THEN** the page still names the running step, and shows the new score when it is written

#### Scenario: The page is loaded again
- **WHEN** the page is loaded again during a draft
- **THEN** it shows the old score, says that the song is being drafted again, and then shows the new score

#### Scenario: The new score has fewer bars
- **WHEN** all 92 bars were shown and the new score has 91
- **THEN** the page shows bars 1 to 91 of the new score

#### Scenario: PopEx was closed
- **WHEN** no answer comes any more
- **THEN** the page says so, and the score on it stays
