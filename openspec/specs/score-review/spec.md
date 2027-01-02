# score-review Specification

## Purpose

Lets the musician check the draft against the recording, bar by bar, and correct it without losing the original prediction.

## Requirements

### Requirement: Synchronized review
The recording page and the notation view SHALL play any bar or range of bars of the recording, once or repeated, and mark the bar that is playing. The recording page SHALL also play the separated stems. What is shown SHALL stay with the music that plays, and SHALL give way when the musician looks at other bars or corrects something.

#### Scenario: Play a bar
- **WHEN** the musician plays bar 12 from the measure table
- **THEN** the recording plays from bar 12's saved start time, and bar 12 is marked as playing

#### Scenario: Play the bars shown
- **WHEN** bars 17 to 32 are shown on the recording page and the musician presses "Play these bars"
- **THEN** the recording plays from bar 17, the piano roll moves on with it, and it stops at the end of bar 32

#### Scenario: Repeat a hard bar
- **WHEN** "Repeat" is on while bar 12 plays
- **THEN** bar 12 starts again each time it ends

#### Scenario: Play on
- **WHEN** the musician lets the recording play past the last bar shown
- **THEN** the next bars are shown, with the playing bar marked

#### Scenario: Look elsewhere
- **WHEN** the musician chooses other bars, or has a correction open, while the recording plays
- **THEN** the bars shown stay as they are

### Requirement: Corrections separate from predictions
Corrections SHALL be kept as a versioned, revision-checked log, separate from the saved prediction. Supported corrections are note pitch, note timing, deleting a note, tablature position, chord symbol, drum voice and timing, and deleting a drum hit.

#### Scenario: Correct a chord
- **WHEN** the musician saves a new chord symbol for a bar
- **THEN** the corrected view shows it, the original view and the saved prediction keep the predicted chord, and the change can be undone

#### Scenario: Stale revision
- **WHEN** a correction is sent against an older revision than the current one
- **THEN** it is refused with 409 and nothing changes

### Requirement: Corrections survive redrafting
Corrections SHALL be re-applied to the same sounded note, drum hit or moment when the score is drafted again, also when a new transcription or bar grid numbers them differently. Each stored correction SHALL keep a description of its target from the prediction it was made on. A correction whose target no longer exists SHALL be reported, and SHALL NOT be applied to another note, hit or moment.

#### Scenario: Redraft after corrections
- **WHEN** the score is drafted again after notes were corrected
- **THEN** corrections whose notes still exist are applied, and the rest are listed as not applied

#### Scenario: New transcription with other numbers
- **WHEN** a drum hit was deleted and the recording is transcribed again, so that hit has another number
- **THEN** the same hit stays deleted, and the hit that now has the old number is kept

#### Scenario: Bar lines moved
- **WHEN** a chord was corrected and a new draft has its beats half a beat later
- **THEN** the correction is listed as not applied, and no other chord changes

#### Scenario: Corrections from an earlier version
- **WHEN** PopEx starts with corrections saved before targets were described
- **THEN** each one is described from the saved score it was made on, and applies as before

### Requirement: Add missing notes
A correction SHALL add a note to a line of the score, at a bar and beat on a quarter-beat or triplet step, with a pitch and a length. The note is marked as added by the musician, has a stable identity that later corrections can target, and is fingered when its line has tablature.

#### Scenario: Add a missing bass note
- **WHEN** the musician adds E2 on beat 3 of bar 5 to the bass line, lasting one beat
- **THEN** the corrected score and its MusicXML and MIDI contain that note with a tablature position, and the original view does not

#### Scenario: Correct an added note
- **WHEN** the musician changes the pitch of a note they added, or deletes it
- **THEN** the change applies to that note, and undo restores the previous state

#### Scenario: Line or position not in the score
- **WHEN** an added note names a line that this kind of draft does not have, a bar beyond the score, or a beat that is on neither a quarter-beat nor a triplet step
- **THEN** the correction is refused with a reason and nothing changes

### Requirement: Add missing drum hits
A correction SHALL add a drum hit with a broad voice at a bar and quarter-beat position to a score that can hold drums, marked as added by the musician. Moving a hit SHALL use the same steps. Scores saved before drums could be written on sixteenths take half-beat steps.

#### Scenario: Add a missing snare
- **WHEN** the musician adds a mid drum on beat 2 of bar 3
- **THEN** the corrected drum part and its exports contain the hit, and the original view does not

#### Scenario: Add a kick on a sixteenth
- **WHEN** the musician adds a low drum on the last sixteenth of beat 1
- **THEN** the corrected drum part shows it there, also when the draft wrote the drums on eighths

#### Scenario: No drum part
- **WHEN** no drums were heard and the musician adds a drum hit
- **THEN** the corrected score, its MIDI and its MusicXML have a drum part with that hit, the page says that the musician wrote it, and "Undo" takes the part away again

#### Scenario: A score from before drum notation
- **WHEN** the saved score was drafted before scores could hold drums
- **THEN** adding a drum hit is refused with the advice to draft it again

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

### Requirement: Instrument range checks

Notes on the vocal and bass lines SHALL be checked against the usual range of the instrument the line comes from, and notes outside it SHALL be flagged for review without being changed. The vocal range is E2 to C6 and the bass range is B0 to G4. The check SHALL be derived from the score being shown, corrections included, and SHALL NOT alter saved scores or predictions.

#### Scenario: A bass harmonic is flagged with a suggested octave
- **WHEN** a bass-line note sounds at E5 between bass-line notes around E2 and A2
- **THEN** the review marks it as above the usual bass range (G4)
- **AND** it suggests E2, the in-range octave within a fifth of its neighbours, without moving the note

#### Scenario: No suggestion without nearby evidence
- **WHEN** no octave of a flagged note lies inside the range within a fifth of the median of its in-range neighbours, or it has no in-range neighbours
- **THEN** the note is flagged with no suggested octave

#### Scenario: Using the suggestion is an ordinary correction
- **WHEN** the musician, while editing, chooses "Use E2" on a flagged note
- **THEN** a pitch correction to E2 is saved and can be undone like any other correction
- **AND** the flag disappears because the corrected score is checked again

#### Scenario: Other lines are not judged
- **WHEN** a note comes from the accompaniment stem or the rest of the full mix
- **THEN** it is not range-checked, since no single instrument is known for it

### Requirement: Compact editing layout

While a musician edits a draft, the measure review SHALL keep each control beside what it changes. The review SHALL fit the page width on a desktop and on a phone, with or without editing, and SHALL remain a table for screen readers. Notes SHALL be named by the musical line they come from, not by internal source categories.

#### Scenario: Editing fits the panel
- **WHEN** the musician turns on "Edit in a table" on a 1280-pixel-wide screen
- **THEN** the measure table needs no sideways scrolling
- **AND** each bar's harmonic evidence is shown under that bar's chord input instead of in its own column

#### Scenario: On a phone
- **WHEN** the review is opened on a screen 390 pixels wide
- **THEN** each bar shows its number and chords, then its notes, then its drum hits below each other, each part with its name
- **AND** nothing is cut off and the table does not scroll sideways

