## MODIFIED Requirements

### Requirement: Recording details load when opened
The list of recordings SHALL fetch no scores. The page of a recording SHALL fetch its score measures and stems when it opens, and the details of the steps behind it (analysis, notes, parts and harmony) only when "Recording and steps" is opened, or while one of its steps is running. 

#### Scenario: Open the recordings page with a long song
- **WHEN** the list loads with a 4-minute song
- **THEN** none of its interpretation, harmony or score is fetched, and its line still shows its key, tempo and length

#### Scenario: Open a recording's review section
- **WHEN** the musician opens the page of a recording
- **THEN** that recording's score loads, without fetching the details of its steps or other recordings' details

#### Scenario: Look at how a draft was made
- **WHEN** the musician opens "Recording and steps"
- **THEN** that recording's analysis, notes, parts and harmony load once and appear

#### Scenario: A step is running
- **WHEN** a single step was started by hand and is running
- **THEN** "Recording and steps" opens on its own and its details load as the step finishes

### Requirement: The review comes first
The page of a recording SHALL show, below its name, facts and sections, the controls to listen and the piano roll without opening anything, then the corrections and the bars. Everything that is needed now and then SHALL follow, one line each, closed until it is asked for: the review notes, tempo and bar lines, tablature, the song it belongs to, drafting again, the recording and its steps, and deleting it. Notes that say what the musician can do SHALL come before the others.

#### Scenario: Open a recording to correct it
- **WHEN** the musician opens a recording
- **THEN** the controls to listen and the piano roll are on the first screen of a laptop, and its settings and the technical steps are closed lines below them

#### Scenario: A choice makes the score out of date
- **WHEN** the musician sets a tempo, a time signature or the bar lines
- **THEN** the same line, and the top of the page, say that the score is out of date and offer to draft it again

#### Scenario: Many review notes
- **WHEN** a draft has twelve review notes
- **THEN** their line gives their number; opened, it shows three, those that ask for a choice first, and the others on request

### Requirement: A finished recording opens with its score
Once a draft score is saved, the recording SHALL lead with what the score is: its key and how sure it is, its tempo, its time signature and its number of bars. Opening the notation SHALL be the main action, with the downloads beside it. Drafting again SHALL be reachable in one step but closed. When the score is out of date, the recording SHALL say so and why, and drafting again SHALL be the main action.

#### Scenario: The draft is ready
- **WHEN** a draft finishes
- **THEN** the card shows the key, tempo, time signature and number of bars, and the first button opens the notation

#### Scenario: The score is out of date
- **WHEN** the musician changes the tempo of a finished score
- **THEN** the card says that the score is out of date, the main button drafts it again, and the notation and downloads stay available

#### Scenario: A draft runs or fails
- **WHEN** a draft is running or has stopped at a step
- **THEN** its steps are shown without opening anything

#### Scenario: Nothing is named that was not found
- **WHEN** no scale stands out
- **THEN** the key is shown as not named

#### Scenario: The keyboard keeps its place
- **WHEN** a draft runs and the page updates itself while a button, link or closed part has the focus
- **THEN** the same control has the focus afterwards

### Requirement: What a draft holds is said in plain words
Below the bars, the review SHALL show one section, closed until it is asked for, that says how the rhythm, the chords, the key, the drums, the tablature and the ranges were written. It SHALL use a musician's words and SHALL NOT name steps of the program. It SHALL show a guess about the key of some bars only when that is at least as likely as not. Notes outside an instrument's range SHALL stay in view.

#### Scenario: Drum hits without a clear place
- **WHEN** 113 drum hits had no clear place in the rhythm
- **THEN** the section says that they stand at the nearest one, and counts of zero are left out

#### Scenario: Weak guesses about the key
- **WHEN** eight bars fit another key with a likelihood of 5%
- **THEN** that key is not shown

#### Scenario: A bass note below the bass
- **WHEN** a line has notes outside its instrument's range
- **THEN** the ranges are shown above the closed section

#### Scenario: A recording without separated stems
- **WHEN** the accompaniment comes from the full mix
- **THEN** no text says that it comes from a stem

### Requirement: The review ends with what a musician does next
Opening the notation SHALL be offered once, at the top of the recording, with one "Download" menu beside it that holds the whole score, each part, the draft without corrections and the score data. Writing the score again from saved notes SHALL stand with drafting again, with a sentence that says what it does. Building or retrying a score that is not there yet SHALL NOT be folded away.

#### Scenario: A finished review
- **WHEN** a musician has gone through a draft
- **THEN** the notation and every download are one or two presses away at the top, and nothing asks for a decision about a rebuild

#### Scenario: Rebuild with the keyboard
- **WHEN** "Write the score again" is pressed with the keyboard
- **THEN** the focus goes to the heading of the review, above the progress, and is not lost

#### Scenario: A failed score
- **WHEN** a score could not be built
- **THEN** "Retry score" is in plain sight

### Requirement: The musician says where sections start
The musician SHALL be able to move the start of a section, join a section to the one before it and start a new one at any bar, also in a song without sections. These SHALL be corrections beside the found sections that undo takes back, and changes saved together SHALL be one step. A new section SHALL keep the letter of the bars it was cut from, since nobody compared them. Instruments SHALL only be named where they were measured for most of the bars.

#### Scenario: A start that is a bar off
- **WHEN** the musician sets the first bar of "Verse" from 9 to 10 and saves
- **THEN** the section before it lasts through bar 9, the rehearsal mark stands at bar 10, and one "Undo" brings bar 9 back

#### Scenario: A short song
- **WHEN** a song of 8 bars has no sections and the musician starts "Chorus" at bar 5
- **THEN** it has two sections, and the notation, the MusicXML and the MIDI file mark them

#### Scenario: Bars counted anew
- **WHEN** the song is drafted again and its bars are numbered differently
- **THEN** a start the musician set stays at its moment in the recording

#### Scenario: Starts out of order
- **WHEN** a section would start at or before the one in front of it
- **THEN** nothing is saved and the page says why

#### Scenario: The review is closed
- **WHEN** the musician names or starts a section without opening anything but "Edit sections"
- **THEN** it is saved like any other correction
