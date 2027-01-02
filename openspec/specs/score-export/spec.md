# score-export Specification

## Purpose

Gives the musician the score in the formats they rehearse and work with: MusicXML, MIDI, JSON, single parts, an on-screen notation view and printable pages.

## Requirements

### Requirement: Standard downloads
Every saved score SHALL download as MusicXML 3.1, MIDI (one named track per part, drums on channel 10) and JSON, each in a corrected view and an original view.

#### Scenario: Download corrected MusicXML
- **WHEN** the musician downloads MusicXML after making corrections
- **THEN** the file contains the corrections, and the original view's file does not

### Requirement: Individual parts
Every pitched, tablature and drum part SHALL be downloadable as its own MusicXML file.

#### Scenario: Download the bass part
- **WHEN** the musician downloads the bass part
- **THEN** the file holds only that part, with its tablature staff when the part is tabbed

### Requirement: Local notation and printing
The local notation page SHALL render the saved MusicXML (full score or one part, corrected or original) for a chosen range of bars, without network access, and lay it out on A4 or US Letter pages for printing or saving as PDF.

#### Scenario: Print a range
- **WHEN** the musician renders bars 1–32 and chooses Print or save as PDF
- **THEN** the bars are laid out on pages without breaking a system across pages

### Requirement: Printed pages use the chosen paper
Printing SHALL lay out and print on the paper the musician chose (A4 or US Letter), and the first page SHALL hold the title line together with the first systems of music.

#### Scenario: Print on US Letter
- **WHEN** the musician chooses US Letter and prints a 13-bar score
- **THEN** the printout or PDF uses Letter pages and page 1 holds the title and the first systems

#### Scenario: Print on A4
- **WHEN** the musician chooses A4 and saves as PDF
- **THEN** the PDF pages are A4 and no page holds only the title

### Requirement: Rhythms read like printed music
MusicXML exports and the notation view SHALL write rests for the gaps in the main voice of each staff, a whole-bar rest for a bar with nothing written, each note's value with dots and ties, and beams by beat. A whole-bar rest SHALL stand in the same voice as the notes of its staff. Writing the rhythm SHALL NOT change when any note sounds. A rest SHALL mean that nothing is written there, not that the recording is silent.

#### Scenario: Off-beat notes in 4/4
- **WHEN** a bar holds only an eighth on the "and" of beat 1 and a quarter on beat 3
- **THEN** it reads eighth rest, eighth, quarter rest, quarter, quarter rest

#### Scenario: Eighths in 6/8
- **WHEN** a 6/8 bar holds six eighths
- **THEN** they are beamed in two groups of three

#### Scenario: A length across the middle of the bar
- **WHEN** a note in 4/4 lasts from the "and" of beat 2 to beat 4
- **THEN** it is written as an eighth tied to a quarter

#### Scenario: A rock drum bar
- **WHEN** hi-hats play eighths over a kick on beats 1 and 3 and a snare on beats 2 and 4
- **THEN** the hi-hats and snares are beamed in fours and the kicks are quarter notes

#### Scenario: An older score
- **WHEN** a score saved by an earlier version is downloaded or opened in the notation view
- **THEN** its rhythms are written this way without drafting again

#### Scenario: A right hand that starts later
- **WHEN** the right hand of an accompaniment is silent in the first bar and plays single notes below the middle line after it
- **THEN** their stems point up, as in any staff with one voice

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

### Requirement: Chords and notes are named as musicians write them
The notation, the exports, the review and the comparison SHALL name chords and notes from the key signature, the sounding chord and the circle of fifths. Notes of the key SHALL keep the name the signature gives them, chords outside the key SHALL take the nearest name around the key, and notes of a chord SHALL follow its root. Naming SHALL NOT change any pitch, and a chord the musician typed SHALL keep its spelling.

#### Scenario: A borrowed chord
- **WHEN** a song in C major has the chord that sounds B flat, D and F
- **THEN** it is written Bb, and its notes are B flat, D and F