#### Scenario: One row of controls per note
- **WHEN** a bar lists several notes and drum hits while editing
- **THEN** each note or hit shows its controls in one compact wrapping row, with a short "Timing" disclosure whose accessible name still names the note

#### Scenario: Notes name their line
- **WHEN** a note comes from the full mix's lowest line
- **THEN** the review describes it as on the "lowest line", not as a "Source Pitched Line"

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

### Requirement: Review notes in a musician's words
Review notes SHALL say in plain words what is uncertain about this song and what to check, with correct singular and plural and without the names of internal steps. Notes that name something to do SHALL come first, how the song is counted before other choices. Notes that describe how every draft is written SHALL be listed apart, last. The review and the notation page SHALL use the same order. No note SHALL be cut off or dropped from the page.

#### Scenario: A note about this song
- **WHEN** forty notes were moved to fit eighths
- **THEN** a note says that 40 notes are written noticeably earlier or later than played, and asks to check the rhythm by ear

#### Scenario: What is true of every draft
- **WHEN** the musician reads the review notes of any song
- **THEN** that chord symbols and tablature are suggestions stands under "True of every draft", closed until asked for

#### Scenario: A score drafted earlier
- **WHEN** a score saved with the earlier wording is opened
- **THEN** its notes are shown as saved, and those true of every draft stand apart in the same way

#### Scenario: Beat 1 may be wrong
- **WHEN** beat 1 could not be confirmed, some bass notes are too low for the tuning, and 440 notes are doubtful
- **THEN** both pages list moving the bar lines first, then the tuning that reaches the notes, and the doubtful notes after them

### Requirement: Every bar can be reviewed
The musician SHALL be able to reach every bar of a score to see, hear and correct it, whatever the length of the song. A song longer than 24 bars SHALL be shown a part at a time: by its sections when they cover the whole song, otherwise sixteen bars at a time. The piano roll and the bar table SHALL show the same bars with their real numbers, and the choice SHALL work with mouse and keyboard and stay through corrections and page updates.

#### Scenario: The last chorus
- **WHEN** a score has 100 bars and the musician chooses the last part
- **THEN** its bars are in the table and in the piano roll, and a note in bar 97 can be played, corrected and undone there

#### Scenario: Step by step
- **WHEN** the musician presses "Later" again and again from the first bars
- **THEN** every bar of the song is shown exactly once, and the keyboard focus stays on the button

#### Scenario: A named section
- **WHEN** the musician has named a section "Chorus"
- **THEN** its bars can be chosen under that name

#### Scenario: A short song
- **WHEN** a score has 24 bars or fewer
- **THEN** all of them are shown and there is nothing to choose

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

### Requirement: The musician can set the key signature
While editing, the musician SHALL be able to choose the key signature, from seven flats to seven sharps, from any bar on. It SHALL hold to the next change of key, SHALL apply at once to accidentals and to the names of notes and predicted chords in every view and download, and SHALL be undoable with the prediction kept.

#### Scenario: The wrong signature
- **WHEN** a score has two sharps and the musician sets three flats from bar 1
- **THEN** every part is written with three flats up to the next change of key, and the original prediction can still be downloaded

#### Scenario: A change taken back
- **WHEN** the score changes its key in bar 66 and the musician sets the key of the bars before it from bar 66
- **THEN** the score has one key signature again

#### Scenario: A change placed two bars late
- **WHEN** the musician sets the new key two bars before the change
- **THEN** the signature changes once, two bars earlier

### Requirement: Notes can be moved between lines
While editing, the musician SHALL be able to move a note to another line of the score with one choice, and into the melody or out of it with one press or key. The lines SHALL have the same names wherever they are named. The note SHALL keep its pitch, time and evidence. In a line with tablature it SHALL be fingered on a string that is not sounding then, or be marked as unplayable or out of reach. The move SHALL be undoable, and the note SHALL say which line it was in.

#### Scenario: A melody note among the chords
- **WHEN** a note of the tune is written in the accompaniment and the musician chooses the melody for it
- **THEN** the notation, MusicXML and MIDI show it in the melody at the same time and pitch, and undo brings it back

#### Scenario: Into the bass line
- **WHEN** a note is moved to a bass line with tablature while another bass note is held
- **THEN** it gets a string that is free, or is marked when there is none

#### Scenario: Many notes of the tune, one after the other
- **WHEN** the musician walks through the notes with the arrow keys and presses "M" on each that belongs to the tune
- **THEN** each is in the melody at once and stays chosen, and a second press takes it out again

#### Scenario: Nowhere to go
- **WHEN** the only line of a score is one voice alone, which is the melody
- **THEN** no such button is shown, and the key says that there is no other line

### Requirement: The written notes can be heard
The recording page and the notation view SHALL play the written notes and drum hits of the score as it stands, alone or beside the recording, without a download or another program. They SHALL sound in the recording's own time, so that the same bar starts at the same moment in both. Playing them SHALL NOT change the score.

#### Scenario: Find a wrong note
- **WHEN** the musician plays bar 12 and changes from the recording to the written notes
- **THEN** the written notes go on from the same moment and stop at the end of bar 12

#### Scenario: Hear a correction
- **WHEN** a note is corrected while the written notes play
- **THEN** they go on with the corrected note

#### Scenario: Compare by ear
- **WHEN** the musician chooses the recording and the written notes together
- **THEN** the recording is mostly on the left and the written notes, about as loud, mostly on the right

#### Scenario: The recording speeds up
- **WHEN** the recording's bars get shorter towards the end
- **THEN** the written notes still start each bar together with the recording

### Requirement: Playback can be slowed down
The recording page and the notation view SHALL play the recording, a stem and the written notes at full speed or slower, down to half speed in steps of a tenth, without changing the pitch. The chosen speed SHALL hold until the musician changes it or leaves the page.

#### Scenario: A hard bar at half speed
- **WHEN** the musician chooses 50% and plays bar 12 with "Repeat" on
- **THEN** bar 12 plays twice as long, at the same pitch, and starts again each time it ends

#### Scenario: Up to speed in small steps
- **WHEN** the musician raises the speed from 70% to 80% while a passage repeats
- **THEN** it goes on at 80% without starting over

#### Scenario: Another sound
- **WHEN** the musician changes from the recording to the written notes, or corrects a note, at half speed
- **THEN** it goes on at half speed

### Requirement: The bars can be counted aloud
The recording page and the notation view SHALL play the recording with a click on every beat of the score, higher on the first beat of each bar and loud enough to be heard through the music, so that the musician hears whether the bars are right.

#### Scenario: Bars that slip
- **WHEN** the bars of a score are two beats off after bar 40 and the musician plays bars 38 to 43 with the count
- **THEN** the high click falls on beat 1 of the music up to bar 40 and on beat 3 after it

#### Scenario: A shorter bar
- **WHEN** bar 12 has two beats
- **THEN** it gets one high and one low click, and the next high click starts bar 13

#### Scenario: 6/8
- **WHEN** a score is in 6/8
- **THEN** every bar gets two clicks, on its dotted quarters

