## MODIFIED Requirements

### Requirement: The notation page opens with the music
Opening the notation of a saved score SHALL show the music without another action: the full score with the musician's corrections, or the bars the link asked for. Choosing a part, a size, a version or a section SHALL change what is shown at once and keep the keyboard focus. The page SHALL say what the score is in a musician's words and SHALL NOT show internal identifiers. Playback controls SHALL stay in reach while the page scrolls, and nothing SHALL play until the musician asks.

#### Scenario: Opening the notation
- **WHEN** the musician opens the notation of a finished score
- **THEN** the full score is drawn, with its key, tempo, time signature, number of bars and date above it

#### Scenario: Reading one part of one section
- **WHEN** the musician chooses the bass part and then section B
- **THEN** each choice redraws the music at once, section B is marked as shown, and playback covers its bars

#### Scenario: On a phone
- **WHEN** the musician opens the notation on a phone
- **THEN** bar 1 is on the first screen; part, size, version and bars are folded into one line that names what is shown and opens to name the staves, and play, stop, speed and sound share one line at the bottom

#### Scenario: On a tablet
- **WHEN** the musician opens the notation on a tablet of 820 by 1180 pixels
- **THEN** the music starts within the upper third of the page, and part, size, version and bars are folded into one line that names what is shown

#### Scenario: A device that is turned
- **WHEN** the page is opened upright and the device is then turned so that it has room for the choices
- **THEN** the choices unfold, and they fold again when it is turned back

#### Scenario: The score cannot be loaded
- **WHEN** loading fails after music was shown
- **THEN** a message says so in plain words and the music that was shown stays
