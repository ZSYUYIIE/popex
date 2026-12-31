# song-library Specification

## Purpose

Keeps different recordings of the same song apart but together: files them under a song and an arrangement, and compares the versions side by side.

## Requirements

### Requirement: Song, arrangement and version
Recordings SHALL be filed privately as Composition, then Arrangement, then Recording version, with a version label and kind (studio, live, acoustic, concert, cover, remix, radio edit, other). The library SHALL suggest the song from the recording's name, and the credits from that name or the artist in an uploaded file.

#### Scenario: File a live version
- **WHEN** the musician files a recording named "Song – Live at X"
- **THEN** it is suggested under the song "Song" with the kind live, and it keeps its own analysis and score

#### Scenario: The file knows the artist
- **WHEN** the musician files an uploaded recording called "Quiet Harbour", whose file names "The Test Band" as its artist
- **THEN** the form starts with the song "Quiet Harbour" and the credits "The Test Band"

#### Scenario: The channel of a video
- **WHEN** the recording came from a video link
- **THEN** the name of the channel is not suggested as the credits

### Requirement: Versions are never merged
Each version's analysis, transcription and score SHALL stay separate, and a comparison SHALL be built from each version's own artifacts.

#### Scenario: Compare two versions
- **WHEN** the musician compares a studio and a live version
- **THEN** the comparison lists each version's tempo, key, meter, bars, chords unique to it and section sequence, without merging their parts

#### Scenario: Only one version is drafted
- **WHEN** the other versions have no draft yet
- **THEN** the comparison says that there is no other draft to compare its chords with, and calls none of them special

### Requirement: Versions show the tempo of their score
The library and the comparison SHALL show the tempo a version's score is written in, counted in the beats of its time signature. A version without a score SHALL show the first estimate and mark it as one.

#### Scenario: The score settled on another tempo
- **WHEN** the analysis estimated 160 and the score is written at 80
- **THEN** the library and the comparison show 80

#### Scenario: No score yet
- **WHEN** a recording is analysed but not drafted
- **THEN** its tempo is shown as "about 101 BPM"

#### Scenario: Scores saved earlier
- **WHEN** the app starts with a score saved before its tempo was recorded
- **THEN** the tempo is read from the score, and the recording does not count as changed

### Requirement: The start page opens on the latest score
Once a recording has a draft score, the top of the start page SHALL name the latest one with its key, tempo, time signature and length, and SHALL offer to open its notation and to review it. Without a score the page SHALL introduce PopEx. The links to the parts of the page SHALL be available at every width.

#### Scenario: Coming back
- **WHEN** a musician opens PopEx after drafting a song
- **THEN** the title of that song and "Open notation" are at the top without scrolling

#### Scenario: On a phone
- **WHEN** the page is opened on a narrow screen
- **THEN** the links to add, recordings, library and how it works are shown and are at least 44 pixels high

#### Scenario: Two chords in a bar
- **WHEN** versions of a song are compared
- **THEN** both chords of a bar with two chords are counted

### Requirement: Versions show the key of their score
The library and the comparison SHALL say the key of a version as its card does: by name when it is clear, otherwise by its sharps or flats, or that no key is clear. A key the musician chose and a change of key SHALL be said in the comparison. The first estimate SHALL be shown only for a version without a score, and marked as rough.

#### Scenario: The home note is not sure
- **WHEN** a score has five sharps, its home note is unsure, and the first estimate was F# major
- **THEN** the library and the comparison say "5 sharps" and do not mention F# major

#### Scenario: No score yet
- **WHEN** a recording is analysed but not drafted
- **THEN** its key is shown as a rough estimate

#### Scenario: Scores saved earlier
- **WHEN** the app starts with a score whose key in words was not recorded
- **THEN** the key is read from the score, and the recording does not count as changed

### Requirement: Versions stand side by side on every screen
The comparison SHALL show at least two versions beside each other from a width of 320 pixels on, with what is compared readable at once. Further versions SHALL be reached by scrolling the table alone. It SHALL remain a table with named rows and columns for screen readers, in a musician's words.

#### Scenario: Two versions on a phone
- **WHEN** the musician compares two versions on a screen 390 pixels wide
- **THEN** the tempo, key and chords of both stand beside each other without scrolling sideways

### Requirement: Versions in different keys are compared by the place of their chords
Where two versions are in different keys and the distance is sure, the comparison SHALL say how many semitones a version is higher or lower than the first drafted one, and SHALL compare their chords by their place in the key and say so. Where the distance is not sure, it SHALL claim none and compare the chords by what sounds. Chords SHALL be shown as their own score writes them, and no score SHALL be changed.

#### Scenario: A live version two semitones lower
- **WHEN** the studio version uses C, G, Am and F and the live version Bb, F, Gm, Eb and Ab
- **THEN** the live version is "2 semitones lower", and only its Ab is a chord of this version alone

#### Scenario: The chords do not say it clearly
- **WHEN** a version has only two different chords, or its key signature is another distance away than its chords
- **THEN** no distance is said, and the chords are compared as they sound

#### Scenario: The same chord by two names
- **WHEN** one version writes F# and the other Gb
- **THEN** neither counts as a chord of one version alone

### Requirement: Versions are compared bar by bar
The comparison SHALL say for every later version which of its bars go with which of the first drafted one, what is extra or left out, and in which matched bars both write other chords, with links to these bars in each score. Bars SHALL be matched by what sounds in them, in one key where the distance is sure. Versions that do not match SHALL be named as such. No score SHALL be changed.

#### Scenario: A live version repeats a part
- **WHEN** a live version plays eight bars twice that the album has once
- **THEN** the comparison names eight bars as extra and matches the bars after them with their place in the album