#### Scenario: A chord that leads elsewhere
- **WHEN** an A7 sounds in C major
- **THEN** its third is written C sharp

#### Scenario: A chord the musician typed
- **WHEN** the musician corrects a chord to A#7
- **THEN** it is shown and exported as A#7

### Requirement: Accidentals are written as in printed music
A sharp, flat or natural sign SHALL be written once a bar for each line or space, and again only when the note there changes. A note that returns to the pitch of the key signature in the same bar SHALL get its sign. A note tied over the bar line SHALL NOT get a new sign.

#### Scenario: The same altered note twice in a bar
- **WHEN** a bar in C major has B flat twice and then B natural in the same octave
- **THEN** the first B has a flat, the second has no sign, and the third has a natural

### Requirement: The notation follows the music that plays
While the shown bars play, the notation page SHALL keep the line of music that plays in view, unless the musician switched following off. Scrolling by the musician SHALL take precedence until playback is started again. The page SHALL NOT animate the movement for people who asked for less motion. Before the first playback the page SHALL say at which bar it starts.

#### Scenario: A score longer than the window
- **WHEN** playback reaches a bar on a line of music below the window
- **THEN** the page moves so that this line is in view above the playback controls

#### Scenario: The musician looks elsewhere
- **WHEN** the musician scrolls while the music plays
- **THEN** the page stays where they scrolled to until they press Play again

#### Scenario: Switched off
- **WHEN** the musician switches following off and opens another score later in the same browser
- **THEN** the page does not follow until they switch it on

### Requirement: Short bars in every format
A bar with fewer beats SHALL be written with its own time signature, followed by the usual one, in every MusicXML part and in the notation view. MIDI SHALL carry the same time signatures and SHALL play no silence for the missing beats. A note held through a short bar SHALL be tied across it.

#### Scenario: One bar of 2/4
- **WHEN** a score in 4/4 with one bar of two beats is downloaded as MusicXML
- **THEN** each part changes to 2/4 for that bar and back to 4/4 after it, and the file is valid MusicXML 3.1

#### Scenario: Played as MIDI
- **WHEN** the same score is downloaded as MIDI
- **THEN** the bar after the short bar starts two beats after the short bar's beginning

### Requirement: Key changes in every format
A change of key signature SHALL be written at its bar in every pitched MusicXML part and in the notation view, and SHALL be a key signature event in MIDI. The lines of a tablature staff SHALL carry no key signature. Accidentals SHALL be written against the signature of their own bar.

#### Scenario: A new signature
- **WHEN** a score that changes from no sharps or flats to five flats is downloaded as MusicXML
- **THEN** each pitched part has the new signature in that bar, notes that belong to it need no accidentals, and the file is valid MusicXML 3.1

### Requirement: MIDI keeps time with the recording
The MIDI file SHALL change its tempo at bar lines where the recording does, so that every bar line lies within 0.02 seconds of the recording's. A score whose bars all fit one tempo SHALL have one. The musician SHALL be told how far apart the MIDI file and the recording start.

#### Scenario: A player who slows down
- **WHEN** the musician puts the MIDI file and the recording of a freely played piece side by side in a DAW, at the distance the page names
- **THEN** the bars stay together to the end

#### Scenario: One steady tempo
- **WHEN** the bars of the score all fit one tempo
- **THEN** the MIDI file has a single tempo, the one the score shows

#### Scenario: A recording that opens inside a bar
- **WHEN** the recording starts in the middle of bar 1
- **THEN** bar 1 of the MIDI file has all its beats at the length of those of bar 2, and the page says how far into the file the recording starts

### Requirement: Parts for transposing instruments
The musician SHALL be able to have a line of one voice written for a transposing instrument, on the notation page, in print and as MusicXML. Key signature, notes and chord symbols SHALL move together, and the file SHALL say how the instrument sounds. A line that mostly lies outside the instrument's range SHALL be moved by whole octaves, and the page SHALL say so. The saved score SHALL NOT change.

