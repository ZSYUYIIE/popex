## MODIFIED Requirements

### Requirement: Every recording can be reached
The page SHALL list every saved recording, the newest first, however many there are. The newest recordings and those a step works on SHALL stand in full. Older ones, and those without a score that only wait for their turn, SHALL take one line that opens in place. When there are many, the musician SHALL be able to find one by words of its name without regard to accents and capitals.

#### Scenario: The fifty-first recording
- **WHEN** 60 recordings are saved
- **THEN** the oldest can be opened from the page

#### Scenario: Opening an older one
- **WHEN** the musician presses the name of an older recording
- **THEN** it stands in full at the same place, and can be made one line again

#### Scenario: Finding
- **WHEN** the musician types "cafe live"
- **THEN** the recordings whose name, file or channel has both words are listed, among them "Café del Mar (Live)", also those beyond the lines shown before

#### Scenario: From the library
- **WHEN** the musician follows a link of the library to an older recording
- **THEN** that recording opens, also when a search was hiding it

#### Scenario: Ten songs in line
- **WHEN** ten files were added and the first is drafted
- **THEN** that one stands in full, and each of those that wait takes one line that says so