#### Scenario: A recording that opens inside a bar
- **WHEN** the recording starts on beat 3 of bar 1
- **THEN** beats 3 and 4 are as long as the beats of bar 2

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

### Requirement: What sounds wrong leads to what mends it
The settings for how a song is counted SHALL be reached by what a musician hears. The group SHALL start with a way to hear the count over the recording, and each setting SHALL be one line that names what sounds wrong, with its controls under it when opened. A choice the musician made SHALL be written on its line, and opened lines SHALL stay open until the song is drafted again.

#### Scenario: Hearing the count
- **WHEN** a draft has its recording and the musician presses "Hear the count"
- **THEN** the recording plays with its clicks from the first bar shown to the end of the song, whatever sound was chosen for the review

#### Scenario: The clicks are twice as fast
- **WHEN** the musician opens "The clicks are too fast or too slow" and presses "Half as fast, 99"
- **THEN** the line says "You set 99" and "Draft again" stands in the same group

#### Scenario: No recording to click over
- **WHEN** the recording's file is missing
- **THEN** the lines are there and "Hear the count" is not

### Requirement: Notes are corrected where they are seen
In a score that can be corrected, a note of the piano roll SHALL be chosen by a press on or near it, or with the keyboard. The page SHALL say which note is chosen and offer its corrections beside the roll, each as one press that can be undone. Corrections made in quick succession SHALL all be kept, in their order. Choosing a note SHALL NOT change the score.

#### Scenario: A note an octave too low
- **WHEN** the musician presses the note in the roll and then "Octave up"
- **THEN** the note is an octave higher in the roll, the table and the notation, it stays chosen, and "Undo" takes it back

#### Scenario: With the keyboard
- **WHEN** the roll has the keyboard and the musician walks to a note with the right arrow and presses the up arrow four times quickly
- **THEN** the note is four semitones higher

#### Scenario: Past the shown bars
- **WHEN** the next note stands after the last shown bar, or a note is moved there
- **THEN** the page shows the bars of that note

#### Scenario: Nowhere to go
- **WHEN** a note stands on the first beat of the song or is a sixteenth long
- **THEN** "Earlier" or "Shorter" is not available

### Requirement: Missing notes are added where they are missing
A press on an empty place of the piano roll SHALL propose a note of that pitch, bar and beat. The proposal SHALL be marked in the roll, name the note, and let the musician choose its length and line before it is added. A proposal SHALL NOT change the score. The keyboard SHALL offer the same, and the rows of the roll SHALL be named so that a pitch can be read.

#### Scenario: A gap in the bass
- **WHEN** the musician presses the row of G2 at beat 3 of bar 2 near other bass notes, and then "Add G2"
- **THEN** the note is part of the bass line of the score, it is chosen in the roll, and "Undo" removes it

#### Scenario: Changing one's mind
- **WHEN** the musician presses an empty place and then "Cancel", Escape or another note
- **THEN** nothing was added

#### Scenario: With the keyboard
- **WHEN** a note is chosen and the musician presses N, the up arrow and Enter
- **THEN** a note a semitone higher stands right after the chosen one

#### Scenario: A narrow screen
- **WHEN** a beat is narrower than a quarter of it could be pressed
- **THEN** the proposal starts on a half beat, and the arrows or "Earlier" and "Later" place it finer

### Requirement: Drums and chords are corrected on the roll
The drum hits and chords of the piano roll SHALL be corrected in the roll like its notes, with a press or with the keyboard, and one undo for all of them. A press in the drum lane SHALL mean the beat at which a hit would be drawn there. A bar SHALL offer one field for each of its beats, so that it can hold the chords the musician hears, each where it starts; the page SHALL say that an empty beat keeps the chord before it. The table SHALL offer the same fields.

#### Scenario: A snare heard as a tom
- **WHEN** the musician presses the hit in the roll and chooses "Snare or middle drum"
- **THEN** the hit is a snare in the roll, the table and the notation, it stays chosen, and "Undo" takes it back

#### Scenario: A kick is missing
- **WHEN** the musician presses the row of the kick right under a snare and then "Add hit"
- **THEN** a kick is added on the beat of that snare

#### Scenario: A wrong chord
- **WHEN** the musician presses the only chord of bar 7, types "Dsus4" and presses Enter
- **THEN** bar 7 has that chord

#### Scenario: One of two chords is wrong
- **WHEN** a bar holds C and then Am from beat 3, and the musician presses the second one and types "F"
- **THEN** the bar holds C and then F from beat 3, on the page, in the notation and in every download

#### Scenario: A chord that starts inside the bar
- **WHEN** the musician writes a chord on beat 3 only and the bar before ends with G
- **THEN** the bar goes on with G until beat 3; where no chord comes before, the page asks for one on beat 1

#### Scenario: Removing the chords
- **WHEN** the musician empties every beat of a bar that held two chords
- **THEN** the bar has no chord any more, and "Undo" brings both back

#### Scenario: Merged hits
- **WHEN** two hits are written as one
- **THEN** the roll shows and chooses one hit, and the table still lists both

### Requirement: Notes are compared by ear while correcting
On the piano roll of a score that can be corrected, a note SHALL sound at its written pitch when it is chosen, when its pitch changes and when a missing one is proposed. It SHALL NOT sound over music that plays, and the musician SHALL be able to switch it off for this browser. Corrections SHALL work the same where the browser cannot make a sound.

#### Scenario: Finding the right pitch
- **WHEN** the musician presses the up arrow three times on a chosen note
- **THEN** each new pitch sounds, and each ends the one before it

#### Scenario: Comparing with the recording
- **WHEN** a note is chosen and the musician presses Space
- **THEN** its bar plays with the sound chosen for the review, and Space stops it

#### Scenario: Switched off
- **WHEN** "Notes sound" is switched off and the page is opened again later
- **THEN** notes stay silent until it is switched on

### Requirement: Regions can be told apart by name
Each region of the page SHALL have a name that no other region has, so that the parts of one recording can be told from those of another without seeing them. Whatever scrolls SHALL be reachable with the keyboard.

#### Scenario: Two recordings in full
- **WHEN** someone lists the regions of a page with "Fast One" and "Dandelion Promise"
- **THEN** there is a "Draft score Fast One" and a "Draft score Dandelion Promise"

#### Scenario: A long command on a phone
- **WHEN** the setup command is wider than the screen
- **THEN** it can be focused and scrolled with the arrow keys

#### Scenario: Files and setup of two recordings
- **WHEN** two recordings are open on the page
- **THEN** the saved files, the setup command, the piano roll and the bar by bar table of each are named with their recording

### Requirement: One part can be heard alone or left out
When the notation shows one of several parts, it SHALL offer to play that part alone and to play the others without it, in the recording's own time. It SHALL offer this for the written notes, and for the recording only when the part was written from a separated stem. Choosing it SHALL NOT change the score, the stems or the recording.

#### Scenario: Play along without your part
- **WHEN** a separated song shows its bass part and the musician chooses the recording without the bass
- **THEN** the vocals, drums and accompaniment of the recording play and the bass stem does not