#### Scenario: A melody for alto saxophone
- **WHEN** the musician shows the melody of a song in B major for alto saxophone
- **THEN** it is written in A flat major with its chord symbols a sixth higher, and sounds as in the recording

#### Scenario: A low voice for trumpet
- **WHEN** most of a line lies below what a trumpet plays
- **THEN** it is written an octave higher and the page says that it sounds an octave higher than in the recording

#### Scenario: Print and download
- **WHEN** the musician prints or downloads the part they see
- **THEN** it is the part for the chosen instrument

#### Scenario: A part with two staves
- **WHEN** the accompaniment, a tablature part, the drums or the full score is shown
- **THEN** no instrument can be chosen

### Requirement: Notation fits the page it is on
When the width of the page changes, the notation SHALL lay out the bars it shows for the new width, without loading the score again. Playback SHALL go on, with the playing bar marked in the new drawing.

#### Scenario: Turning the phone while playing
- **WHEN** the musician turns the phone during playback
- **THEN** the lines fill the new width, the music goes on, and the playing bar is marked and in view

#### Scenario: Only the height changes
- **WHEN** the browser's address bar appears or disappears
- **THEN** nothing is drawn again

### Requirement: The music plays from the bar that is pressed
A click or a tap on a bar of the notation SHALL play the chosen sound from that bar to the end of the shown bars. The player SHALL offer the same without a pointer, and the page SHALL say that a bar can be pressed. Scrolling and selecting SHALL NOT start playback, and a page whose recording cannot be played SHALL show the music without this.

#### Scenario: From the middle of a song
- **WHEN** the musician clicks bar 23 while bar 5 plays
- **THEN** the sound goes on from bar 23 at once

#### Scenario: Repeating
- **WHEN** "Repeat" is on and playback started in the middle
- **THEN** it goes back to the first shown bar at the end

#### Scenario: Keyboard
- **WHEN** a bar is chosen in the player and "From here" is pressed
- **THEN** the sound starts at that bar and does not stop at its end

#### Scenario: A turned phone
- **WHEN** the bars are laid out again for a new width
- **THEN** a tap plays the bar that now stands there

### Requirement: The music gets the room
On a laptop the notation page SHALL give the music more than half of the window's height when it opens. What stands around it SHALL keep to single lines, and controls that lose a visible word for this SHALL keep their full name for screen readers. Stopping by hand SHALL leave the bar ready to go on from.

#### Scenario: On a laptop
- **WHEN** the notation of a song with many sections opens in a window of 1280 by 800
- **THEN** its name and facts share one line, its sections one line that slides sideways, its playback controls one line, and the music has more than half of the height

#### Scenario: Stopping and going on
- **WHEN** the musician stops playback in bar 12 and presses "From here"
- **THEN** it goes on from bar 12

#### Scenario: On paper
- **WHEN** the shown bars are printed
- **THEN** the pages keep the margins of a sheet of music

### Requirement: The score can be played from the screen
The notation page SHALL offer a view with only the music and its player. In it, page turns by key, pedal or button SHALL move by whole lines of music, and the screen SHALL be kept on where the browser allows it; where it does not, the view SHALL say so. Leaving SHALL bring the page back at the same bars. The view SHALL work in browsers without a full screen or a way to keep the screen on.

#### Scenario: Turning a page
- **WHEN** two and a half lines of music fit in the window and the musician presses the right arrow or a pedal
- **THEN** the third line stands whole at the top, and the left arrow brings the first two back

#### Scenario: A line taller than the window
- **WHEN** one line of a full score is taller than the window
- **THEN** each turn shows its next part, and the next line starts at the top

#### Scenario: Turning ahead of the recording
- **WHEN** the musician turns a page while music plays
- **THEN** the page stays there and does not follow the playing bar until the next Play

