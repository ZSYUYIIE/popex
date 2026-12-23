## MODIFIED Requirements

### Requirement: Recording details load when opened
The recordings page SHALL fetch a recording's score measures and stems only when its review section is opened, and the details of the steps behind it (analysis, notes, parts and harmony) only when the section about how the draft was made is opened, or while one of its steps is running. Collapsed cards SHALL use the step summaries and the score's light detail.

#### Scenario: Open the recordings page with a long song
- **WHEN** the page loads with a 4-minute song whose details are all collapsed
- **THEN** none of its full interpretation, harmony or score measures are downloaded, and its card still shows its draft, downloads and section strip

#### Scenario: Open a recording's review section
- **WHEN** the musician opens "Review and correct" on a recording
- **THEN** that recording's score loads, without fetching the details of its steps or other recordings' details

#### Scenario: Look at how a draft was made
- **WHEN** the musician opens "How this draft was made"
- **THEN** that recording's analysis, notes, parts and harmony load once and appear

#### Scenario: A step is running
- **WHEN** a single step was started by hand and is running
- **THEN** both sections open on their own and the details load as the step finishes

## ADDED Requirements

### Requirement: The review comes first
An opened recording SHALL lead with what the musician needs to check and correct the score: the piano roll, the review notes, how the song is counted, the corrections and the bars. How the draft was made SHALL follow, closed until it is asked for. Notes that say what the musician can do SHALL come before the others.

#### Scenario: Open a recording to correct it
- **WHEN** the musician opens "Review and correct"
- **THEN** the score, its settings and its corrections come first, and the technical steps are one closed line below them

#### Scenario: A choice makes the score out of date
- **WHEN** the musician sets a tempo, a time signature or the bar lines
- **THEN** the same group says that the score is out of date and offers to draft it again

#### Scenario: Many review notes
- **WHEN** a draft has twelve review notes
- **THEN** three are shown, those that ask for a choice first, and the others open on request
