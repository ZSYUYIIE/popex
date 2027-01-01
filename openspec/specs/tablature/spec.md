# tablature Specification

## Purpose

Suggests playable guitar and bass fingerings as a layer separate from pitch, so that fretted players can read tablature beside standard notation.

## Requirements

### Requirement: Bass tablature by default
The score SHALL finger the separated bass line, or the full mix's lowest line when there are no stems, as bass tablature in standard tuning unless the musician has chosen another tuning, and say which line it fingered.

#### Scenario: Recording without stems
- **WHEN** a recording without stems is drafted
- **THEN** bass tablature fingers the full mix's lowest line and the score says so

### Requirement: Guitar tablature only by choice
Guitar tablature SHALL be written only for a line the musician chooses, labelled as a fingering suggestion, never as a detected guitar part.

#### Scenario: Choose a guitar line
- **WHEN** the musician chooses the accompaniment line for guitar and drafts again
- **THEN** that line gets a standard staff and a TAB staff, with every note appearing once in the score

### Requirement: Honest fingering
Notes outside the instrument's range or without a playable position SHALL be marked `out_of_range` or `unplayable`, never dropped or transposed.

#### Scenario: Note below the bass range
- **WHEN** a bass-line note is below the instrument's lowest string
- **THEN** it keeps its pitch and is marked outside the range

### Requirement: Chosen tuning
The musician SHALL be able to choose a tuning for each fretted instrument from a fixed list, and fingering, validation, corrections and the MusicXML TAB staff SHALL all use that tuning. PopEx SHALL NOT claim to detect the tuning.

#### Scenario: Five-string bass
- **WHEN** the musician chooses the 5-string (B E A D G) bass tuning and rebuilds a score whose bass line plays C1
- **THEN** the C1 is fingered on string 5, fret 1, instead of being marked outside the range
- **AND** the MusicXML bass TAB staff has five lines tuned B0 E1 A1 D2 G2

#### Scenario: Standard tuning stays unchanged
- **WHEN** both instruments are left in standard tuning
- **THEN** the saved request, the score fingerprint and every score saved earlier are unchanged

#### Scenario: Changing the tuning marks the score out of date
- **WHEN** the musician changes a tuning after a score was built
- **THEN** the score is shown as out of date until it is rebuilt with the new tuning

#### Scenario: A band tuned to drop C
- **WHEN** the musician opens the tunings of bass and guitar
- **THEN** both offer Drop C, and a low C on either is the open lowest string

### Requirement: Guitar capo
The musician SHALL be able to place a capo on guitar frets 1 to 9. Guitar tablature SHALL then count frets from the capo, using strings raised by the capo's fret, and the MusicXML SHALL tune the TAB staff to those strings and mark the capo's fret. PopEx SHALL NOT claim to detect a capo.