#### Scenario: Check one line by ear
- **WHEN** the musician chooses only the written notes of the bass
- **THEN** the bass notes sound at their bars of the recording and no other part does

#### Scenario: A full mix that was never separated
- **WHEN** the shown part was estimated from the full mix
- **THEN** only the choices with written notes are offered

#### Scenario: Another part
- **WHEN** the recording without the bass is chosen and the musician shows the full score
- **THEN** the whole recording is heard again

### Requirement: The music can be counted in
The notation view SHALL offer to play clicks before the music starts, higher on the first beat of a bar, at the tempo of the bars that follow and the chosen speed. The music SHALL start on the beat after the last click. The view SHALL say which beat is counted and mark the bar that comes. The choice SHALL be kept in the browser, and SHALL be off until the musician makes it.

#### Scenario: Come in on bar 9
- **WHEN** the count is on, the speed is 75% and the musician presses bar 9 of a song in 4/4
- **THEN** four clicks sound at three quarters of the song's tempo, and bar 9 starts where a fifth would sound

#### Scenario: Two beats in a bar
- **WHEN** the song is in 6/8
- **THEN** two bars of two clicks each are counted

#### Scenario: Changed their mind
- **WHEN** the musician presses Stop during the count
- **THEN** the clicks end and the music does not start

#### Scenario: Round and round
- **WHEN** the shown bars repeat
- **THEN** only the first time is counted, and the bars follow each other without a gap

### Requirement: The musician is told how to tune to the recording
When a recording lies far enough beside standard tuning to be heard, the review SHALL say how far it is higher or lower and that one has to retune to play along. The written notes SHALL sound in the tuning of the recording.

#### Scenario: Playing along with an old tape
- **WHEN** a recording lies 30 cents below standard tuning
- **THEN** the review notes say so among the first, and the written notes do not clash with the recording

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

### Requirement: The musician goes through the doubtful notes
The piano roll SHALL lead from one doubtful note to the next, in the order of the music and over all bars, and SHALL say how many are left. A doubtful note SHALL offer to play its bar, to say that it is right and to delete it before anything else, and once it is settled the next one SHALL be chosen. That a note is right SHALL be kept as a correction that changes nothing but the mark and that can be undone. Every step SHALL work with a press and with the keyboard.

#### Scenario: One note after the other
- **WHEN** the musician presses "Check the doubtful notes", listens, and presses "It is right"
- **THEN** the note is not doubtful any more, the next doubtful note is chosen and sounds, and the page says how many are left

#### Scenario: A wrong note
- **WHEN** the musician deletes a doubtful note
- **THEN** the next doubtful note is chosen, and "Undo" brings the deleted one back with its mark

#### Scenario: From the last to the first
- **WHEN** no doubtful note follows the chosen one and earlier ones are left
- **THEN** the search goes on from the start of the song

#### Scenario: Names
- **WHEN** a B flat is chosen in a song with two flats
- **THEN** the panel and its messages call it "Bb", as the score does

### Requirement: The keys of the piano roll are listed beside it
Every key that works in the piano roll SHALL be listed under it, grouped by what the keys are for, in a list that is folded until the musician opens it. A score that cannot be corrected and a phone SHALL NOT show the list.

#### Scenario: Which key was it
- **WHEN** the musician opens "Keys" while correcting
- **THEN** all keys of the roll are listed with what they do, and the list stays open through the corrections that follow

#### Scenario: What to do first
- **WHEN** nothing is chosen and the draft has doubtful chords or notes
- **THEN** the buttons that lead through them are the first thing under the roll

### Requirement: Doubtful notes can be left out at once
While a draft has doubtful notes, the page SHALL offer to leave out all of them with one press. Notes that the musician confirmed or changed SHALL stay. It SHALL be one correction, so that one "Undo" brings all of them back, and the prediction SHALL stay as it was.

#### Scenario: A clean sheet
- **WHEN** the musician presses "Leave out the doubtful notes"
- **THEN** the piano roll, the notation and every download are without them, and the page says how many were left out

#### Scenario: What was checked stays
- **WHEN** the musician said of some doubtful notes that they are right, and then leaves out the rest
- **THEN** the confirmed notes are still in the score

#### Scenario: Drafted again
- **WHEN** the song is drafted again afterwards
- **THEN** the notes that are doubtful in the new draft are left out, until the musician undoes it

### Requirement: Sections show their bar numbers whole
Every section in the strip of song sections SHALL be wide enough to show its first and last bar, however few bars it has. Beyond that, wider sections SHALL stand for longer ones. Where the strip does not fit the screen, it SHALL scroll by itself, and the page SHALL NOT.

#### Scenario: A short section in a long song
- **WHEN** a song of 81 bars has a section from bar 49 to bar 52
- **THEN** the section reads "49-52" in full, on a desktop and on a phone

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

### Requirement: What is chosen on the piano roll is spoken
When a note, drum hit, chord or missing note is chosen on the piano roll, a screen reader SHALL be told its name, bar and beat, and for a note its length, its line and whether it is doubtful. Flats and sharps SHALL be words. That nothing is chosen any more, and that there is no note before or after, SHALL be said too. The arrow keys SHALL reach the roll while a screen reader is running.

#### Scenario: From note to note
- **WHEN** the piano roll has the focus and the right arrow key is pressed
- **THEN** the next note is chosen, and "G3, bar 1, beat 3, 1 beat, accompaniment, doubtful" is announced

#### Scenario: The last note
- **WHEN** the last note is chosen and the right arrow key is pressed
- **THEN** it stays chosen, and it is said that this is the last note

### Requirement: Signs are not read out
A sign that only shows whether a section is open SHALL NOT be part of its name, and a field SHALL NOT be called invalid before it has been used.

#### Scenario: Reading the headings of a recording
- **WHEN** a screen reader reads the heading of a section that can be opened
- **THEN** it reads the heading and whether it is open, without "plus" or "minus"

### Requirement: The piano roll stays readable in contrast themes
When the system replaces the colours of the page, the piano roll and its legend SHALL keep their colours together with the ground they are made for.

#### Scenario: A light contrast theme
- **WHEN** a light contrast theme is active
- **THEN** chord names, notes, drum hits and bar lines can be seen, and the legend shows the colour of each line

### Requirement: Two windows on one score
When a score has been corrected in another window, a correction based on the older state SHALL NOT be saved. The window SHALL then show the latest state, and say so without asking for a step that it has already done.

#### Scenario: The second window
- **WHEN** a note is changed in one window and then another one in a second window
- **THEN** the second window shows the change of the first, says why nothing was changed, and the next try is saved

### Requirement: A long list of corrections is no dead end
A score SHALL hold 10,000 corrections. When it is full, a further one SHALL be refused with a sentence that names what to press, and nothing SHALL be lost. Undo and "Take out my corrections" SHALL always work, and after a reset there SHALL be room again.

#### Scenario: The list is full
- **WHEN** a score holds as many corrections as it can and the musician makes another
- **THEN** the page says that no more can be kept and names "Undo" and "Take out my corrections"

