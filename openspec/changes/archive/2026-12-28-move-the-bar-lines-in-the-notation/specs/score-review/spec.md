## ADDED Requirements

### Requirement: The bar lines are moved where the count is heard
After the count was played on the notation page, the page SHALL ask what the musician counts where the higher click falls and offer the beats of the bar. Beat 1 SHALL settle the question. Another beat SHALL move the bar lines, draft the score again and show it, with the question still open. The question SHALL stay in view while the music plays and SHALL say what is being done. When drafting fails, the page SHALL say why and keep the score it shows.

#### Scenario: The bars start on beat 3
- **WHEN** the musician hears the count and presses 3
- **THEN** every bar line moves on to the next 1, the chords are heard again on the new bars, and the page shows the new score and offers to hear the count again

#### Scenario: 12/8
- **WHEN** the score is in 12/8
- **THEN** the beats on offer are 1, 4, 7 and 10

#### Scenario: Another step is running
- **WHEN** the song cannot be drafted now
- **THEN** the page says so beside the question, and the music on it is unchanged

## MODIFIED Requirements

### Requirement: The count is checked first where it may be wrong
Where nothing confirmed beat 1 and the tempo moves, the card of a draft and its notation page SHALL ask to check the count first, SHALL say how often the bar lines of such songs are off, and SHALL play the count with one press. The settings that mend it SHALL be beside it or one press away. It SHALL NOT ask when the musician has set something about the count, corrected something, marked a bar as checked or said that the count is right, nor on a draft that is out of date.

#### Scenario: A song whose bars may be off
- **WHEN** a draft follows a moving tempo and nothing confirmed beat 1, and the musician presses "Hear the count" on its card
- **THEN** the review opens at "How the song is counted" and the recording plays with clicks

#### Scenario: A steady song
- **WHEN** the tempo of a draft holds, or its drums and chords confirm beat 1
- **THEN** the card does not ask, and the count can be heard in the review as before

#### Scenario: The musician has heard it
- **WHEN** the musician has moved the bar lines, set the tempo, corrected a note or marked a bar as checked
- **THEN** the card no longer asks

#### Scenario: On the notation page
- **WHEN** such a draft is opened in the notation and the musician presses "Hear the count"
- **THEN** the recording plays with clicks from the first bar shown, and the page asks which beat the higher click falls on

#### Scenario: The count is right
- **WHEN** the musician has heard the count and presses "The count is right" on either page
- **THEN** neither page asks again until the song is drafted anew
