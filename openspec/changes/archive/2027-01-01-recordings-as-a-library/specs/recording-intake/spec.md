## MODIFIED Requirements

### Requirement: Every recording can be reached
The page SHALL list every saved recording, the newest first, however many there are, each in one line: its name, whose it is and which version where that is known, and the key, tempo and length of its score, or how far its draft is. Only what the score says SHALL be shown as key and tempo. The name SHALL open the notation once there is a score. The musician SHALL be able to find one by words of its name, artist, song or version without regard to accents and capitals.

#### Scenario: The fifty-first recording
- **WHEN** 60 recordings are saved
- **THEN** the oldest can be opened from the page

#### Scenario: Opening an older one
- **WHEN** the musician presses "Edit" beside an older recording
- **THEN** the page of that recording opens

#### Scenario: From the library
- **WHEN** the musician follows a link of a song to one of its versions
- **THEN** the notation of that version opens, or its page while it has no score

#### Scenario: Finding
- **WHEN** the musician types "cafe live"
- **THEN** the recordings whose name, file, channel, song or version have both words are listed, among them "Café del Mar (Live)", also those beyond the lines shown before

#### Scenario: Ten songs in line
- **WHEN** ten files were added and the first is being drafted
- **THEN** the first line says which step it is at, and each of the others says that it waits

#### Scenario: Only a first estimate
- **WHEN** a recording is analysed but has no score
- **THEN** its line names no key and no tempo

### Requirement: Several files can be added in one go
The musician SHALL be able to choose or drop several files at once, and each SHALL become a recording of its own. Files that PopEx does not read SHALL be left out and said so. A file that cannot be added SHALL keep none of the others back and SHALL stay chosen, with the reason. If PopEx is gone, all files that were not added SHALL stay chosen.

#### Scenario: Songs for a set
- **WHEN** the musician drops ten songs and a picture on the page and presses "Add"
- **THEN** ten recordings are made and drafted one after another, and the page says that the picture was left out

#### Scenario: One of them fails
- **WHEN** the second of three files cannot be saved
- **THEN** the first and the third are added, and the second stays chosen with the reason

### Requirement: The same file is not added twice by accident
A file with the same content as that of a saved recording SHALL NOT become a second recording unless the musician asks for it once more. The page SHALL say which recording it is. A recording that could not be prepared SHALL NOT count.

#### Scenario: The folder is chosen again
- **WHEN** three files are added and two of them are here already
- **THEN** one recording is made, and the page names the two and offers to add them a second time with one more press

#### Scenario: A copy with another name
- **WHEN** a renamed copy of a saved file is added
- **THEN** the page names the recording that was made of it

#### Scenario: On purpose
- **WHEN** the musician presses "Add" once more
- **THEN** the file becomes a recording of its own

## REMOVED Requirements

### Requirement: A link to a section leads to its heading
**Reason**: The start page no longer has sections below each other. Recordings and songs are two lists, and a link opens one of them at its top.
**Migration**: `/#recordings` and `/#songs` open the two lists.