#### Scenario: Leaving
- **WHEN** the musician presses Escape or "Leave" at bar 23
- **THEN** the page with its choices is back, bar 23 is still in view, and the keyboard focus is on "Full screen"

#### Scenario: A tablet without keys
- **WHEN** the musician presses the arrow to the right in the player
- **THEN** the page turns as with the right arrow key

#### Scenario: The screen cannot be kept on
- **WHEN** the browser refuses to keep the screen on
- **THEN** the view says for a few seconds that the screen may go dark and what helps, and not again until the page is opened anew

### Requirement: A downloaded score carries the song's name
A downloaded MusicXML or MIDI file SHALL hold the name of the song, and every downloaded file SHALL be named after it, with the part, the instrument it is written for, and "original prediction" where they apply. The name SHALL be that of the song in the library with the label of the version, or else that of the recording. The name of the file SHALL be one that Windows, macOS and Linux can store, and SHALL keep accents and other scripts for programs that can read them.

#### Scenario: Opening in a notation program
- **WHEN** "Fast One" is downloaded as MusicXML
- **THEN** the file is `Fast One.musicxml` and its work title is "Fast One"

#### Scenario: A part for an instrument
- **WHEN** the melody of a version labelled "live" of "Midnight Train" is downloaded for a trumpet
- **THEN** the file is named `Midnight Train (live) - Melody - for Trumpet in B♭.musicxml`

#### Scenario: A name that is not a file name
- **WHEN** a song is called "AC/DC: What?"
- **THEN** the file is `AC DC What.musicxml`, and the title inside keeps every sign

#### Scenario: Renamed later
- **WHEN** a recording is filed under a song after its score was drafted
- **THEN** the next download has the song's name, without drafting again

### Requirement: A phone can go over a passage
On a phone the player SHALL offer to repeat the shown bars. The page SHALL follow the music there without offering a choice, until the musician scrolls. The player SHALL keep to two lines on phones at least 360 pixels wide, also in full screen.

#### Scenario: Practising a section on a phone
- **WHEN** the musician chooses a section, turns on "Repeat" and presses "Play"
- **THEN** the section goes round until "Stop" is pressed

#### Scenario: Follow was turned off on a wider window
- **WHEN** the same browser window is as narrow as a phone and "Play" is pressed
- **THEN** the page follows the music

### Requirement: A sheet for every player from one press
A score with two or more parts SHALL offer to print all of them at once, for the bars that are shown and on the chosen paper. Each part SHALL start on a page of its own, under the title of the song and the name of the part. When a part cannot be laid out, or the score changes meanwhile, nothing SHALL be printed and a message SHALL say so.

#### Scenario: Before a rehearsal
- **WHEN** a score has a melody, an accompaniment, a bass and a drum part and the musician chooses "Print every part"
- **THEN** one print dialog opens with four titled sheets, and "Save as PDF" keeps them in one file

#### Scenario: A clarinet plays the melody
- **WHEN** the melody is shown written for clarinet and every part is printed
- **THEN** the melody is printed for clarinet and says so, and the other parts are as they sound

#### Scenario: A score with a single part
- **WHEN** the score has only one part
- **THEN** only "Print or save as PDF" is offered

### Requirement: A song opens whole
The notation page SHALL open with all bars of a score of up to 400 bars, and SHALL play and print them all. A longer score SHALL open with its first 400 bars and SHALL say which bars of how many are shown.

#### Scenario: A song of five and a half minutes
- **WHEN** the musician opens the notation of a score of 162 bars
- **THEN** bars 1 to 162 are drawn, can be played to the end, and are printed in one go

#### Scenario: A song with more notes than the page can draw
- **WHEN** a score of 888 bars holds more notes than the page can draw at once
- **THEN** its first 400 bars are shown, and only a choice of bars that is too dense by itself is refused, with the advice to choose fewer bars or one part

