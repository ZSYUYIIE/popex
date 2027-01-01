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
- **WHEN** a score has five sharps and its home note is uncertain
- **THEN** the line of the recording and its page both say "5 sharps"

### Requirement: A bar in the notation leads to its correction
The notation page SHALL offer to correct the bar that plays, stands paused or is chosen. This SHALL open the review of the same recording at that bar, mark the bar in the piano roll in a way that does not rest on colour alone, and give the piano roll the focus. Without a chosen bar the first bar shown SHALL be meant.

#### Scenario: A wrong note is heard
- **WHEN** the musician hears a wrong note in bar 23 of the notation and chooses to correct it
- **THEN** the review of this recording opens with the bars around bar 23, and bar 23 is marked in the piano roll

#### Scenario: An older recording
- **WHEN** the recording is not among the newest
- **THEN** it is opened all the same

#### Scenario: The recording is gone
- **WHEN** the link names a recording or a bar that no longer exists
- **THEN** the page says so and leads to the list

### Requirement: Recording details load when opened
The list of recordings SHALL fetch no scores. The page of a recording SHALL fetch its score measures and stems only when its review section is open, and the details of the steps behind it (analysis, notes, parts and harmony) only when the section about how the draft was made is opened, or while one of its steps is running. 

#### Scenario: Open the recordings page with a long song
- **WHEN** the list loads with a 4-minute song
- **THEN** none of its interpretation, harmony or score is fetched, and its line still shows its key, tempo and length

#### Scenario: Open a recording's review section
- **WHEN** the musician opens "Review and correct" on a recording
- **THEN** that recording's score loads, without fetching the details of its steps or other recordings' details

#### Scenario: Look at how a draft was made
- **WHEN** the musician opens "How this draft was made"
- **THEN** that recording's analysis, notes, parts and harmony load once and appear

#### Scenario: A step is running
- **WHEN** a single step was started by hand and is running
- **THEN** both sections open on their own and the details load as the step finishes