#### Scenario: Starting over
- **WHEN** the musician resets a score whose list is full, and then corrects a note
- **THEN** both work, and until that correction the reset can be undone

### Requirement: Controls are large enough for a finger
Every link and control that does not stand within a sentence SHALL be at least 24 by 24 pixels large, on a wide screen and on a phone.

#### Scenario: Downloading one part on a phone
- **WHEN** the musician taps the link of the bass in the list of parts
- **THEN** the link is at least 24 pixels high and does not overlap that of the part above or below

### Requirement: A chord is corrected wherever the same music comes again
After the chords of a bar are corrected, the page SHALL name the other bars where the same music is played and the old chords still stand, right where the correction was made. The musician SHALL be able to play each bar, leave some out, and write the new chords in the rest with one press. No bar SHALL change without that press. The offer SHALL go with the next correction or when the musician leaves it.

#### Scenario: A wrong chord in every chorus
- **WHEN** bars 18, 42 and 50 have the same music and all show F#m then D, and the musician corrects bar 18 to F#m then A
- **THEN** the page offers bars 42 and 50, and one press writes F#m then A in both

#### Scenario: One of them is different
- **WHEN** the musician unticks bar 50 before writing
- **THEN** only bar 42 changes

#### Scenario: Another chord is written there
- **WHEN** a bar sounds the same but shows another chord than the corrected bar did
- **THEN** it is not offered

#### Scenario: Already seen to
- **WHEN** the musician has corrected one of the bars before, or said that its chord is right
- **THEN** it is not offered

#### Scenario: Made with one press
- **WHEN** the chords were written in several bars with one press and the musician presses "Undo"
- **THEN** all of those bars show the old chords again, and "Redo" writes them all once more

#### Scenario: Corrections from before
- **WHEN** a correction log was saved before corrections could belong together
- **THEN** it is read as before, and each correction is undone by itself

### Requirement: Several notes are changed together
The musician SHALL be able to choose several notes of the piano roll with the mouse, by touch and with the keyboard alone. The page SHALL say how many are chosen and in which bars and lines, and SHALL offer the corrections of a single note for all of them. Such a change SHALL be saved whole or not at all, and one undo SHALL take it back. Choosing notes SHALL NOT change the score.

#### Scenario: A phrase in the wrong line
- **WHEN** the musician draws a box around five notes of the accompaniment and presses "To the melody"
- **THEN** all five are in the melody, they stay chosen, and one "Undo" puts them back

#### Scenario: On a phone
- **WHEN** a note is chosen and the musician presses "Choose more notes" and then two other notes
- **THEN** three notes are chosen, and pressing one of them again takes it out

#### Scenario: With the keyboard
- **WHEN** the musician presses X on a note, walks two notes on, presses X again and then the up arrow with Shift
- **THEN** both notes are an octave higher and the note between them is as it was

#### Scenario: One of them cannot move
- **WHEN** one of the chosen notes stands on the first beat of the song
- **THEN** "Earlier" is not available for them

#### Scenario: A press beside the notes
- **WHEN** several notes are being chosen and the musician presses an empty place
- **THEN** the chosen notes stay chosen and no note is proposed

### Requirement: On a phone, corrections stay in reach
On a narrow, upright screen, what is chosen on the piano roll and what can be done with it SHALL stay at the lower edge of the screen while the roll is in sight. What is chosen SHALL NOT lie under it. Each choice SHALL be ended with a press.

#### Scenario: A low bass note
- **WHEN** a musician presses the lowest note of the roll on a phone
- **THEN** its name and first buttons are on the screen, and the note is seen above them

#### Scenario: The bar plays
- **WHEN** the player opens while a note is chosen
- **THEN** the note, its first buttons and the player are all seen

#### Scenario: Done
- **WHEN** the musician presses "Done"
- **THEN** nothing is chosen and the whole roll can be seen again

#### Scenario: A phone held sideways
- **WHEN** the screen is too low for the roll and the buttons
- **THEN** the buttons stand under the roll

### Requirement: Names have flats and sharps
Names of notes, chords, keys and tunings SHALL be shown with the signs ♭ and ♯ on every page, in sentences too. A field that is typed into SHALL show what a keyboard can type, and SHALL accept both ways of writing. Saved scores and files SHALL NOT change because of it. A note SHALL have the same name on its label, on its buttons and in messages.

#### Scenario: The same chord on two pages
- **WHEN** a bar has the chord Bb7
- **THEN** the piano roll, the table of bars, the comparison and the notation page all show B♭7

#### Scenario: Writing a chord
- **WHEN** the musician opens that chord to change it
- **THEN** the field holds "Bb7", and "Bbm7" as well as "B♭m7" can be saved

#### Scenario: A song with flats
- **WHEN** a note of a song in B flat major is labelled B♭3
- **THEN** its buttons and the message after a change also use flats

#### Scenario: A sentence about the key
- **WHEN** a saved draft notes that the key is probably Ab major, or names a tuning in half steps down
- **THEN** the review and the notation page write A♭ major and E♭ A♭ D♭ G♭, and leave ordinary words alone

### Requirement: A note is corrected in the repeats too
For a chosen note that comes again where the same music is played, the page SHALL name those bars and SHALL let the musician have every change to the note made there too, as one step with one undo. This SHALL be off until the musician turns it on, SHALL work with a press and with the keyboard, and the notes meant SHALL be marked in the roll. Notes the musician has called right SHALL be left as they are, and a doubtful note SHALL take only doubtful ones along.

#### Scenario: A wrong note in every chorus
- **WHEN** a doubtful note comes again in bars 18 and 42, the musician ticks "Do the same in bars 18 and 42" and presses "Delete"
- **THEN** all three notes are gone, the next doubtful note is another one, and one "Undo" brings all three back

#### Scenario: Only this one
- **WHEN** the box is not ticked
- **THEN** a change is made to the chosen note alone

#### Scenario: Already seen to
- **WHEN** the musician has said that the note in bar 42 is right
- **THEN** a change to the note in the other bars leaves it as it is

#### Scenario: PopEx was sure of the other one
- **WHEN** a doubtful note is chosen and the same note in bar 42 is not doubtful
- **THEN** bar 42 is not named and its note stays

#### Scenario: A note that does not come again
- **WHEN** the chosen note has no repeat
- **THEN** the panel shows no box

### Requirement: A shorter bar is marked by ear
While something plays on the recording page, the player SHALL name the bar that sounds, and keep it when the sound is stopped. The setting for a shorter bar SHALL offer that place as the first bar where the count is wrong, or the first where it is right. Either SHALL fill in the bar before it and the side that is right, and SHALL save nothing. A number the musician types SHALL stay until then.

#### Scenario: The count comes right
- **WHEN** the musician hears the count, stops it in bar 13 and presses "The count comes right here"
- **THEN** bar 12 is filled in with the bars after it right, and "Make it shorter" has the keyboard's focus

#### Scenario: The count goes wrong
- **WHEN** the musician stops it in bar 13 and presses "The count goes wrong here"
- **THEN** bar 12 is filled in with the bars before it right