### Requirement: An accompaniment is divided between two hands
Where the accompaniment is written on two staves, each note SHALL stand on the staff of the hand that a pianist would likely take it with. A chord that fits in one hand SHALL mostly stay in one, no hand SHALL be asked to reach further than an octave where the other can take a note, and the hands SHALL not jump from note to note. The saved score and the MIDI file SHALL NOT change.

#### Scenario: A chord across middle C
- **WHEN** the accompaniment plays G3, B flat 3 and D4 over a low G
- **THEN** the chord stands on the upper staff and the low G on the lower one

#### Scenario: A figure that dips below middle C
- **WHEN** a figure of the right hand touches single notes below middle C
- **THEN** it stays on the upper staff

#### Scenario: A score drafted before
- **WHEN** a score saved by an earlier version is opened or downloaded
- **THEN** its accompaniment is divided the same way, and it is not marked out of date for it

### Requirement: Doubtful notes are grey on the notation page
The notation page SHALL draw notes that are still doubtful with grey noteheads, and chord symbols that are still doubtful in grey with a question mark, and SHALL say in words what the grey means and how many of both there are in the part and the bars shown. The musician SHALL be able to turn the grey off, and the browser SHALL remember it. What the musician changed or confirmed SHALL be black. Printed pages and downloads SHALL be all black, without question marks.

#### Scenario: Read a real recording
- **WHEN** a draft with 124 doubtful notes is opened in the notation page
- **THEN** those notes are grey, and a checked box reads "Doubtful in grey: 124 notes"

#### Scenario: One part of the score
- **WHEN** the bass part has 20 of the 274 doubtful notes and is shown alone
- **THEN** the box reads "Doubtful in grey: 20 notes"

#### Scenario: A chord that may be another one
- **WHEN** the score has a doubtful Am on beat 1 of a bar
- **THEN** the page shows a grey "Am?" there, and a black "Am" once the musician says that it is right

#### Scenario: A clean page
- **WHEN** the musician unchecks the box and opens the page again later
- **THEN** all notes and chords are black

#### Scenario: Print it
- **WHEN** the musician prints the page while the grey is on
- **THEN** all notes and chords on the paper are black

#### Scenario: Nothing doubtful
- **WHEN** no note and no chord of a score is doubtful
- **THEN** the page has no such box

### Requirement: Printed pages are filled and stay in order
Printed music SHALL use the paper within its margins, and all pages of a sheet SHALL have staves of one size. The music MAY be printed smaller, down to staves of 5 mm, where this saves clearly more of the pages than it takes from the size. A sheet of several pages SHALL name the song, what is on it and the page at the foot of each. No control of the screen SHALL be printed.

#### Scenario: One line too many
- **WHEN** a drum part would need a second page for its last line
- **THEN** it is printed slightly smaller on one page

#### Scenario: A long score
- **WHEN** smaller notes would save one page of twelve
- **THEN** the notes keep their size

#### Scenario: Loose sheets
- **WHEN** a full score takes three pages
- **THEN** each says which of the three it is

### Requirement: Printing is found from the top of the notation
The notation page SHALL lead to printing and the downloads from above the music, without a scroll through the whole score.

#### Scenario: A song of 48 bars
- **WHEN** the musician opens the notation and wants it on paper
- **THEN** one press above the music leads to the paper size, the print buttons and the downloads

### Requirement: Printed notes keep their heads
Printed music SHALL be black, and each note SHALL keep the shape of its head: crosses for cymbals and hi-hat, and triangles for drums that could not be told apart. A score with such triangles SHALL say what they mean in a few words above its first bar.

#### Scenario: A full score with grey notes on the screen
- **WHEN** the musician prints a full score while doubtful notes are shown in grey
- **THEN** the printed notes are black and the hi-hat still has crosses

