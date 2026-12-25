## MODIFIED Requirements

### Requirement: The key is only named when it is clear
Every place that shows the key of a score SHALL name a key only when its home note is at least as likely as not. Otherwise the card SHALL show the number of sharps or flats with the two usual keys it stands for, or say that no key is clear enough. Where the key signature changes, it SHALL say in which bar.

#### Scenario: Sharps are clear, the home note is not
- **WHEN** a song clearly has five sharps and its home note is uncertain
- **THEN** its card shows "5 sharps, B major or G# minor" and names no mode

#### Scenario: A song that changes key
- **WHEN** the key signature changes in bar 66
- **THEN** the card and the notation page say so

#### Scenario: Everyday keys in everyday words
- **WHEN** the clear key of a song is the major or natural minor scale, in a new score or one saved earlier
- **THEN** it is called "C major" or "A minor", while other modes keep their names, such as "D Dorian"

#### Scenario: The preview on the start page
- **WHEN** the latest score has five sharps and its home note is uncertain
- **THEN** the words beside the preview and the preview itself both say "5 sharps"

### Requirement: Controls are called what they say
Every button, link and menu with a visible label SHALL have that label, word for word, in the name that voice control and screen readers use. The name MAY add what the control acts on.

#### Scenario: Steering by voice
- **WHEN** a musician who uses voice control says "click From here" on the notation page
- **THEN** the music plays from the chosen bar on

#### Scenario: Many notes, the same buttons
- **WHEN** a screen reader reaches the button "Higher" under the piano roll
- **THEN** its name begins with "Higher" and says which note it raises

#### Scenario: Opening a section
- **WHEN** a section link shows "Verse B · 5-20"
- **THEN** its name begins with these words and goes on with its length and where it starts