#### Scenario: Nothing heard yet
- **WHEN** nothing has been played, or the sound is in bar 1 or 2
- **THEN** the two buttons are not shown, since the first bar cannot be shorter

### Requirement: Choices about the count speak of what is heard
To move the bar lines, the musician SHALL choose the beat on which the higher click falls instead of 1, and in 6/8 and 12/8 the eighth. After a choice, the page SHALL say what it does and that the song has to be drafted again, and a notice that the score is out of date SHALL NOT take the place of that. A shorter bar SHALL be named by the bar on screen in which it starts.

#### Scenario: The click falls on beat 2
- **WHEN** a 4/4 score's higher click falls on what the musician counts as beat 2, and they press "beat 2" and draft again
- **THEN** every bar starts three beats later, on beat 1

#### Scenario: 12/8
- **WHEN** a score is in 12/8
- **THEN** the choices are 4, 7 and 10

#### Scenario: A mark not drafted yet
- **WHEN** bar 12 was marked as two beats long with the bars after it right, and the song has not been drafted again
- **THEN** the list names bar 12, although the shorter bar starts nearer to the bar line of bar 13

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

### Requirement: An old score is brought up to date where it is read
When the score on the notation page is out of date, the page SHALL say so above the music, with the reason, and SHALL offer to draft the song again there. The old score SHALL stay readable and playable until the new one is shown. When the song cannot be drafted at that moment, the page SHALL say that the score is old without offering it. When drafting fails, the page SHALL say why and keep the score it shows.

#### Scenario: A setting was changed after the score was written
- **WHEN** the bar lines were moved in the review and the notation is opened before drafting again
- **THEN** the page says that something the score is made from has changed, and "Draft it again" shows the score with the moved bar lines

#### Scenario: An older PopEx wrote the score
- **WHEN** the score lacks something this version would write
- **THEN** the page says that an older PopEx wrote it and offers to draft it again

#### Scenario: The recording is busy
- **WHEN** the song is being worked on elsewhere
- **THEN** the line stands without the button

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

### Requirement: Table edits follow the destination bar
The table SHALL offer only starts inside the selected bar for new notes and hits. Timing controls SHALL check the destination bar before submitting a move and preserve the entered beat when it falls outside that bar.

#### Scenario: Add in a short bar
- **WHEN** a two-beat bar interrupts a song in 4/4
- **THEN** note and sixteenth-capable drum choices end at 2.75, older eighth-only drum choices end at 2.5, and the following full bar offers its full range

#### Scenario: Move to a shorter bar
- **WHEN** a musician changes the destination of a note or hit from a four-beat bar to a two-beat bar while Beat reads 3
- **THEN** Beat stays at 3 and saving is blocked locally until the musician chooses a valid beat or changes the bar back

### Requirement: Correct matching drum voices together
The roll SHALL let the musician review notated hits with the chosen voice at the same local beat in the displayed bars of this recording. It SHALL initially select only the chosen hit, offer playback for each bar when available and require explicit selection and application of a new voice.

#### Scenario: An open hi-hat in a repeating groove
- **WHEN** the drummer chooses a cymbal on beat 2.5, selects the matching hit in another displayed bar and applies open hi-hat
- **THEN** only the two selected hits change in the corrected score and exports, one undo restores both and the original prediction stays unchanged

#### Scenario: Not the same place
- **WHEN** a hit has another voice or beat, is collapsed or lies outside the displayed bars
- **THEN** it is absent from the choices even if its bar sounds similar

#### Scenario: Invalid group
- **WHEN** a drum group repeats a target, names a missing hit, mixes operation types or destination voices, or uses an old revision
- **THEN** the whole request is rejected without recording a partial edit

### Requirement: Drums can be written where none are shown
The piano roll SHALL show a drum lane wherever hits can be added, also when no shown bar has a hit, and SHALL say what the lane is for in a score without drum hits. The keyboard SHALL write drum hits as well as the mouse does.

#### Scenario: The lane of a score without drums
- **WHEN** the musician presses the empty drum lane of a score without drums and then "Add hit"
- **THEN** the hit is written at the bar and beat that was pressed

#### Scenario: Drums with the keyboard
- **WHEN** the musician presses `D` on the piano roll of a score without drum hits, then Enter, then `N`
- **THEN** a hit is added in the bar of what was chosen, and the next one is proposed half a beat after it

### Requirement: A groove is copied to other bars
With a drum hit chosen on the piano roll, the page SHALL offer to copy the drums of its bar, or of two or four bars from there, to a range of bars that the musician names. Each of those bars SHALL then hold the same drums on the same beats, repeated in the order of the copied bars. The copy SHALL be one step for undo and redo, and each bar of it SHALL stay with its moment in the recording when the score is drafted again.

#### Scenario: One bar for a whole verse
- **WHEN** the musician chooses a hit in bar 1 and copies one bar to bars 2 to 16
- **THEN** bars 2 to 16 hold the drums of bar 1 on the page, in the notation and in every download, and one "Undo" brings back what they held before

#### Scenario: Two bars that alternate
- **WHEN** the musician copies two bars from bar 1 to bars 3 to 7
- **THEN** bars 3, 5 and 7 hold the drums of bar 1, and bars 4 and 6 those of bar 2

#### Scenario: Hits that were heard rightly
- **WHEN** a bar already has some of the hits of the groove
- **THEN** those hits stay with their recorded time and confidence, the other hits of the bar are left out, and only the missing ones are marked as added by the musician

#### Scenario: A shorter bar
- **WHEN** the range holds a bar of two beats and the groove has four
- **THEN** that bar takes the hits of the first two beats

#### Scenario: Bars that are not there
- **WHEN** the musician names a bar after the last one
- **THEN** nothing is changed and the page says which bars the score has

### Requirement: A line that was not heard can be written
When a note is added or moved, the page SHALL offer the lines the score has and, marked as new, those its kind of draft can have: melody, bass and accompaniment for a full mix, lead vocal, bass and accompaniment for separated stems. The first note SHALL open the line as a part of its own in the notation and every download. A melody SHALL NOT be offered beside the line of one voice alone, which is the melody.

#### Scenario: No bass was heard
- **WHEN** a draft of a full mix has no bass line and the musician adds E2 to the new bass line
- **THEN** the score has a bass part with standard notation and tablature that holds the note, and "Undo" takes the part away again

#### Scenario: The tune is among the chords
- **WHEN** a draft has no melody and the musician presses `M` on a note of the accompaniment
- **THEN** the note is in the melody, and the notes that follow can be taken there in the same way

#### Scenario: Separated stems
- **WHEN** a score from separated stems has no lead vocal
- **THEN** the lead vocal is offered as a new line, and the lines of a full mix are not

### Requirement: Triplets can be written
Notes of a score that does not count in threes already SHALL be added, moved and lengthened also in thirds and sixths of a beat. Three notes that follow each other within two beats of a bar, or spread over four, SHALL become one even triplet with one action, which one undo takes back. What was heard as triplets SHALL be kept apart from what the musician wrote.