#### Scenario: What a triangle means
- **WHEN** a drum part holds a hit that could not be told apart
- **THEN** its first bar says "Triangle: unknown drum", clear of the notes beside it

### Requirement: Parts have plain names
Exported and shown parts SHALL be named as musicians name them, the same on the page, in MusicXML and in MIDI, without terms of the program. An accompaniment that is reduced SHALL be labelled a reduction. The MusicXML file SHALL say once, where notation programs show it, that the music is a draft to check against the recording, and each printed sheet SHALL say in its heading that it is a draft.

#### Scenario: A full score opened in a notation program
- **WHEN** a musician opens the MusicXML file of a song with a melody, a bass with tablature and drums
- **THEN** the parts are called Melody, Bass and Drum kit, and the draft note stands under the title

#### Scenario: A score drafted before
- **WHEN** a score saved with the earlier names is downloaded
- **THEN** its parts have the plain names without drafting again

#### Scenario: One part on paper
- **WHEN** the musician prints the drum part alone
- **THEN** the heading says that it is a draft

### Requirement: A split chord stays a chord
Where a chord has to be written in several tied pieces, as when it is held into or out of a triplet, every piece in the MusicXML SHALL hold all its notes with one length, and each note SHALL be tied to itself in the next piece.

#### Scenario: A chord held into a triplet
- **WHEN** a chord of three notes sounds from beat 1 to the last third of beat 2, where another note completes the triplet
- **THEN** the file holds the three notes for beat 1 and again for two thirds of beat 2, tied, and no note twice in a chord

#### Scenario: Read by a notation program
- **WHEN** MuseScore opens the downloaded MusicXML
- **THEN** every written note and drum hit is there at its place and pitch, and no other

### Requirement: Music ends with a final barline
Every part in the MusicXML and on the notation page SHALL end with a final barline, and no other bar SHALL have one.

#### Scenario: A separate part
- **WHEN** a musician downloads the drum part of a song
- **THEN** its last bar closes with a thin and a thick line, and the bars before it with a plain one

#### Scenario: The notation page
- **WHEN** a song is shown to its end on the notation page
- **THEN** every staff of the last bar closes with the final barline

### Requirement: The MIDI file marks the sections
The MIDI file SHALL have a marker at the bar line where each section of the score starts, with the text that the MusicXML shows there. A score without sections SHALL have no marker.

#### Scenario: A named chorus
- **WHEN** the musician names the section at bar 29 "Chorus" and downloads the MIDI file
- **THEN** the file has a marker "Chorus" at the start of bar 29

#### Scenario: The original prediction
- **WHEN** the musician downloads the original prediction of the same score
- **THEN** the marker at bar 29 has the letter that PopEx gave the section

#### Scenario: After a shorter bar
- **WHEN** a bar before the section has fewer beats than the others
- **THEN** the marker still lies on the bar line where the section starts

### Requirement: Prints alike in every browser
Printing SHALL use as many sheets of paper as pages were laid out, in browsers built on Chromium, Firefox and WebKit, with the margins of the printer as well as with those of the page. On every sheet the title and the name of the part SHALL stand clear of each other.

#### Scenario: Every part from Safari
- **WHEN** a musician prints the four parts of a short song from a WebKit browser that keeps the printer's margins
- **THEN** four sheets come out, none of them empty, each with the title above the name of the part

#### Scenario: Other browsers keep their page
- **WHEN** the same song is printed from Firefox or a Chromium browser
- **THEN** the pages have the full height within margins of 10 mm

### Requirement: Every way to print gives the same pages
Printing with the keyboard or the browser's menu SHALL give the same laid-out pages as the page's own button, for the part, the bars and the paper that are chosen at that moment. If the pages cannot be laid out, the music as shown SHALL be printed within the width of the paper, below its title.

#### Scenario: Ctrl+P
- **WHEN** the musician opens the notation of an 87-bar score and presses Ctrl+P
- **THEN** the first page holds the title and the first systems, no page is empty, and no system is cut

