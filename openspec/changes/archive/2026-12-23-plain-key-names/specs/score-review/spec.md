## MODIFIED Requirements

### Requirement: The key is only named when it is clear
The page SHALL name a key only when its home note is at least as likely as not. Otherwise it SHALL show the number of sharps or flats with the two usual keys it stands for, or say that no key is clear enough. Where the key signature changes, it SHALL say in which bar.

#### Scenario: Sharps are clear, the home note is not
- **WHEN** a song clearly has five sharps and its home note is uncertain
- **THEN** its card shows "5 sharps, B major or G# minor" and names no mode

#### Scenario: A song that changes key
- **WHEN** the key signature changes in bar 66
- **THEN** the card and the notation page say so

#### Scenario: Everyday keys in everyday words
- **WHEN** the clear key of a song is the major or natural minor scale, in a new score or one saved earlier
- **THEN** it is called "C major" or "A minor", while other modes keep their names, such as "D Dorian"