#### Scenario: Three notes become a triplet
- **WHEN** the musician chooses an eighth and two sixteenths on beat 1 and presses "Even triplet"
- **THEN** the three notes start on the thirds of beat 1, the MusicXML has them as one bracketed group, and "Undo" brings all of them back

#### Scenario: Triplet steps
- **WHEN** the musician chooses steps of eighth triplets and moves a note later
- **THEN** it goes to the next third of a beat, and its new place is read as such

#### Scenario: A triplet note grows
- **WHEN** a note on a third of a beat is made longer
- **THEN** it keeps its start and ends on the next third

#### Scenario: A song that swings
- **WHEN** a triplet is written in a song that swings
- **THEN** its three notes sound evenly spaced, and the eighths still swing

#### Scenario: Halfway to a triplet
- **WHEN** a beat holds a note on a third and another on a sixteenth
- **THEN** every note in the MusicXML still has a written value

#### Scenario: A score in 6/8
- **WHEN** a correction asks for a third of a beat in a score in 6/8 or 12/8, or in one drafted before triplets were written
- **THEN** it is refused with the reason, and the page does not offer it

#### Scenario: Three notes over four beats
- **WHEN** the musician spreads three notes evenly over beats 1 to 4
- **THEN** the sheet has three half notes under one bracket, without ties

### Requirement: A line is copied to other bars
With a note chosen on the piano roll, the page SHALL offer to copy the notes of its line in that bar, or in two or four bars from there, to a range of bars that the musician names. In each of those bars the line SHALL then have the same notes, with their strings and frets, and the other lines SHALL stay as they are. The copy SHALL be one step for undo and redo, and each bar of it SHALL stay with its moment in the recording when the score is drafted again.

#### Scenario: A bass riff for a whole verse
- **WHEN** the musician chooses a bass note in bar 1 and copies one bar to bars 2 to 16
- **THEN** the bass of bars 2 to 16 has the notes and the tablature of bar 1 in the notation and in every download, and one "Undo" brings back what was there before

#### Scenario: A bar of rest in a phrase
- **WHEN** four bars are copied and the line rests in the last of them
- **THEN** the line rests in every fourth bar of the range too

#### Scenario: Notes that were heard rightly
- **WHEN** a bar already has some of the copied notes
- **THEN** those keep their recorded time and confidence and are not doubtful any more, and only the missing ones are marked as added by the musician

#### Scenario: The string is taken
- **WHEN** a note of another line still sounds on the string of a copied note
- **THEN** the copied note is fingered on a free string

#### Scenario: Bars that are not there
- **WHEN** the musician names a bar after the last one
- **THEN** nothing is changed and the page says so

### Requirement: Drums that cannot be told apart can be written
When a drum hit is added or corrected, the musician SHALL also be able to choose high tom, floor tom, side stick, hi-hat with the foot, ride cymbal, hand clap, tambourine, shaker and cowbell. Each SHALL have a place and notehead of its own on the percussion staff, its own MIDI sound and its name in the MusicXML. A draft SHALL keep to the broad voices that PopEx can tell apart.

#### Scenario: A clap on the backbeat
- **WHEN** the musician changes a "Snare or middle drum" on beat 2 to "Hand clap"
- **THEN** the notation, the MIDI file and the written notes have a clap there, and "Undo" brings the snare back

#### Scenario: A ride in a groove
- **WHEN** the musician writes a ride pattern in one bar and copies the drums to the next bars
- **THEN** those bars have the ride too

#### Scenario: What PopEx hears
- **WHEN** a score is drafted
- **THEN** none of these sounds is claimed, and a cymbal is still written as "Cymbal or similar"

### Requirement: Accents and ghost notes can be written
The musician SHALL be able to mark a drum hit as an accent or a ghost note, or make it plain again, as a correction that undo takes back. An accent SHALL get its sign and a ghost note a notehead in parentheses, on the page, in print and in the MusicXML. In the MIDI file and the written notes an accent SHALL be louder than every plain hit and a ghost note softer. PopEx SHALL NOT claim either by itself, and the measured strength SHALL stay unchanged.

#### Scenario: A backbeat with ghost notes
- **WHEN** the musician marks the snare on beat 2 as an accent and the one after it as a ghost note
- **THEN** the notation shows an accent sign and a head in parentheses, and the MIDI file plays one louder and one softer than the plain hits

#### Scenario: The strokes of a groove are copied
- **WHEN** a bar with accents is copied to other bars
- **THEN** the hits there have the same accents

#### Scenario: What PopEx hears
- **WHEN** a score is drafted
- **THEN** no hit is an accent or a ghost note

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

### Requirement: Drum fills can be written in triplets
The musician SHALL be able to put a drum hit on the thirds and sixths of a beat, by moving, adding, typing or copying it. The notation and the MusicXML SHALL bracket such beats as triplets or sextuplets, and two beats that share three even strokes as a quarter-note triplet; the MIDI file SHALL strike at the same places. A score whose beats already divide in three, or that was drafted before drums could stand on sixteenths, SHALL refuse with a reason. Drafts SHALL keep to eighths and sixteenths.

#### Scenario: A fill in triplets
- **WHEN** the musician chooses eighth triplets as steps and writes six snare hits from beat 1
- **THEN** beats 1 and 2 each show three snare strokes under a 3

#### Scenario: The kick goes on
- **WHEN** the hands play a triplet over a kick on the beat
- **THEN** only the hands are bracketed

#### Scenario: A song in 6/8
- **WHEN** the score is written in 6/8
- **THEN** no triplet steps are offered for its drums

### Requirement: Written notes and drums follow the count
Notes, drum hits and bars of a line or of the drums that a musician wrote SHALL stay at their moment in the recording when the song is drafted again with other bar lines, another tempo, time signature or shorter bars. Lengths SHALL stay the same in time, or become the nearest that can be written. What has no beat to stand on in the new count SHALL be reported and SHALL change nothing.

#### Scenario: Bar lines moved by a beat
- **WHEN** a note was added on beat 2 of bar 12, the bar lines are moved one beat later and the song is drafted again
- **THEN** the note stands on beat 1 of the bar that now holds that moment

#### Scenario: Twice the tempo
- **WHEN** the drums of a bar were written and the song is drafted again at twice the tempo
- **THEN** they fill the two bars that the old bar has become, and the bars beside them keep their drums

#### Scenario: No place for it
- **WHEN** a hit was written on a sixteenth and the song is drafted again at half the tempo
- **THEN** the hit is listed as not applied

#### Scenario: Log from an earlier version
- **WHEN** PopEx starts with corrections that remember only the start of their bar, and that bar still starts there
- **THEN** they learn the beats of that bar and follow the count from then on

### Requirement: Written chords follow the count
A chord that a musician wrote SHALL stay over the same music when the song is drafted again with other bar lines, another tempo or time signature, also when that music is now a part of two bars or several bars long. The rest of these bars SHALL keep its chords. A key signature or a section SHALL go with its bar line when that moved by less than about half a bar. What fits no beat or no bar line SHALL be reported.

#### Scenario: Chord over a moved bar line
- **WHEN** a bar was corrected to C, the bar lines are moved one beat later and the song is drafted again
- **THEN** C stands on the last beat of one bar and on the first three beats of the next, beside the chords these bars have