#### Scenario: Another chord in the bridge
- **WHEN** both scores have a chord in a matched bar and no chord in common there
- **THEN** both chords are named with their bars, as a real difference or a mistake in one draft

#### Scenario: Another song in the same place
- **WHEN** a recording was filed under the wrong song
- **THEN** the comparison says that its bars could not be matched

### Requirement: Versions counted twice as fast are compared
Where one draft counts a song twice as fast as the other, the comparison SHALL match two of its bars with one bar of the other, in the bar numbers of each score. It SHALL say which draft counts twice as fast and where to change that. It SHALL ask for a better match than between bars of the same length, and SHALL change no score.

#### Scenario: The live version is counted twice as fast
- **WHEN** the live draft has bars half as long as the album's and the same music
- **THEN** its bars 1 to 48 are shown as bars 1 to 24 of the album, and the live draft is named as counted twice as fast

#### Scenario: Another song with bars half as long
- **WHEN** a different song has bars half as long
- **THEN** joining its bars does not make it a match

### Requirement: A new version of a song is recognised by its sound
For a drafted recording in no song, PopEx SHALL say which other drafted recording is of the same song, with its song and the distance in semitones, by the notes of both drafts in any key. It SHALL say nothing when no recording is surely alike. It SHALL offer the song's title for the form, or to file both when neither is in a song, and SHALL NOT file, rename or merge anything by itself. The comparison SHALL run on this computer only.

#### Scenario: A file without a name
- **WHEN** "Track 07.wav" is drafted and "Evening Song" is in the library, two semitones higher
- **THEN** the recording says that it sounds like "Evening Song", but 2 semitones lower, and one press puts that title into the form

#### Scenario: A song the library does not have
- **WHEN** no draft is surely alike
- **THEN** no hint is given and the form keeps the guess from the name

#### Scenario: The first version is in no song either
- **WHEN** the recording that is alike is in no song yet
- **THEN** it is named, and one press adds both to the song in the form, the other with the version and label its own name suggests

#### Scenario: Only one of the two can be added
- **WHEN** the other recording cannot be filed
- **THEN** the page says which one was added and why the other was not

### Requirement: A version reads the same everywhere
The tempo of a version SHALL be the same whole number on its card, in the library, in the comparison and in its score, and so SHALL be the number of its drum hits. The kind of a version SHALL be left out where its label already says it. A song SHALL offer to compare versions only from two versions on.

#### Scenario: A tempo just below a half
- **WHEN** a score is written at 62.48 beats per minute
- **THEN** the card, the library, the comparison and the printed score all say 62

#### Scenario: A tempo kept by an earlier version of the app
- **WHEN** the app starts with a tempo kept as 62.5 for a score at 62.48
- **THEN** the library says 62, and the recording does not count as changed

#### Scenario: Drum hits on one place
- **WHEN** a score writes 660 drum hits, and 51 more were heard on places it writes already
- **THEN** the comparison counts 660, as the review does

#### Scenario: A label that says the kind
- **WHEN** a live version is labelled "Live in Osaka"
- **THEN** it is listed as "Live in Osaka", and a live version labelled "Osaka 2019" as "Osaka 2019 · Live"

#### Scenario: One version
- **WHEN** a song has one version
- **THEN** its button to compare versions cannot be pressed

### Requirement: Versions stand side by side in full
An open comparison SHALL take the width of the page, with columns of equal width for the versions. Two versions SHALL be seen whole on every screen that the page supports. Opening or closing a comparison SHALL NOT move the pressed button away from where it was pressed.

#### Scenario: Two versions on a laptop
- **WHEN** a musician opens the comparison of a song that shares its row with another song
- **THEN** both versions are seen whole, without scrolling sideways

#### Scenario: A song in the right column
- **WHEN** the song moves down a row to have the whole width
- **THEN** the button stays under the pointer, and pressing again closes the comparison

### Requirement: Two songs can share a title
When the title under which a recording is filed is in the library, the form SHALL ask which song is meant: each song of that name with its credits, or another one that is not in the library yet. The song with the same credits SHALL be suggested first. PopEx SHALL NOT create a second song of a name unless its credits tell it from the first. Where two songs share a title, lists SHALL name who they are by.

#### Scenario: Another artist's song of the same name
- **WHEN** the library has "Hello" by Ada Moss and the musician files "Hello" by Ben Hale as another one
- **THEN** the library has two songs called "Hello", and the recordings are not compared with each other

#### Scenario: A cover
- **WHEN** the musician leaves the choice at the song that is in the library
- **THEN** the recording becomes a version of that song, whoever plays it

#### Scenario: Nobody could tell them apart
- **WHEN** the musician adds another "Hello" without credits, or with the same ones
- **THEN** PopEx says that the song is in the library already and asks who the other one is by

#### Scenario: The next recording
- **WHEN** both songs are in the library and a recording is called "Ben Hale - Hello (Live)"
- **THEN** the song by Ben Hale is suggested

### Requirement: The library follows corrections
The library SHALL say the key and the sections of the corrected score of a version, as its comparison does. The predicted ones SHALL be kept and said again when the corrections are undone or reset. A correction to one version SHALL NOT change what is said about another. The page SHALL follow a correction without being reloaded.

#### Scenario: A section is started by hand
- **WHEN** the musician starts a third section in a version that had two
- **THEN** its row and an open comparison both show three sections, and the row of the other version stays as it was

#### Scenario: Undone
- **WHEN** the corrections of a version are undone or reset
- **THEN** its row says the predicted key and sections again

#### Scenario: Corrections that cannot be read
- **WHEN** the corrections of a version are damaged
- **THEN** the library still opens and says what was predicted