#### Scenario: Another choice after printing
- **WHEN** the musician has printed on A4, then chooses US Letter and another part, and presses Ctrl+P
- **THEN** that part is printed on Letter pages

#### Scenario: Every part
- **WHEN** the musician presses "Print every part"
- **THEN** the sheets of all parts are printed, not only the part that is shown

### Requirement: The sheet names the song and who it is by
The notation page and every printed sheet SHALL call the song what its downloads are called, and SHALL say who it is by where that is known: the credits of the song in the library, or else the artist in the uploaded file. The MusicXML file SHALL hold the same as its artist. The channel of a video SHALL NOT be given as the artist, and nobody SHALL be called a composer on that ground.

#### Scenario: A song in the library
- **WHEN** a recording called "03 Track 3" is filed as version "live" of "Midnight Train" by "Night Owls", and its notation is printed
- **THEN** the page and the sheet are headed "Midnight Train (live)" and say "Night Owls"

#### Scenario: An uploaded file
- **WHEN** a recording in no song came from a file whose artist is "The Test Band"
- **THEN** its page, its printed sheets and its MusicXML file say "The Test Band"

#### Scenario: Nobody is known
- **WHEN** a recording in no song came from a video link
- **THEN** its sheet has the title alone

### Requirement: Every staff has something to read
A score SHALL have no staff that holds only rests from the first bar to the last because the program needs a place for tempo or chord symbols. These, the section letters and the capo SHALL stand above the first part that has notes. Chord symbols SHALL NOT stand above the drums in the full score: where the drums are the only part, they SHALL have a staff called "Chords".

#### Scenario: Bass and drums
- **WHEN** a song has a bass with tablature, drums and chord symbols, and no melody
- **THEN** its score has the parts Bass and Drum kit, and tempo and chord symbols stand above the bass

#### Scenario: Drums and chords
- **WHEN** a song has drums and chord symbols, and no other notes
- **THEN** its score has a staff "Chords" above the drum kit

#### Scenario: Drums alone
- **WHEN** a song has drums only and no chord symbols
- **THEN** its score has the drum kit alone, with the tempo

### Requirement: The page shows the key signature of the file
The notation page and its printed sheets SHALL show the same key signature as the MusicXML file on every staff with pitches, whatever the name of the key, also after a key change and in a part written for a transposing instrument.

#### Scenario: A song in Dorian
- **WHEN** a score in F Dorian is opened or printed
- **THEN** three flats stand at the start of every line of its pitched staves

#### Scenario: From a later bar
- **WHEN** only bars 20 to 30 of that score are shown
- **THEN** the three flats stand at their start too

### Requirement: Chord symbols look like printed music
The notation page and its printed sheets SHALL draw chord symbols, and the chord shapes for a capo, with flat and sharp signs instead of letters and number signs, and SHALL otherwise write a chord as it is written in the score. Files SHALL NOT change.

#### Scenario: A chord on a flat
- **WHEN** a score with the chords Bb7, F#m7b5 and Eb6 is shown or printed
- **THEN** they read B♭7, F♯m7♭5 and E♭6

#### Scenario: A chord without a name in MusicXML
- **WHEN** the musician writes C7b9 over a bar
- **THEN** it reads C7♭9

#### Scenario: Other words
- **WHEN** a sheet says "Swing" or "Capo 2"
- **THEN** these words are not changed

### Requirement: The size of the music fits what is shown
The notation SHALL start a score of several parts in the small size and a single part in the normal size, and on a phone everything in the small size. A size the musician chooses SHALL stay on this device, for single parts and for full scores each. The size of printed sheets SHALL NOT depend on it.

#### Scenario: A full score on a tablet
- **WHEN** the musician opens the full score of a band on an upright tablet
- **THEN** most lines hold about four bars, and a page in full screen shows at least two lines