#### Scenario: Chord at twice the tempo
- **WHEN** a bar was corrected to C and the song is drafted again at twice the tempo
- **THEN** both bars that the old bar has become have C

### Requirement: Thirty-second notes can be written
Notes and drum hits of a score that takes triplets SHALL also be added, moved, lengthened, typed and copied on eighths of a beat. The notation and the MusicXML SHALL write them as thirty-seconds. The draft itself SHALL NOT claim them.

#### Scenario: A fast run
- **WHEN** the musician chooses thirty-seconds as steps and writes eight notes on beat 1
- **THEN** the sheet has eight thirty-seconds under three beams

#### Scenario: Moving on in sixteenths
- **WHEN** a thirty-second is moved in steps of sixteenths
- **THEN** it goes to the next sixteenth and keeps its length

#### Scenario: Half the tempo
- **WHEN** the musician wrote a sixteenth and the song is then counted at half the tempo
- **THEN** the note stays at its moment in the recording, as a thirty-second

#### Scenario: A score in 6/8
- **WHEN** a correction asks for an eighth of a beat in a score in 6/8 or 12/8
- **THEN** it is refused with the reason and the score stays as it is

### Requirement: Notes can be short, held or accented
The musician SHALL be able to mark any note of any part as staccato, tenuto or accented, alone or with other notes at one press, and to make it plain again. The notation and the MusicXML SHALL show one sign for a chord and for a tied note. The draft SHALL NOT claim to have heard it.

#### Scenario: A horn stab
- **WHEN** the musician chooses the notes of a chord and marks them as accented
- **THEN** the sheet shows one accent at the chord, and one undo takes it back

#### Scenario: Moved to another line
- **WHEN** an accented bass note is moved to the melody
- **THEN** it keeps its accent, while a tap or a bend stays behind with the strings

### Requirement: Words and dynamics at a bar
The musician SHALL be able to write one line of at most 60 characters at the start of any bar, to change it and to take it away. A dynamic at the start of the line SHALL be written as a dynamic under every part, and the rest as words once, above the first part. The sheet and the MusicXML SHALL show both. The draft SHALL NOT contain any of its own.

#### Scenario: A quieter verse
- **WHEN** the musician writes "mp let ring" at bar 9
- **THEN** bar 9 has the dynamic mp under every part and "let ring" above the first part, on the sheet and in the corrected MusicXML file

#### Scenario: Drafted again
- **WHEN** the song is drafted again and its bars are numbered differently
- **THEN** the words stand at the bar that starts at the same moment in the recording

#### Scenario: Beside a chord written as text
- **WHEN** a bar with the chord C7#9 also has the words "rit."
- **THEN** the sheet shows the words on a line of their own

### Requirement: Slurs over any notes
The musician SHALL be able to slur a note of a part without strings to the next note of its line, alone or with other notes at one press, and to take the slur away. Notes slurred one after the other SHALL be under one slur, which ends at the last chosen note. The notation and the MusicXML SHALL show it, and SHALL NOT hold a slur without its end. The draft SHALL NOT contain any of its own.

#### Scenario: A phrase in one breath
- **WHEN** the musician chooses five notes of the melody and slurs them
- **THEN** one slur goes from the first to the fifth note, on the sheet and in the corrected MusicXML file

#### Scenario: Nothing follows
- **WHEN** no note of the line starts within two beats after a note ends
- **THEN** that note cannot be slurred to the next one

### Requirement: Grace notes
The musician SHALL be able to mark a note as a grace note of a plain note of its line that starts with it or at most half a beat later. The notation and the MusicXML SHALL write it without a length before that note, on both staves of a part with a TAB, and SHALL give its place to its neighbours. The saved score and the MIDI file SHALL keep it as it was played. The draft SHALL NOT contain any of its own.

#### Scenario: A hammered grace note
- **WHEN** a guitarist marks a sixteenth before beat 2 as a grace note with a hammer-on
- **THEN** it stands small before the note on beat 2 on the staff and the TAB, and the note before it lasts until beat 2

#### Scenario: The other note goes
- **WHEN** the note that a grace note leads to is deleted
- **THEN** the grace note is written with its own length again

### Requirement: Lyrics under the melody
The musician SHALL be able to type lyrics for one or several bars of a score with a melody, to change them and to take them away. Each syllable SHALL stand under the next note of the melody that starts in its bar, and syllables without a note SHALL stand at the last one. The sheet and the MusicXML SHALL show the lyrics, and words that go on over a bar line SHALL be written as one word. The draft SHALL NOT contain any of its own.

#### Scenario: A line of a verse
- **WHEN** the musician types "we are to-|ge-ther now" from bar 5 on
- **THEN** bars 5 and 6 have three syllables each, "to" and "ge" and "ther" are parts of one word, and one undo takes both bars back

#### Scenario: A note too few
- **WHEN** a bar with two melody notes gets three syllables
- **THEN** the second note has the last two

### Requirement: Notes can have a fermata, an ornament or a marcato
The musician SHALL be able to mark any note of any part with a marcato, a fermata, a trill, a mordent with the note below or above, or a turn, alone or with other notes at one press, and to take the sign away. The notation and the MusicXML SHALL show one sign for a chord and for a tied note. The draft SHALL NOT claim to have heard it.

#### Scenario: The last chord is held
- **WHEN** the musician marks the notes of the last chord with a fermata and the chord is tied over a bar line
- **THEN** the sheet shows one fermata, at the last of the tied chords

#### Scenario: A trill in a melody
- **WHEN** the musician marks a melody note as trilled
- **THEN** the sheet shows tr above it and the corrected MusicXML file has a trill mark

### Requirement: A join between two notes has both ends
The MusicXML SHALL hold a hammer-on, pull-off, slide or slur on a staff only when both of its notes stand on that staff.

#### Scenario: A grace note that the TAB leaves out
- **WHEN** a bass note is hammered on to a grace note, and no string reaches the note that the grace note leads to
- **THEN** the staff shows the join, and the TAB shows neither end of it

### Requirement: One phrase shows the rest of the melody
For a draft of the whole mix the musician SHALL be able to choose the notes of one phrase and have PopEx put them and the rest of the tune in the melody by how they sound. Notes the musician wrote or moved SHALL stay in their line. The change SHALL be one step that one undo takes back, the log SHALL tell PopEx's moves from the musician's, and the prediction SHALL stay as it was. The page SHALL say how many notes went in and out.

#### Scenario: The draft followed the wrong instrument
- **WHEN** the melody of a draft is the vibraphone, and the musician chooses two bars of the flute and presses "Find the rest of the melody"
- **THEN** most of the flute's notes are in the melody, those of the vibraphone are in the accompaniment, and one "Undo" puts all of them back

#### Scenario: A note the musician has moved
- **WHEN** the musician put a note in the accompaniment before
- **THEN** it stays there, whatever it sounds like

#### Scenario: A phrase that shows too little
- **WHEN** fewer than four notes are chosen, or fewer than four others sound between them
- **THEN** nothing changes and PopEx says what to choose