#### Scenario: Capo on fret 2
- **WHEN** the musician puts a capo on fret 2 and rebuilds, and the guitar line plays D4
- **THEN** D4 is fingered on string 2, fret 1 (B3 raised to C#4, plus one fret)
- **AND** the MusicXML guitar TAB staff's lowest line is tuned to F#2 and the part is marked "Capo 2"

#### Scenario: No capo is unchanged
- **WHEN** the capo is left at "No capo"
- **THEN** the saved request and score fingerprint are the same as without the choice

#### Scenario: Bass takes no capo
- **WHEN** a request puts a capo on bass
- **THEN** it is rejected

### Requirement: Tablature settings say what they are
The review SHALL show one line for each instrument that can have tablature, with its line, tuning and capo as they are chosen now, and its settings under it when opened. The settings SHALL offer the lines this draft has, and keep showing an earlier choice this draft lacks. When the saved score was written with other tablature than is chosen now, drafting again SHALL be offered in the same place.

#### Scenario: Reading the settings
- **WHEN** the guitar follows the melody in DADGAD with a capo on fret 2
- **THEN** its line says "Melody, DADGAD, capo 2" without being opened

#### Scenario: A capo without tablature
- **WHEN** a capo is chosen and no guitar tablature
- **THEN** the line says so, because the chord shapes change

#### Scenario: Using a new choice
- **WHEN** the musician chooses a line for the guitar
- **THEN** "Draft again" stands under the instruments, and after it the score has guitar tablature

### Requirement: The hand gets to every fret in time
Fingering SHALL weigh how much time the hand has between two chords. Where it cannot get to a note far from its position and back in time, the highest or the lowest note of the chord, or a single note, SHALL stay without a fret, marked `unplayable`, and the rest SHALL be fingered where the hand is. It SHALL keep its place on the standard staff. With enough time every note in range that fits a chord shape SHALL get a fret.

#### Scenario: One high note between chords in a hurry
- **WHEN** chords at fret 3 sound on every eighth and one of them is a single note at fret 17
- **THEN** that note has no fret, the chords stay at fret 3, and the review counts it

#### Scenario: The same with time to move
- **WHEN** two seconds lie before and after the high note
- **THEN** it is fingered at fret 17

#### Scenario: A run up the neck
- **WHEN** a line climbs step by step from the open strings to fret 17 in sixteenths
- **THEN** every note has a fret

#### Scenario: Older scores with a guitar line
- **WHEN** a score with a guitar line was built by score-pipeline-v54 or earlier and no other reason applies
- **THEN** it is marked out of date with the reason `guitar-reach` and stays readable

### Requirement: A tuning that reaches the notes is named
When notes of a tablature line have no place on the strings, the review SHALL name the nearest tuning of the list in which at least three of them, and at least half, would have one, and how many would still have none. It SHALL leave the choice to the musician and SHALL NOT say that the recording is tuned that way.

#### Scenario: Low D on a bass in standard tuning
- **WHEN** a bass line has eight notes on the D below the lowest string and is fingered in standard tuning
- **THEN** the review says that all of them would have a place in Drop D, to be chosen under Tablature if the bass is tuned that way

#### Scenario: One stray note
- **WHEN** only one note lies below the lowest string
- **THEN** the review says so and names no other tuning

### Requirement: Instruments with more strings
The musician SHALL be able to choose a 7-string guitar, in standard tuning or with its lowest string dropped to A, an 8-string guitar, also with its lowest string dropped to E, and a 5-string or 6-string bass. Fingering, corrections and the MusicXML TAB staff SHALL use all its strings. A hint about notes without a place SHALL name such an instrument only when each string more gives at least three more low notes a place than another tuning of the strings chosen now.

#### Scenario: A seven-string guitar
- **WHEN** the musician chooses the 7-string guitar and the guitar line plays a low B
- **THEN** it is the open seventh string, and the TAB staff has seven lines

#### Scenario: A song in drop C with stray notes
- **WHEN** many notes of the guitar line are a low C and one or two lie below
- **THEN** the hint names Drop C, not a guitar with seven strings

#### Scenario: The seventh string by hand
- **WHEN** the musician moves a note to string 7 or copies a bar that uses it
- **THEN** the correction is saved and the TAB shows the note there

#### Scenario: An eight-string guitar
- **WHEN** the musician chooses the 8-string guitar and the guitar line plays a low F#
- **THEN** it is the open eighth string, and the TAB staff has eight lines

### Requirement: Notes keep their string while they sound
Fingering SHALL weigh the loss of a note that is cut off by a later one on its string against the way of the hand, and SHALL use another string where that is easy to reach. The same note struck again and an overlap of up to a tenth of a second SHALL NOT count.

#### Scenario: A broken chord
- **WHEN** the notes of an E flat chord are played one after another and all last to the end of the bar
- **THEN** each has a string of its own, within reach of one hand

#### Scenario: The same notes, each ending with the next
- **WHEN** none of them lasts
- **THEN** two may lie on one string, in a lower position

#### Scenario: Older scores with a guitar line
- **WHEN** a score with a guitar line was built by score-pipeline-v69 or earlier and no other reason applies
- **THEN** it is marked out of date with the reason `ringing-notes` and stays readable

### Requirement: The strings are chosen beside the TAB
While a part with TAB is shown, the notation page SHALL offer the tunings of its instrument. Choosing one SHALL write the score again with that tuning, keep every other choice and show the result. When notes of the part have no place on the strings, the page SHALL say how many above the music and, when another tuning has a place for them, SHALL name it and offer to use it with one press. If writing fails, it SHALL say why and leave the score as it is.

#### Scenario: Low D on a bass in standard tuning
- **WHEN** the bass part has 40 notes below the E string and is shown
- **THEN** the page says that 40 notes have no place on these strings and that in Drop D all of them have one
- **AND** one press writes the TAB for Drop D, after which every note has a number and the line is gone

#### Scenario: A part without strings
- **WHEN** the melody or the full score is shown
- **THEN** no tuning is offered

#### Scenario: Another step is running
- **WHEN** the score cannot be written now
- **THEN** the page says so, and the tuning on the page is again the one the TAB is written for

### Requirement: A guitarist can choose a capo on the notation page
The notation page SHALL offer No capo and frets 1 to 9 wherever the score or part carries guitar TAB or can display guitar chord shapes. It SHALL show the capo of the saved score. A change SHALL keep the other tablature choices, write the score again and return to the same part and bars.

#### Scenario: Playing from guitar TAB
- **WHEN** the musician chooses fret 2 beside Tuning while reading bars 5 to 8 of the guitar part
- **THEN** the same bars show the TAB counted from fret 2 and the chord shapes for that capo
- **AND** the full score also offers that capo

#### Scenario: Playing from chord symbols alone
- **WHEN** there is no guitar TAB and the only chords change within a bar
- **THEN** the musician can choose a capo for their shapes and remove it again without adding a guitar line

#### Scenario: No guitar markings
- **WHEN** the musician reads a drum part, a line written for a different instrument or a part whose shapes appear on a separate guitar TAB
- **THEN** no capo is offered

#### Scenario: The score cannot be written
- **WHEN** a capo change fails to rebuild the score
- **THEN** the page explains the failure and keeps the displayed music and its previous capo selection

### Requirement: Playing techniques are written by the musician
The system SHALL let a musician say how a note of a guitar or bass part is played (tapped, palm muted, muted, harmonic, vibrato, half or full bend) and how it goes on to the next note of its string (hammer-on or pull-off, slide). It SHALL keep these apart from the predictions and SHALL NOT claim to have heard them.

#### Scenario: A tapped note pulled off
- **WHEN** the musician marks a note as tapped and joined to a lower fret that follows on its string
- **THEN** the TAB shows a tap and a pull-off, and one undo takes back the last mark

#### Scenario: A palm-muted riff
- **WHEN** the musician chooses several notes and marks them as palm muted
- **THEN** all of them are marked in one step

#### Scenario: Nothing to join
- **WHEN** no other fret follows soon after on the string of a note
- **THEN** a hammer-on, pull-off or slide is refused and the score stays as it is

#### Scenario: Copied bars
- **WHEN** a bar of a fretted line is copied to other bars
- **THEN** its techniques are copied with the notes

### Requirement: Joined notes follow the strings
When a line gets or loses a tablature after the musician wrote how its notes are played, the system SHALL keep every sign that still fits. A slur SHALL become a hammer-on or pull-off where another fret follows on the same string, and a hammer-on or pull-off SHALL become a slur without strings. What does not fit SHALL be left out of the score without losing the other sign of the note, and the saved correction SHALL stay unchanged.

#### Scenario: A slurred melody gets a guitar TAB
- **WHEN** the musician slurs an accented note of the melody and then chooses a guitar TAB for it
- **THEN** the note keeps its accent, and is joined by a hammer-on or pull-off if the next note is on the same string

#### Scenario: Nothing fits
- **WHEN** a correction only says that a note is tapped and the line has no TAB any more
- **THEN** the correction is listed as not applicable with its reason