#### Scenario: From the score to a part
- **WHEN** the musician then chooses the bass part
- **THEN** it is drawn in the normal size, and the full score is small again when it is chosen again

#### Scenario: A chosen size
- **WHEN** the musician has chosen "Large" for one part and opens another song later
- **THEN** its parts are drawn large, and its full score in the size that full scores had

### Requirement: The densest score can be exported
Every score within the limits for notes and drum hits SHALL be written to MusicXML, and the notation page SHALL be able to read it.

#### Scenario: Half an hour of dense music
- **WHEN** a recording of half an hour has as many notes as PopEx keeps
- **THEN** its score is saved, opens on the notation page and can be downloaded

### Requirement: Techniques in the MusicXML file
The system SHALL write the musician's playing techniques into the MusicXML file as its technical marks, each once per note even when the note is split into tied ones, and SHALL leave the MIDI file unchanged by them.

#### Scenario: A tapped note held over a beat
- **WHEN** a tapped note is written as several tied notes and hammered on to the next
- **THEN** the tap stands at the first of them and the hammer-on starts at the last

### Requirement: Every part opens alone
Each part of a score SHALL open, print and download alone, whatever signs the musician wrote in this part or another one.

#### Scenario: The melody of a song with a hammer-on in the bass
- **WHEN** a bass note has a hammer-on and the musician opens the melody alone
- **THEN** the melody is shown and can be downloaded as MusicXML

### Requirement: A stray note does not stop a part
A line written for an instrument SHALL be shown and downloaded also when single notes lie so far from the rest that they cannot be written after the line was moved. Each of them SHALL be written in the nearest octave that can be.

#### Scenario: A bass note in a high melody for trombone
- **WHEN** a high melody is moved down two octaves for a trombone, and one note of it is a low bass note
- **THEN** the part is shown, and only that note is written in another octave than the move gives

### Requirement: The bass part for other instruments
The musician SHALL be able to have the bass part written for another instrument, such as a double bass, a tuba or a bass clarinet, on the notation page, in print and as MusicXML. It SHALL then have its notes alone, without a TAB. The choice for the bass part SHALL be remembered apart from the one for other lines.

#### Scenario: A tuba player
- **WHEN** the musician shows the bass part and chooses Tuba
- **THEN** the part has one staff in the bass clef, without a TAB, and can be printed and downloaded

#### Scenario: Hammered on
- **WHEN** a bass note is hammered on to the next and the part is written for a cello
- **THEN** the two notes are slurred

#### Scenario: A saxophone for the melody
- **WHEN** the musician chose an alto saxophone for the melody and then shows the bass part
- **THEN** the bass part has its TAB

### Requirement: One bar repeats
With Repeat on, playing one bar alone on the notation page SHALL go round that bar until playback is stopped or Repeat is switched off.

#### Scenario: A hard bar
- **WHEN** Repeat is on and the musician plays only bar 12
- **THEN** bar 12 starts again at its end, and the rest of the music stays on the page

#### Scenario: Repeat is switched off meanwhile
- **WHEN** Repeat is switched off while bar 12 goes round
- **THEN** playback stops at the end of the bar

### Requirement: A repeated passage can get faster
While Repeat is on, the player of the notation page SHALL offer to play what repeats 5% faster each time round, from the chosen speed up to full speed and at the same pitch. The speed shown SHALL follow, and a speed chosen meanwhile SHALL be where the next round goes on from. While Repeat is off, the choice SHALL not be shown.

#### Scenario: From slow to full speed
- **WHEN** the musician repeats bars 9 to 12 at 80% with "Faster each time" on
- **THEN** they play at 80, 85, 90, 95 and 100%, and then stay at 100%

#### Scenario: Too fast
- **WHEN** the musician goes back to 70% during a round
- **THEN** the round goes on at 70% and the next one plays at 75%

#### Scenario: Nothing repeats
- **WHEN** Repeat is off
- **THEN** the player does not show the choice
