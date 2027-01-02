# score-drafting Specification

## Purpose

Builds a saved, versioned, rehearsal-ready draft score for one recording version: bars that follow the recording, parts by source line, a drum part, key signature and sections.

## Requirements

### Requirement: One-action drafting
**Draft the score** SHALL run the remaining steps in order (separation when set up and allowed, transcription, interpretation, harmony, score), reuse steps that are already current, and show each step's progress. Optional steps may be skipped, each with a stated reason.

#### Scenario: Draft a new recording
- **WHEN** a recording is added
- **THEN** drafting starts straight away and ends with a saved draft score, or with a failed step that can be retried while earlier results remain

#### Scenario: Draft again after a change
- **WHEN** the musician drafts again after changing a choice (time signature or tablature line)
- **THEN** only the steps affected by that choice run again

#### Scenario: One list of steps
- **WHEN** a new recording is being worked on
- **THEN** one list shows every step from getting the audio ready to writing the score, the badge of the recording uses the words of the step at work, and no message names a tool

#### Scenario: Nothing to review yet
- **WHEN** the first draft of a recording is still being made
- **THEN** no review is offered until the score is there

### Requirement: Bars follow the recording
Bar lines SHALL come from the tracked beats, not one global tempo, with the meter (3/4, 4/4, 6/8) taken from where kick, snare and bass repeat. Without that evidence the meter comes from the analysis, or an announced 4/4 fallback is used.

#### Scenario: Drums mark 3/4
- **WHEN** the kick and snare repeat every three beats
- **THEN** the score has bars of three beats and says the bar length came from the drums and bass

#### Scenario: Musician chooses the time signature
- **WHEN** the musician chooses 3/4, 4/4, 6/8 or 12/8 under Time signature and drafts again
- **THEN** the score is written in that time signature, recorded as the musician's choice

### Requirement: Readable rhythm with stated limits
Each source line SHALL be written on eighths unless its notes show sixteenths. Clear swing, triplets, sextuplets and quarter-note triplets SHALL be written as such, and notes moved notably to fit the written rhythm SHALL be counted in warnings.

#### Scenario: Off-grid notes
- **WHEN** notes start more than 50 ms from the written grid
- **THEN** the score says how many note starts moved

### Requirement: Parts by source line
The score SHALL have one part per reliable source line (lead vocal or melody, accompaniment reduction on a grand staff, bass line in bass clef) plus a separate drum part of broad voices, and never claim instruments it did not detect.

#### Scenario: Accompaniment is a reduction
- **WHEN** the accompaniment stem or the middle of the full mix is written
- **THEN** it appears as an explicitly labelled reduction with at most four notes per staff, while the saved data keeps every note

### Requirement: Saved, fingerprinted drafts
Each saved score SHALL record the exact versions of the evidence it used and be flagged out of date, while staying readable, when that evidence or a later pipeline version would change it.

#### Scenario: Evidence changes
- **WHEN** harmony is re-run or a newer score version exists for a recording
- **THEN** the saved score is flagged out of date with a reason, and its downloads still work

### Requirement: Key signature follows the heard notes
The score's key signature SHALL use the notes the recording actually sounds. Two readings with the same tonal centre count as indistinguishable, and the usual one (Ionian, then Aeolian) is written, only when neither reading's own notes are heard above the transcription's background noise.

#### Scenario: The seventh degree is heard
- **WHEN** a song centred on G sounds F natural clearly and never F sharp
- **THEN** the score is written with no sharps or flats (G Mixolydian, the notes of C major), not with G major's F sharp

#### Scenario: The seventh degree is never heard
- **WHEN** a song centred on G sounds neither F nor F sharp above the background noise
- **THEN** the score is written as G Ionian, with one sharp

#### Scenario: Older scores are offered a redraft
- **WHEN** a score with notes was built before this rule
- **THEN** it is flagged out of date with a reason that names the key signature, and it stays readable

### Requirement: One written note per sounded note on a line
A draft SHALL NOT write the same pitch twice at the same written start on one line. Pieces of one held note that the note model split SHALL be written as one note, and the draft SHALL say how many were joined. Raw events SHALL stay unchanged.

#### Scenario: A held bass note heard in two pieces
- **WHEN** the bass line has G1 from 1.683 s to 1.823 s and G1 again from 1.834 s, and both quantize to the same beat
- **THEN** the score writes one G1 from that beat to the later piece's written end
- **AND** the review warnings say one note heard as two pieces was written as one held note
- **AND** the bass tablature can finger it

#### Scenario: Real repeated notes stay separate
- **WHEN** the same pitch is played again on a later written beat, or on another line at the same time
- **THEN** both notes are written

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes was built by score-pipeline-v23 or earlier
- **THEN** it is marked out of date with the reason `joined-notes` and stays readable

### Requirement: Drum sounds kept out of the accompaniment notation
The accompaniment reading reduction SHALL leave out a note that is probably a drum heard as a pitch: below 0.4 confidence, sounding for less than 0.2 seconds, and starting in the same written slot as a drum hit. The score data and MIDI SHALL keep the note, and the review warnings SHALL count such notes.

#### Scenario: A cymbal heard as a high G sharp
- **WHEN** the rest of the full mix has a G#6 at 0.33 confidence sounding for 0.14 s on the same eighth as a cymbal hit
- **THEN** the accompaniment notation does not show it
- **AND** the MIDI and the score data still contain it, and a warning counts it

#### Scenario: Real accompaniment notes stay
- **WHEN** an accompaniment note is confident, or rings longer than 0.2 s, or does not start with a drum hit
- **THEN** the notation keeps it under the usual reduction rules

#### Scenario: Other parts are not filtered
- **WHEN** a melody, bass, vocal or fretted note is faint and short on a drum hit
- **THEN** it stays in that part's notation

### Requirement: Beat 1 found from drums and harmony
Bars SHALL start on the beat that the kick and snare pattern and the changes of harmony in the transcribed notes support together. The score SHALL record which evidence decided it. When neither settles it, bars SHALL start on the likeliest beat and the score SHALL say that the first beat is unconfirmed.

#### Scenario: The kick plays beats 1 and 3 alike
- **WHEN** the kick plays beats 1 and 3, the snare beats 2 and 4, and the chord changes every bar
- **THEN** bars start where the chord changes

#### Scenario: No drums
- **WHEN** a recording has no drums and one chord per bar
- **THEN** bars start where the chord changes, and a review note asks to check it

#### Scenario: Two chords in every bar
- **WHEN** the kick plays beats 1 and 3 and the chord changes on both
- **THEN** bars start on one of those two beats, never on beat 2 or 4, and the score says the first beat is unconfirmed

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes was built by score-pipeline-v24 or earlier
- **THEN** it is marked out of date with the reason `bar-start` and stays readable

### Requirement: Drums on sixteenths when heard
The drum part SHALL be written on sixteenths when its hits clearly show them, by the evidence a pitched line needs, and on eighths otherwise or when the recording swings. The saved score SHALL record which grid was used.

#### Scenario: Sixteenth hi-hats
- **WHEN** hi-hats play sixteenths at 104 beats per minute
- **THEN** every stroke is written on its own sixteenth, beamed by beat, and MIDI plays each one

#### Scenario: A few stray strokes
- **WHEN** hi-hats play eighths and two strokes fall between them
- **THEN** the drum part stays on eighths and the strokes far from it are counted in a warning

#### Scenario: Older drafts are flagged
- **WHEN** a score with drum hits was built by score-pipeline-v25 or earlier
- **THEN** it is marked out of date with the reason `drum-sixteenths` and stays readable

### Requirement: Slow songs keep their own tempo
When the tracked beats are the eighths of a slower song, bars SHALL be built from every other tracked beat. In 4/4 with drums, the whole of drums, bass and harmony SHALL decide this together with the start of the bar. Without drums the notes SHALL decide it: where they fall in the bar, how the harmony moves and how long the bar lasts. A long song SHALL be judged in stretches. In doubt the tracked tempo SHALL stay. The score SHALL name the tempo read first.

#### Scenario: A ballad tracked in eighths
- **WHEN** a 70 beats per minute ballad with eighth hi-hats and the snare on beats 2 and 4 is tracked at 140
- **THEN** the score is written at 70 with the snare on beats 2 and 4, and a review note names 140

#### Scenario: A slow song with sixteenth hi-hats
- **WHEN** a 72 beats per minute song with hi-hats in sixteenths, a syncopated kick and the snare on beats 2 and 4 is tracked at 144
- **THEN** the score is written at 72 with the snare on beats 2 and 4

#### Scenario: A fast song in quarters
- **WHEN** a song at 140 has nothing between its beats and the snare on every second beat
- **THEN** its tempo is kept

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes was built by score-pipeline-v26 or earlier from a tracked tempo of 110 or more
- **THEN** it is marked out of date with the reason `beat-level` and stays readable

#### Scenario: A ballad without drums
- **WHEN** a song in 4/4 at 60 with a tune, a bass and chords, but no drums, is tracked at 120
- **THEN** the score is written in 4/4 at 60, and a review note names 120

#### Scenario: A ballad that is sung
- **WHEN** a song in 4/4 at 60 without drums, with a tune sung a little late over broken chords in sixteenths, is tracked at 120 and one note in five is not heard
- **THEN** the score is written in 4/4 at 60

#### Scenario: A song without drums at 120
- **WHEN** a song in 4/4 without drums at 120, with a tune in eighths and a chord struck on every beat, is tracked at 120
- **THEN** its tempo is kept

#### Scenario: Only held chords
- **WHEN** notes start on fewer than half of the tracked beats
- **THEN** its tempo is kept

#### Scenario: Older drafts without drums are flagged
- **WHEN** a score with notes and no drum hits was built by score-pipeline-v64 or earlier from a tracked tempo of 96 or more that the musician did not set, and no other reason applies
- **THEN** it is marked out of date with the reason `beat-level` and stays readable

#### Scenario: A long ballad with half a bar in it
- **WHEN** a song in 4/4 at 60 without drums, 48 bars long and with half a bar in the middle, is tracked at 120
- **THEN** the score is written at 60

#### Scenario: A beat lost in a long song with drums
- **WHEN** the tracker loses half a beat in the middle of a song with drums whose beats it follows
- **THEN** the song keeps its tempo

#### Scenario: Older drafts of long songs are flagged
- **WHEN** a score in 4/4 or 2/4 of 125 beats or more was built by score-pipeline-v71 or earlier from a tracked tempo of 96 or more that the musician did not set, and no other reason applies
- **THEN** it is marked out of date with the reason `beat-level` and stays readable

### Requirement: The musician can set the tempo
The musician SHALL be able to set the tempo of a recording, typed or tapped, in beats as they count them. Drafting again SHALL follow the beat in the recording at about that tempo for bars, rhythms and chords, keep the saved analysis unchanged, and record the choice in the score. When the recording has no steady beat near that tempo, the score SHALL say which tempo its bars follow instead and SHALL NOT claim that the choice was followed.

#### Scenario: Draft at the wrong speed
- **WHEN** a song at 100 beats per minute was drafted at 134 and the musician sets 102 and drafts again
- **THEN** the bars follow the recording at 100 and the score says the tempo was chosen

#### Scenario: Counted at half its speed
- **WHEN** a song at 197 beats per minute was drafted at 99
- **THEN** the card offers 197 and 49 as buttons beside the tempo, and one click saves the choice without typing

#### Scenario: Tapping
- **WHEN** the musician taps the beat at least four times
- **THEN** the tapped tempo is filled in and nothing changes until they save it

#### Scenario: Back to detection
- **WHEN** the musician chooses to detect the tempo again and drafts again
- **THEN** the score uses the tempo found by the analysis

#### Scenario: A tempo that does not fit
- **WHEN** the musician sets 100 for a recording whose beat is at 84 and drafts again
- **THEN** the bars follow 84, and a review note says that no steady beat was found at 100 and names 84

### Requirement: A tempo the drums contradict is not kept
When the snare repeats nowhere at the tracked tempo and many notes fall on thirds of its beat, the score SHALL follow the beat again at a related tempo where the snare does repeat, for bars and chords alike, and SHALL say which tempo it left and which it follows. Without such a tempo the tracked beats SHALL stay. A tempo or 6/8 the musician chose SHALL come first.

#### Scenario: Syncopated funk
- **WHEN** a song at 100 beats per minute with a steady backbeat was tracked at 134
- **THEN** the bars follow 100 beats per minute, and a warning names both tempos

#### Scenario: Swing
- **WHEN** notes fall on thirds of the beat but the snare keeps its backbeat
- **THEN** the tracked tempo stays

### Requirement: Bars stay with a moving tempo
Where a recording's tempo moves, bar lines SHALL stay with the tracked beats as the tempo swings, slows down or changes, while single early or late beats are evened out. A steady recording SHALL keep one even grid.

#### Scenario: A tempo that breathes
- **WHEN** a performance speeds up and slows down by 4% over every seven bars
- **THEN** its grid beats are typically closer to the played beats than the tracked ones

#### Scenario: Played to a click
- **WHEN** one straight line explains the tracked beats
- **THEN** all beats of the grid are equally long

### Requirement: Harmony tells beat 1 from beat 3
In 4/4, when kick and snare repeat every half bar, the bar SHALL start on the strong beat where the harmony moves further. The score SHALL call that bar start confirmed only when the evidence makes it likely enough, and SHALL otherwise say that it is unconfirmed.

#### Scenario: Two chords in every bar
- **WHEN** a pop song plays C and G in one bar and Am and F in the next, with a kick on beats 1 and 3
- **THEN** its bars start on C and on Am

#### Scenario: Chords that take turns
- **WHEN** two chords alternate on beats 1 and 3 and nothing else tells the halves apart
- **THEN** bars start on one of them, never on the backbeat, and the score says that beat 1 is unconfirmed

### Requirement: The musician can move the bar lines
The musician SHALL be able to move every bar line by whole beats when beat 1 is in the wrong place; in 6/8 and 12/8 a beat is three eighths. Drafting again SHALL move all bars by the same beats, with the same beats per bar, hear the chords on the new bars, and record that the musician chose it. The choice SHALL keep pointing at the same moment of the recording when the tempo or time signature changes.

#### Scenario: Half a bar off
- **WHEN** every bar starts on what the musician counts as beat 3 and they move the bar lines two beats later and draft again
- **THEN** every bar starts on beat 1, and the score says that the musician set the bar lines

#### Scenario: Music without drums
- **WHEN** the musician moves the bar lines of a song without drums by one beat, against what its notes suggest
- **THEN** every bar after the next draft is one beat later, as long as before, and no bar goes back

#### Scenario: Older drafts are flagged
- **WHEN** a score without drums whose bar lines were moved was built by score-pipeline-v42 or earlier, and no older reason applies
- **THEN** it is marked out of date with the reason `moved-bars` and stays readable

#### Scenario: Back to detection
- **WHEN** the musician chooses to detect the bar lines again and drafts again
- **THEN** the bars start where the recording's evidence puts them

#### Scenario: No beat to follow
- **WHEN** the beat of the recording could not be followed
- **THEN** moving is refused with the advice to set the tempo first

#### Scenario: A ballad in 12/8 that starts half a bar late
- **WHEN** every bar of a 12/8 score starts on what the musician counts as 7 and they move the bar lines six eighths later and draft again
- **THEN** every bar starts on 1, and the score stays in 12/8

### Requirement: Beats per bar heard from the notes without drums
When a recording has no usable drums, the draft SHALL take the beats per bar from where harmony, low notes and long notes repeat, and SHALL write the tempo of the beat and not of its eighths. The score SHALL record that the notes decided and how likely it is, and SHALL ask the musician to check it. Of two beats and four, a slow song SHALL get four unless two are clearly likelier, and the review note SHALL say how to choose the other. A time signature or tempo the musician set SHALL come first.

#### Scenario: A lullaby in 3/4 followed in eighths
- **WHEN** a song in 3/4 at 76 without drums is tracked at 152
- **THEN** it is drafted in 3/4 at 76, and a review note names 152

#### Scenario: Notes between the beats
- **WHEN** a song without drums at 152 has notes between most of its beats
- **THEN** its tempo is kept

#### Scenario: Drums are present
- **WHEN** a recording has at least eight drum hits
- **THEN** its bars are found as before

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes of a recording without drums was built by score-pipeline-v31 or earlier
- **THEN** it is marked out of date with the reason `note-metre` and stays readable

#### Scenario: Two beats in a bar
- **WHEN** the harmony and the low notes of a slow song without drums start anew every two beats, and bars of four are unlikely beside them
- **THEN** it is drafted in 2/4, and a review note says to choose 4/4 if the musician counts four

#### Scenario: Two chords to a bar of four
- **WHEN** a song in 4/4 at 58 without drums has low notes on beats 1 and 3, tracked at 58 or set to it
- **THEN** it is drafted in 4/4

#### Scenario: Older drafts in two are flagged
- **WHEN** a score with notes and no drum hits was built in 2/4 by score-pipeline-v63 or earlier, and the musician did not choose it
- **THEN** it is marked out of date with the reason `note-metre` and stays readable

#### Scenario: Eighths in threes
- **WHEN** a song without drums is tracked in eighths, and its bars are six of them in two groups of three
- **THEN** it is drafted in 6/8

### Requirement: A few sixteenths are written where they are played
A line with only a few sixteenths SHALL still show them when there are enough to be sure and they stand out from notes that fit neither eighths nor sixteenths. In such a line, a note SHALL end on an eighth unless another note of the line starts on the sixteenth where it stops.

#### Scenario: A dotted rhythm now and then
- **WHEN** a melody in eighths has a dotted eighth and a sixteenth in every fourth bar
- **THEN** each is written as a dotted eighth and a sixteenth

#### Scenario: Loosely timed notes
- **WHEN** many notes of a line fall between eighths and sixteenths and only a few on a sixteenth
- **THEN** the line stays on eighths

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes was built by score-pipeline-v32 or earlier
- **THEN** it is marked out of date with the reason `few-sixteenths` and stays readable

### Requirement: The key signature holds most of the notes
The score SHALL be written with the key signature whose seven notes hold most of the heard notes when it is clearly likelier than the signature of the best-ranked mode. When another mode ranked higher, the score SHALL NOT name a mode. Music whose notes no single signature holds SHALL NOT be forced into one.

#### Scenario: A misheard mode
- **WHEN** a piece in A flat major is heard with stray notes that make G sharp minor rank first
- **THEN** it is written with four flats and no mode is named

#### Scenario: Music that keeps changing key
- **WHEN** half of a song is in C major and half in D flat major
- **THEN** no key signature is forced on it

#### Scenario: A five-note scale
- **WHEN** a song uses only A, C, D, E and G
- **THEN** its usual reading is kept, since several signatures hold those notes alike

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes was built by score-pipeline-v33 or earlier
- **THEN** it is marked out of date with the reason `signature-share` and stays readable

### Requirement: Two, five and seven beats per bar can be chosen
The time signature choice SHALL offer 2/4, 5/4 and 7/4 beside the others. A draft made with one of them SHALL be written, exported and played with that many beats in every bar, and its chords SHALL be heard on those bars.

#### Scenario: A song in 2/4
- **WHEN** a song in 2/4 was drafted in 4/4, and the musician chooses 2/4 and drafts again
- **THEN** every bar holds two beats in the score, the MusicXML file and the MIDI file

#### Scenario: A song in 5/4
- **WHEN** the musician chooses 5/4 and drafts again
- **THEN** bars hold five beats and start where drums and harmony say

#### Scenario: Four beats without drums
- **WHEN** a recording without drums is drafted in 4/4 because of its notes
- **THEN** a review note says that 2/4 can be chosen

#### Scenario: A song in 7/4
- **WHEN** the musician chooses 7/4 and drafts again
- **THEN** every bar holds seven beats in the score, the MusicXML file and the MIDI file

#### Scenario: A song in 7/8
- **WHEN** a song in 7/8 with 120 quarter notes per minute is drafted in 7/4
- **THEN** a review note says that each bar holds two of its bars, and that a tempo of 240 gives one bar each

### Requirement: Bars follow a player who stretches time
When a recording has no usable drums, the draft SHALL find the start of every bar from the music around it, so that a beat the tracker lost or counted twice does not move the bars after it. A bar in which that happened SHALL be divided evenly into its beats, and the score SHALL record how many such bars there are and tell the musician. The bar start SHALL count as confirmed only when it is likely enough. A time signature, tempo or bar line the musician set SHALL be kept.

#### Scenario: A lost beat
- **WHEN** the tracker misses a beat in the middle of a piano piece in 4/4
- **THEN** the bars after it start on the right beats again, and a review note says that one bar was divided evenly

#### Scenario: Steady playing
- **WHEN** no beat was lost or counted twice, or the tracked beats lie in one even row
- **THEN** no bar is reported as slipped, and all bars are equally long

#### Scenario: A bar line the musician set
- **WHEN** the musician moved the bar lines before drafting
- **THEN** a bar starts at that moment and all other bars have moved by the same beats

#### Scenario: Older drafts are flagged
- **WHEN** a score of more than one bar, with notes of a recording without drums, was built by score-pipeline-v34 or earlier
- **THEN** it is marked out of date with the reason `free-bars` and stays readable

### Requirement: A beat followed between the notes is moved onto them
When a recording has no usable drums and the tracked beats lie on the off-beats, the draft SHALL move its bars and beats by half a beat, but only when the music fits clearly better there. The score SHALL say that the beat was moved. A bar line the musician set SHALL decide between the two positions.

#### Scenario: A song followed on its off-beats
- **WHEN** the tracker follows a song without drums half a beat late from start to end
- **THEN** the bars start where the harmony changes and the low notes begin, and a review note says that the beat was moved

#### Scenario: A song followed on the beat
- **WHEN** the music fits the tracked beats about as well as the places between them
- **THEN** the tracked beats are kept

#### Scenario: Older drafts are flagged
- **WHEN** a score of a recording without drums was built by score-pipeline-v35 or earlier
- **THEN** it is marked out of date with the reason `free-bars` and stays readable

### Requirement: Faint overtones kept out of the accompaniment notation
The accompaniment reading reduction of a full mix SHALL leave out a note that is probably an overtone: C6 or higher, below 0.4 confidence, above the melody, and an octave, an octave and a fifth, two octaves or a further overtone's distance over a note that sounds. When the song has as many confident notes that high, such notes SHALL stay. The score data and MIDI SHALL keep the note, and the review warnings SHALL count such notes.

#### Scenario: A lone note on five ledger lines
- **WHEN** a pop song's accompaniment has an E6 at 0.3 confidence, two octaves over a sounding E4 and above the melody
- **THEN** the accompaniment notation does not show it
- **AND** the MIDI and the score data still contain it, and a warning counts it

#### Scenario: A piano piece in the high register
- **WHEN** a piece has as many confident notes from C6 up as faint ones
- **THEN** the notation keeps them all

### Requirement: A single bar can be shorter
For bars of quarter notes, the musician SHALL be able to say that one bar has fewer beats than the others, and whether the bars before it or after it are right. Drafting again SHALL give that bar its beats, leave the bars on the right side where they are, move the bars on the other side, hear the chords on the new bars, and name the bar in the review notes. No note or drum hit SHALL be written on a beat the bar does not have. Every marked bar SHALL be listed and SHALL be removable on its own.

#### Scenario: Half a bar before the chorus
- **WHEN** the bars of a song in 4/4 are right up to bar 24 and half a bar off afterwards, and the musician says that bar 24 has two beats, with the bars before it right, and drafts again
- **THEN** bar 24 is a bar of two beats, bars 1 to 23 start where they did, and the bars after it start on beat 1

#### Scenario: Right only after the short bar
- **WHEN** the bars up to bar 24 are half a bar off, those after it are right, and the musician says so when marking bar 24
- **THEN** the bars after it start where they did, and those before it start on beat 1

#### Scenario: Several short bars
- **WHEN** a song has three short bars and the musician marks them one after the other from the start
- **THEN** no mark moves the bars that were already right before it

#### Scenario: Taken back
- **WHEN** the musician removes a marked bar and drafts again
- **THEN** that bar has all its beats and the score is as before

#### Scenario: Not possible
- **WHEN** the bar is the first one, the score is in 6/8 or 12/8, or the beat of the recording could not be followed
- **THEN** the change is refused or not offered, with what to do instead where there is something

#### Scenario: Correcting a note near a short bar
- **WHEN** a note is given a length that reaches over the end of a short bar
- **THEN** the length counts only beats that are there, and a start on a missing beat is not accepted

### Requirement: Bars of two beats are found
In a song in 4/4, the draft SHALL look for single bars of two beats, and with drums also for bars of three beats and for a single beat after a whole bar. It SHALL write them where the harmony, the bass and any drums after them clearly start their bars sooner, and without drums also where music that comes again has its bars. The review notes SHALL name each, say that the place can be a bar or two off and where to change it. When none is clear enough, no bar SHALL be shortened.

#### Scenario: Half a bar before the chorus
- **WHEN** a song in 4/4 has one bar of 2/4 before its second chorus and its harmony moves with the bars
- **THEN** the draft writes that bar with two beats and the bars on both sides of it start on beat 1

#### Scenario: A song without one
- **WHEN** every bar of a song has four beats
- **THEN** no bar is shortened

#### Scenario: Beat 1 left open
- **WHEN** the kick plays beats 1 and 3 alike and the chord changes do not settle which of them starts the bar
- **THEN** bars start on the beat that the harmony, bass and held notes of the whole song favour, and the score says that it is not confirmed

#### Scenario: Half time
- **WHEN** the kick falls on one beat of the bar and the snare two beats later throughout
- **THEN** bars start on the kick

#### Scenario: Found where there is none
- **WHEN** the musician removes a bar that was found and drafts again
- **THEN** that bar has four beats, the others in the list stay, and nothing is searched until they ask to detect again

#### Scenario: The bar lines are moved
- **WHEN** the musician moves the bar lines of a score in which a bar of two was found
- **THEN** that bar moves with them, and no other bar is shortened because of the move

#### Scenario: The band starts anew
- **WHEN** a song has a bar of two beats with a drum fill, after which the drums and the bass start their pattern again
- **THEN** that bar has two beats, and the bars after it start with the pattern

#### Scenario: A held note
- **WHEN** the band waits one beat longer before it goes on
- **THEN** a bar of one beat follows the whole bar, and the bars after it start on beat 1

#### Scenario: Close to the end
- **WHEN** a shorter bar seems to lie within five bars of the start or the end
- **THEN** it is not written

#### Scenario: Half a bar without drums
- **WHEN** a song in 4/4 without drums has a bar of two beats, and its verse and chorus are played both before and after it
- **THEN** that bar has two beats in the draft, the bars on both sides start on beat 1, and a review note names it

#### Scenario: Free playing
- **WHEN** a pianist stretches time in a piece in 4/4 that has only whole bars
- **THEN** bars in which the beat was lost are divided evenly as before, and no bar is written with two beats

#### Scenario: A free drummer
- **WHEN** a drummer varies the bars of a song that has only whole bars, with soft strokes between the beats and long fills
- **THEN** no bar is shortened, and every bar starts on beat 1

### Requirement: The key signature changes with the song
When a song stays in another key for at least eight bars and its notes clearly fit another key signature there, the score SHALL change the key signature at that bar and SHALL name chords and notes for the key of their bar. The key of the song SHALL be judged from the bars in its first key. A review note SHALL say in which bar the signature changes, to how many sharps or flats, and that the place can be a bar or two off.

#### Scenario: The last chorus a semitone up
- **WHEN** a song in C major plays its last chorus in D flat major
- **THEN** the score starts without sharps or flats and has five flats from that chorus on, with its chords named D flat and G flat

#### Scenario: A borrowed chord or a short excursion
- **WHEN** a few bars use notes outside the key and the song returns
- **THEN** the key signature stays and those notes carry accidentals

#### Scenario: There and back
- **WHEN** a long middle part is in another key and the first key returns
- **THEN** the signature changes twice and the last part is named for the first key

### Requirement: Echoes stay out of the score
The score SHALL leave out the notes the transcription marks as probable overtones or echoes, in the notation, the piano roll, MIDI and playback alike, and SHALL say how many. A score from before they were marked SHALL be shown as out of date.

#### Scenario: A band without stems
- **WHEN** a full mix with bass, drums and chords is drafted
- **THEN** the accompaniment holds the notes judged as played, and a review note says how many sounds were left out

#### Scenario: An older draft
- **WHEN** a score was drafted from a full mix or from stems before echoes were marked
- **THEN** it stays readable and suggests drafting again

### Requirement: One voice, one note at a time
The vocal, melody and bass lines of a draft SHALL never have two notes that sound together. A short slide into a note SHALL be left out, two played notes that round to one place SHALL be written next to each other where the line's grid has room, and otherwise the longer one SHALL stay. The draft SHALL say how many notes were left out, and the transcription SHALL keep them.

#### Scenario: A slide into a sung note
- **WHEN** a voice touches A for a tenth of a second before a long B, and both round to beat 3
- **THEN** the score has the B on beat 3 alone, and a review note counts the A

#### Scenario: Two quick notes
- **WHEN** two sung notes of a line written in eighths both round to beat 2 and the eighth before it is free
- **THEN** the first is written there and the second on beat 2

#### Scenario: Chords
- **WHEN** the accompaniment plays three notes together
- **THEN** they stay one chord

### Requirement: The musician can tap every beat
The musician SHALL be able to tap every beat while the recording plays, the first tap on beat 1 of a bar, with a finger, the mouse or the keyboard. Drafting again SHALL put bars, rhythms and chords on those beats, each moved to the notes played there, and SHALL record that they were tapped. A note the player holds SHALL stay one beat. The saved analysis SHALL NOT change.

#### Scenario: A player who stretches time
- **WHEN** the musician taps every beat of a piano piece whose tempo swings and stops, and drafts again
- **THEN** each bar starts on the note played on its beat 1, and a note says how many tapped beats the bars follow

#### Scenario: Going back
- **WHEN** the musician steps back in the recording and taps on
- **THEN** the new taps replace the old ones from there and the earlier ones stay

#### Scenario: Compound time
- **WHEN** the time signature is 6/8 or 12/8
- **THEN** each tap is a dotted quarter

#### Scenario: Tapping stops before the end
- **WHEN** more than eight seconds of music follow the last tap
- **THEN** the bars go on at the tempo of the last beats and a note says so

#### Scenario: The last word counts
- **WHEN** the musician sets a tempo after tapping, or taps after setting a tempo
- **THEN** only the later choice is used

### Requirement: The home note follows the chords
Among the notes of the key signature, the score SHALL name the one as home that the order of the chords points to: what the song opens and closes with, where the dominant resolves, how long each chord sounds, and where the melody rests. The confidence SHALL say how often such a call is right. Modes other than major and minor SHALL need clear signs, such as a loop that opens at home and never cadences in the major key. With too few chords the notes SHALL decide.

#### Scenario: A song that stays on its dominant
- **WHEN** a song in C major opens and closes on C and spends half its time on G
- **THEN** its key is C major and not G Mixolydian

#### Scenario: A relative minor
- **WHEN** a song without sharps or flats keeps returning to A minor through E major
- **THEN** its key is A minor

#### Scenario: Older drafts are flagged
- **WHEN** a score with chord symbols was built by score-pipeline-v41 or earlier, and no older reason applies
- **THEN** it is marked out of date with the reason `home-note` and stays readable

### Requirement: Bars hold with the grooves drummers play
In 4/4 with drums, the draft SHALL weigh every way to count the tracked beats by where kicks, snares, other drums, bass notes and changes of harmony fall in the bar over the whole song, not only by a kick on 1 and 3 and a snare on 2 and 4. It SHALL call the bar start confirmed only when it is likely enough. A tempo, time signature, bar line or beats the musician set SHALL decide first.

#### Scenario: A syncopated kick
- **WHEN** the kick plays beat 1 and the "and" of 2 and 3, the hi-hat sixteenths and the snare beats 2 and 4
- **THEN** bars start on beat 1

#### Scenario: A snare off the beat
- **WHEN** the kick plays every beat and the snare falls between the beats, with one chord per bar
- **THEN** bars start where the chord changes

#### Scenario: A tempo the musician set
- **WHEN** the musician set a tempo of 144 for a song that would be counted at 72
- **THEN** the score keeps 144, and only the start of the bar is looked for

#### Scenario: Older drafts are flagged
- **WHEN** a score in 4/4 with drums was built by score-pipeline-v43 or earlier, and no older reason applies
- **THEN** it is marked out of date with the reason `groove-bars` and stays readable

#### Scenario: A drummer who varies
- **WHEN** the drummer plays soft strokes, fills and no two bars alike, and the tracked beats lie on the beat or halfway between the beats
- **THEN** the bars start on beat 1

#### Scenario: Songs that measure PopEx
- **WHEN** the model that weighs the ways to count is made
- **THEN** no song that PopEx is measured with teaches it

### Requirement: Bar 1 is the bar the music starts in
A score with a beat to follow SHALL open with the bar in which the first written note or drum hit lies. Silence before it SHALL NOT get bars of its own. This SHALL NOT move a bar line, whether it was heard or set by the musician.

#### Scenario: Half a second of silence
- **WHEN** a recording starts with half a second of silence and the music begins on beat 1
- **THEN** bar 1 holds the first notes, and no empty bar stands before it

#### Scenario: An upbeat
- **WHEN** the music begins on beat 4
- **THEN** bar 1 has three beats of rest and the upbeat, and bar 2 is the first full bar

#### Scenario: Older drafts are flagged
- **WHEN** a score of more than one bar was built by score-pipeline-v44 or earlier, and no older reason applies
- **THEN** it is marked out of date with the reason `first-bar` and stays readable

### Requirement: Drums that leave the bar open
Where a recording has drums but neither they nor the bass repeat clearly every three or four beats, the beats per bar SHALL come from the harmony, the low notes and the long notes when these are clear. A faint difference in how loud the beats are SHALL NOT make such a song a waltz. The score SHALL say where its bar length comes from, or that 4/4 is assumed.

#### Scenario: A kick on every beat
- **WHEN** a song in 4/4 has a kick on every beat and snares only between the beats, and its chords change every four beats
- **THEN** it is written in 4/4, and the review notes say that the drums do not tell the bar's length

#### Scenario: A waltz with even drums
- **WHEN** the drums are the same on every beat and the chords change every three beats
- **THEN** it is written in 3/4

#### Scenario: Nothing says it
- **WHEN** neither drums, bass nor notes are clear and loudness points faintly to three
- **THEN** it is written in 4/4 with a note that this is assumed

### Requirement: Chords settle a key signature the notes leave open
Where the heard notes fit several key signatures about equally well, the score SHALL be written with the one among them that holds most of the tones of the heard chords. The chords SHALL NOT choose a signature that the notes make unlikely.

#### Scenario: A tune on five notes
- **WHEN** a song uses only F, G, A, C and D, and its chords are F, B flat and C
- **THEN** it is written with one flat

#### Scenario: A borrowed dominant
- **WHEN** a song in D minor uses the notes of its scale and has A major chords
- **THEN** it keeps one flat, although A major has a C sharp

#### Scenario: Older scores are offered a redraft
- **WHEN** a score with chord symbols was built by score-pipeline-v46 or earlier and no other reason applies
- **THEN** it is marked out of date with the reason `chord-signature` and stays readable

### Requirement: Drum hits are judged by the bars of the score
What a score says about how well its drum hits fit SHALL be measured on its own bars and beats. It SHALL NOT repeat how an earlier step placed them on other beats. A saved score SHALL NOT show such a message either.

#### Scenario: The first count was wrong
- **WHEN** the recording was first counted at 118 per minute, the score follows it at 89, and most hits fall on its sixteenths
- **THEN** the review notes name only the hits that are written noticeably earlier or later than played

#### Scenario: A score saved before
- **WHEN** a saved score whose bars follow the recording holds the old message
- **THEN** it is shown without it, and is not marked out of date for it

### Requirement: A short gap is not written as a rest
A note SHALL be written until the next note of its line starts where at most a beat lies between them, but not over a bar line, and not into or out of a triplet beat. Where one of the two starts between the eighths, a rest on a beat between them SHALL stay. Longer rests SHALL be written. In the notation, each hand of an accompaniment SHALL do the same. The times that were heard, and a length the musician has set, SHALL NOT change.

#### Scenario: Detached eighths
- **WHEN** a line on sixteenths has notes on every eighth, each held for half of it
- **THEN** they are written as eighths without rests between them

#### Scenario: Chords on every beat
- **WHEN** chords on every beat are heard for half a beat each
- **THEN** they are written as quarter notes

#### Scenario: Let go a little late
- **WHEN** a note on a line of sixteenths starts before beat 2, is held a sixteenth past it, and the next note comes more than a beat later
- **THEN** it ends on beat 2 and a rest follows, without a tie

#### Scenario: A real rest
- **WHEN** more than a beat lies between two notes
- **THEN** the rest is written

#### Scenario: A corrected length
- **WHEN** the musician makes a chord note of the accompaniment shorter
- **THEN** the notation shows that length and the rest after it

#### Scenario: Older scores are offered a redraft
- **WHEN** a score with notes was built by score-pipeline-v53 or earlier and no other reason applies
- **THEN** it is marked out of date with the reason `short-rests` and stays readable

### Requirement: Doubt about the key never costs the score
A draft SHALL be saved however sure the key is. Whether a key signature is written SHALL follow from the confidence that the score records.

#### Scenario: On the edge
- **WHEN** the confidence in the key signature is a hair below the least that writes one
- **THEN** the score is saved, and its signature and its recorded confidence agree

### Requirement: The beat of a tune alone comes from its notes
Where a recording holds one line and no drums, beats and bars SHALL follow from where its notes start and how long they last, and SHALL go along when the tempo drifts. A tempo, a bar line or beats that the musician gives SHALL decide. The review SHALL say where the beat comes from and that it may be counted otherwise.

#### Scenario: A singer who slows down
- **WHEN** a tune is sung alone and gets slower towards its end
- **THEN** the bars get longer with it

#### Scenario: Counted twice as fast
- **WHEN** the musician chooses "Twice as fast" for a tune alone
- **THEN** the beats of the next draft fall at that tempo on its notes

#### Scenario: Too few notes
- **WHEN** a tune has too few notes to tell
- **THEN** the beat heard in the sound is used

### Requirement: Beats that divide in three are written as three eighths
Where a song counted in four or two has most of its notes between the beats on thirds of the beat, with both thirds in use, the score SHALL be written in 12/8, or in 6/8 where it has bars of two beats, with every beat a dotted quarter and bars starting where they were found. A shuffle SHALL stay in four. A time signature the musician chose SHALL decide. The review SHALL say why it is written so and how to read triplets instead.

#### Scenario: A slow ballad with broken chords
- **WHEN** four slow beats fill a bar and the piano plays three even notes on each
- **THEN** the score is in 12/8 and the notes are eighths

#### Scenario: A shuffle
- **WHEN** the notes between the beats start two thirds of the way to the next beat and hardly ever one third
- **THEN** the score stays in 4/4 under a swing marking

#### Scenario: The musician prefers triplets
- **WHEN** the musician chooses 4/4 and drafts again
- **THEN** the score is in 4/4 with triplets

### Requirement: The notes tell 6/8 from 3/4
Where a song is counted in bars of three quarter beats and no drums say otherwise, the score SHALL be written in 6/8 when where its notes and low notes start and where its harmony moves fit two groups of three eighths better than three groups of two. Bars that start an eighth beside the tracked beat SHALL be moved there. Where both fit nearly as well, a review note SHALL name the other time signature. What the musician chose, tapped or set SHALL decide.

#### Scenario: Broken chords on the piano
- **WHEN** a piano plays a low note on the first and fourth eighth and chord notes on the others, without drums
- **THEN** the score is in 6/8

#### Scenario: Every eighth is played
- **WHEN** a low note sounds on beat 1 only, a broken chord fills all six eighths, and the tune moves in groups of three
- **THEN** the score is in 6/8

#### Scenario: A flowing waltz
- **WHEN** a waltz has its low note on beat 1 and even eighths above it
- **THEN** the score stays in 3/4, also when its bass alone would suggest 6/8

#### Scenario: A close decision
- **WHEN** 3/4 and 6/8 are within a factor of two
- **THEN** the review notes name the other one and the setting that changes it

#### Scenario: A score from before
- **WHEN** a musician opens a score in 3/4 without drums that was drafted before the harmony was asked
- **THEN** it is marked out of date with the reason `note-metre` and stays readable

### Requirement: Scores heard less well say so
A score with notes of a full mix whose transcription is from `stem-notes-onset-v25` or earlier SHALL be marked out of date with the reason `full-lines`, unless an older reason applies, and SHALL say that a new draft hears more of the melody, the bass and the chords. Drafting again SHALL hear the recording anew and carry corrections over. Scores from separated stems SHALL not be marked for this.

#### Scenario: A score from last week
- **WHEN** a musician opens a score of a full mix that was drafted before the bass was found as the likeliest line
- **THEN** it is readable as before, says what a new draft brings, and offers it

#### Scenario: Drafting it again
- **WHEN** they draft it again
- **THEN** the notes are heard anew, their corrections are kept where the note is still there, and the mark is gone

### Requirement: Steady drums mend a slipping beat
Where the drum hits of a whole song fall far better on the sixteenths of one steady tempo than on the tracked beats, and its kicks and snares lie on beats of that tempo, the score SHALL follow these beats and SHALL say so in the review notes. This SHALL hold for a tempo the musician chose as well. Otherwise the tracked beats SHALL stay.

#### Scenario: A tracker a few percent off
- **WHEN** a song keeps 125 beats a minute and the tracked beat runs at 120 and jumps every few bars
- **THEN** the bars follow the drums at 125, and a review note says that the beat slipped

#### Scenario: A song that waits
- **WHEN** the band waits for part of a beat in the middle of a song and the tracked beat follows it
- **THEN** the tracked beats stay

#### Scenario: Only hi-hats
- **WHEN** no kick and no snare is heard
- **THEN** the tracked beats stay

### Requirement: Chords may propose a change of key
Where the notes alone fit one key signature for the whole song, the chord symbols and the notes together SHALL be able to propose parts in other keys of at least eight bars. A proposal SHALL be taken only when the notes themselves fit it clearly better than one signature.

#### Scenario: A middle part in another key
- **WHEN** a song in G major has nine bars in E flat, with chords of that key and few notes that tell it
- **THEN** the score starts with one sharp and changes to flats where the middle part begins

#### Scenario: Chords that wander
- **WHEN** a sonata's chords leave the key for ten bars and the notes keep most of its scale
- **THEN** the key signature stays

### Requirement: An interrupted draft goes on
When PopEx was stopped in the middle of a recording's first draft, the recording SHALL say so and offer one action that goes on from the last finished step. Drafting SHALL run an analysis that failed again before the other steps.

#### Scenario: Stopped while notes are detected
- **WHEN** PopEx is stopped while notes are detected and started again
- **THEN** the recording says "Draft interrupted", and "Go on drafting" finishes the score without looking for the beat and key again

#### Scenario: Stopped while the beat and key are looked for
- **WHEN** PopEx is stopped during the analysis and started again
- **THEN** "Go on drafting" runs the analysis again and then finishes the score

#### Scenario: The step fails again
- **WHEN** the analysis that is run again fails
- **THEN** drafting stops with a message that the analysis did not finish, and it can be tried again

#### Scenario: Another failure
- **WHEN** a step failed for a reason of its own
- **THEN** the recording names that step and is not called interrupted

### Requirement: Quick notes of one voice are written
A sung line, a melody or a bass in which eighths would leave out several played notes SHALL be written in sixteenths, as long as sixteenths keep most of those notes and a sixteenth lasts at least 75 ms. Slides into a note SHALL NOT count, and a swinging recording SHALL stay in eighths.

#### Scenario: A person sings freely
- **WHEN** a singer sings runs of quick notes that do not land exactly on sixteenths, and eighths would leave out one note in five
- **THEN** the line is written in sixteenths and has those notes

#### Scenario: A fast solo
- **WHEN** a guitar plays sixteenths at 168 beats per minute
- **THEN** the melody is written in sixteenths

#### Scenario: One slide or two
- **WHEN** a line in eighths has a few short slides into its notes
- **THEN** it stays in eighths and the slides are left out

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes was built by score-pipeline-v58 or earlier
- **THEN** it is marked out of date with the reason `quick-notes` and stays readable

### Requirement: Sixteenths in fast songs
Lines and drums SHALL be able to have sixteenths up to 200 beats per minute. Above 166 the evidence SHALL be stricter, because every onset is near some sixteenth there: an onset counts only within a quarter of a sixteenth, and at least as many onsets have to be on a sixteenth as fit neither eighths nor sixteenths.

#### Scenario: Double bass drums
- **WHEN** a bass drum plays sixteenths at 180 beats per minute
- **THEN** every stroke that was heard is written on its own sixteenth

#### Scenario: A loosely played fast song
- **WHEN** a song at 180 beats per minute is in eighths that are played loosely
- **THEN** it is written in eighths

#### Scenario: Older drafts are flagged
- **WHEN** a score of a song faster than 160 beats per minute was built by score-pipeline-v59 or earlier
- **THEN** it is marked out of date with the reason `fast-sixteenths` and stays readable

### Requirement: Every beat is divided as it was played
Each beat of each pitched line SHALL be divided in one, two, four, three or six, by which division explains its notes best. This SHALL take into account how exactly and how late the line is played as a whole, how the beats around it are divided, and what the other lines and the drums do. Notes that may not have been played SHALL have no say. A line SHALL have triplets only when it has at least two beats of them.

#### Scenario: A tune played by a person
- **WHEN** a person plays eighths, sixteenths, a dotted rhythm and triplets, each note a little beside its place
- **THEN** nearly all notes are written where the music has them

#### Scenario: A bass that comes in late
- **WHEN** a bass plays every eighth 55 ms late
- **THEN** it is written on the eighths

#### Scenario: Calm bars of a busy line
- **WHEN** a line has bars of sixteenths and bars of eighths, and one eighth of a calm bar comes early
- **THEN** that note is written on its eighth

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes was built by score-pipeline-v60 or earlier
- **THEN** it is marked out of date with the reason `beat-rhythm` and stays readable

### Requirement: Triplets and dotted rhythms are not swing
A song SHALL NOT be written as swing when many notes lie on the first third of the beat, or beyond the swung place towards the last sixteenth.

#### Scenario: A triplet accompaniment
- **WHEN** a piano plays three equal notes on every beat
- **THEN** the score has triplets and no "Swing" marking

#### Scenario: A dotted accompaniment
- **WHEN** a piano plays a dotted eighth and a sixteenth on every beat
- **THEN** the score has them and no "Swing" marking

### Requirement: Beats that stumble are followed at another tempo
When the tracked beats of a recording come unevenly, and the beat runs much more evenly at 3/4, 2/3, 4/3 or 3/2 of that tempo on attacks about as strong, the score SHALL follow that tempo. Where the snare tells the tempo, it SHALL decide first. A tempo the musician chose or tapped SHALL never be changed. A review note SHALL name the first tempo.

#### Scenario: A song with brushes
- **WHEN** a song at 84 beats per minute without clear snares is tracked at 126, with beats that come now early, now late
- **THEN** the score is written at 84 and a review note names 126

#### Scenario: A player who stretches time
- **WHEN** the beats of a piano piece come unevenly because the player stretches time, and no other tempo runs more evenly
- **THEN** the tracked beats stay

#### Scenario: Even beats
- **WHEN** the tracked beats run evenly
- **THEN** no other tempo is tried

### Requirement: Beats between the tracked beats are found
In 4/4 with drums, the moments halfway between the tracked beats SHALL be tried as beats. The score SHALL stand on them only when the drums, bass and harmony fit clearly better there than on the tracked beats, whether these are counted as beats or as eighths. A review note SHALL say so.

#### Scenario: A tracker that follows the hi-hats
- **WHEN** a song has the kick on beat 1, the snare on beats 2 and 4, and the tracked beats all lie halfway between its beats
- **THEN** the bars start on beat 1 and the review notes say that the beat was first followed half a beat off

#### Scenario: Beats that are right
- **WHEN** the tracked beats are the beats, under a plain, syncopated, busy or four on the floor pattern
- **THEN** the score stands on them as before

#### Scenario: What the musician said comes first
- **WHEN** the musician tapped every beat, or set a bar line on a tracked beat
- **THEN** the score stands on the tapped or tracked beats

#### Scenario: A whole song beside its beats
- **WHEN** every stretch of a song of several minutes says that its beats lie between the tracked ones
- **THEN** the bars stand on the moments between, however the song as a whole could be read

### Requirement: A tempo that may be twice as fast is said
Where a score without drums keeps the tracked tempo but its notes fit half of it nearly as well, the score SHALL carry the slower tempo, and a review note SHALL name both tempos and the setting that changes them. The Tempo setting SHALL show the slower tempo without being opened and offer it first. Nothing SHALL be said when the musician set or tapped the tempo, or when drums keep the beat.

#### Scenario: A ballad that could be counted either way
- **WHEN** a song without drums is tracked at 116, has a chord on every tracked beat and little between them
- **THEN** it is written at 116, a review note names 58, and the Tempo setting reads "Or perhaps 58"

#### Scenario: Clear quarters
- **WHEN** the same song has chords on the eighths between the beats as well
- **THEN** no slower tempo is named

#### Scenario: The musician decides
- **WHEN** the musician sets the tempo, to either of the two
- **THEN** the score follows it and no other tempo is named

#### Scenario: Earlier scores
- **WHEN** a score was saved before schema 28
- **THEN** it opens as before and is not marked out of date for this

### Requirement: Without drums the beat is followed on the heard notes
When a recording has fewer than eight drum hits and at least 24 notes, the draft SHALL follow the beat on the notes that were heard, low and long ones more than others, and not on the attacks in the sound. A tempo the musician set SHALL be followed on them as well. Beats the musician tapped SHALL be used as before. The saved analysis SHALL NOT change.

#### Scenario: A singer leads the tracker astray
- **WHEN** a song at 76 without drums, with a bass, chords and a tune that comes late, was tracked at 95
- **THEN** the score is written in 4/4 at 76

#### Scenario: The musician sets the tempo
- **WHEN** they set 75 for that song
- **THEN** its beats are followed at 76, where the notes are

#### Scenario: Somebody drums
- **WHEN** the recording has at least eight drum hits
- **THEN** the beat is found as before

#### Scenario: Older drafts are flagged
- **WHEN** a score with chords and at least 24 notes of a recording without drums was built by score-pipeline-v65 or earlier, the musician tapped no beats and chose neither 6/8 nor 12/8, and no other reason applies
- **THEN** it is marked out of date with the reason `free-bars` and stays readable

### Requirement: Three or six pulses to the bar without drums
Where a song without drums is counted in threes, the score SHALL be written in 6/8 when its pulses are most likely the eighths of 6/8, and in 3/4 when they are more likely its quarters or its eighths. Where 3/4 and 6/8 are both likely, a review note SHALL name the other one and the setting that changes it. A bar line the musician sets SHALL move the bars and not change the metre.

#### Scenario: A song in 6/8 followed in eighths
- **WHEN** a song in 6/8 without drums, with bass on both dotted quarters, is followed at its eighths
- **THEN** it is written in 6/8 with bars of six of them

#### Scenario: A waltz
- **WHEN** a waltz with its bass on beat 1 and chords on 2 and 3 is followed at 95
- **THEN** it is written in 3/4 at 95

#### Scenario: Older drafts are flagged
- **WHEN** a score with chords and at least 24 notes of a recording without drums was built by score-pipeline-v66 or earlier, is in 3/4 or 6/8 by detection or in a chosen 6/8 or 12/8, the musician tapped no beats, and no other reason applies
- **THEN** it is marked out of date with the reason `note-metre` and stays readable

### Requirement: The eighths of a chosen 6/8 are looked for
When the musician chooses 6/8 or 12/8 for a recording without drums, the draft SHALL look for the eighths on the heard notes at the tracked tempo and at one and a half, two and three times it, up to 300 a minute, and SHALL take those at which the song sounds most like 6/8. A tempo they set SHALL say how long the eighths are; where those are faster than 300 a minute, the quarters SHALL be followed.

#### Scenario: Any usual speed
- **WHEN** the musician chooses 6/8 for a song whose eighths go at 110, 150, 200 or 260 a minute
- **THEN** its bars hold six of those eighths and start where the song's bars do

### Requirement: Dotted quarters tracked as beats of four without drums
When a song without drums is counted in twos or fours, more of its notes start on thirds of the beat than on quarters and halves of it, and at least three in a hundred on the first third, the draft SHALL follow its eighths and write it in 6/8. A review note SHALL then name 4/4 as the choice for triplets or a swing. A metre, tempo, beats or shorter bars the musician gave SHALL be kept.

#### Scenario: A lively song in 6/8
- **WHEN** a song in 6/8 without drums, with its dotted quarters at 85, is tracked at 85
- **THEN** it is written in 6/8 with bars of two dotted quarters that start where the song's bars do

#### Scenario: A shuffle
- **WHEN** the notes between the beats of a song without drums lie on the last third only
- **THEN** it is written in 4/4

#### Scenario: The musician chooses 4/4
- **WHEN** they choose 4/4 for the lively song
- **THEN** it is written in 4/4

### Requirement: A warning never costs the score
A finished score SHALL be saved whatever is said about it. A warning that lists places in the song SHALL name the first eight and the number of the others, and a warning that is too long SHALL be shortened.

#### Scenario: A medley of half an hour
- **WHEN** a recording of 29 minutes changes its key 26 times
- **THEN** the draft is saved, and the warning names eight changes and says that 18 more follow

### Requirement: Drafts outlive an update
A draft that any earlier version of PopEx saved SHALL open, take corrections and export after an update. What the program calls a part, or which clef it would choose today, SHALL NOT make an earlier draft unreadable. This SHALL be tested with drafts that earlier versions really made.

#### Scenario: A draft from before a part was renamed
- **WHEN** a draft was saved while its melody part had another name, and PopEx is updated
- **THEN** the draft opens with its corrections, and can be exported

#### Scenario: A draft that cannot be read
- **WHEN** the file of a draft is damaged
- **THEN** the musician reads that the recording and the corrections are kept, and that drafting again makes a new score

### Requirement: Recordings take turns
PopEx SHALL draft one recording at a time and SHALL make one uploaded file ready at a time. Next SHALL be the first in the line whose audio is ready, and before it a recording that already has a score. The page SHALL answer as quickly with a long line as without one. A recording that waits SHALL say so and how many come before it, SHALL not show progress, and can be deleted.

#### Scenario: Four songs at once
- **WHEN** four recordings are added in a row
- **THEN** the first is drafted, the others say how many come before them, and each follows by itself

#### Scenario: A slow link
- **WHEN** the first in the line is still being downloaded and the second is ready
- **THEN** the second is drafted meanwhile

#### Scenario: Another tempo
- **WHEN** ten recordings wait and the musician changes the tempo of a finished score and drafts it again
- **THEN** it is drafted right after the one that is being drafted now

### Requirement: The waiting line survives a restart
After a restart, a saved file that was not ready yet SHALL be made ready, and a draft that only waited for its turn SHALL wait again, in the order the recordings were added. A draft that was at work when PopEx stopped SHALL NOT start by itself.

#### Scenario: Stopped with recordings in line
- **WHEN** PopEx is stopped while the first of five recordings is drafted, and started again
- **THEN** the other four are drafted one after another without being asked for, and the first one says that it was interrupted

#### Scenario: A file that was not saved whole
- **WHEN** PopEx is stopped while a file is still being uploaded
- **THEN** that recording is marked as failed and says that PopEx was stopped before it was ready

### Requirement: A beat that slides is put in line
Where the tracked beats of a song with drums run evenly, slide by about half a beat, and run on evenly at the same tempo, the score SHALL follow the side of the slide that the kicks, snares, bass and chords fit clearly best. Where the tracker wandered for some beats, a side that is clearly likelier than the other SHALL be enough. The review notes SHALL say so. Without a clearly better side the tracked beats SHALL stay. The saved analysis SHALL NOT change.

#### Scenario: Half a beat to the side
- **WHEN** the tracked beat of a song slides between the beats after a syncopated passage and stays there
- **THEN** the bars after the slide begin on the same beat of the music as those before it, and a review note says that the beat slid

#### Scenario: A tempo that moves
- **WHEN** a song slows down, speeds up or changes its tempo
- **THEN** the tracked beats stay

#### Scenario: A beat the musician tapped or set
- **WHEN** the musician tapped the beats or set the tempo
- **THEN** the beats are not moved

#### Scenario: The music barely asks for it
- **WHEN** the tracker wanders for several beats, goes on half a beat aside, and the music fits one side clearly better than the other
- **THEN** the whole song is counted on that side

#### Scenario: A real bar with half a beat less
- **WHEN** a song has one bar of 7/8 that the tracker follows at once
- **THEN** the beats after it are not moved unless the music clearly asks for it

### Requirement: A slow song with drums keeps its tempo in a near tie
In 4/4 with drums, where the tracked pulses are about as likely eighths as beats, the score SHALL count them as eighths and be written at the slower tempo, unless the kick plays a bossa nova. Stretches that fit neither way SHALL have no say. A review note SHALL name both tempos and say how to choose the faster one. A tempo the musician set SHALL stay.

#### Scenario: A ballad tracked in eighths
- **WHEN** a song at 60 with a lively drummer is tracked at 120, and both ways to count it are about as likely
- **THEN** it is written at 60, and a review note names 120

#### Scenario: A song at 120
- **WHEN** the tracked pulses are clearly likelier to be beats, or the tracker loses half a beat in the middle of the song
- **THEN** it is written at 120

#### Scenario: A bossa nova
- **WHEN** a song at 135 has its kick on beats 1 and 3 and an eighth before each, and both ways to count it are about as likely
- **THEN** it is written at 135

### Requirement: Older drafts say that another may be better
When an earlier version of PopEx heard the notes or wrote the score of a draft that is not out of date, the recording SHALL say that PopEx has learned since and that drafting again may improve it. It SHALL NOT call the draft out of date or put drafting before the notation. Drafting again SHALL then write the score anew and keep the corrections whose notes are still there.

#### Scenario: After an update
- **WHEN** PopEx is updated and a recording was drafted by the version before
- **THEN** its card leads with "Open notation" as before, and "PopEx has learned since this draft" stands below it in plain text

#### Scenario: Only the writing changed
- **WHEN** the musician drafts again, and only the version that writes scores differs
- **THEN** the finished steps before it are reused, the score is written anew, and the hint is gone

#### Scenario: Out of date for another reason
- **WHEN** a choice changed, or the draft lacks something this version would write
- **THEN** it is marked as out of date, and the hint is not shown

### Requirement: A shorter bar can end in the middle of a beat
For bars of quarter notes, the lengths a musician can give a shorter bar SHALL include those that end in the middle of a beat, each named with its time signature. Drafting again SHALL keep the side called right and place the bars on the other side by that length, also when the tracked beats lose the half beat gradually. Nothing SHALL be written after the half beat, and a triplet there SHALL be refused. The draft SHALL NOT claim to find such bars by itself.

#### Scenario: One bar of 7/8 in a song in 4/4
- **WHEN** bar 17 of a song in 4/4 lacks its last eighth and the musician gives it 3.5 beats, with the bars before it right, and drafts again
- **THEN** bar 17 is written in 7/8, bar 18 returns to 4/4 and the bars after it start on beat 1

#### Scenario: Beats that slide to the new place
- **WHEN** the tracked beats take several beats to lose the half
- **THEN** the next bar line is counted from the start of the marked bar

#### Scenario: A triplet in the half beat
- **WHEN** a musician places a triplet in the half beat at the end of such a bar
- **THEN** the change is refused with the reason and the score stays as it was

### Requirement: The hits say the tempo where the tracked beats fit none of them
When the drum hits stand anywhere between the tracked beats but clearly on the sixteenths of another tempo, or less clearly on those of a tempo with a backbeat, the draft SHALL follow it, also where it moves a little. Kicks, snares and note starts SHALL say which sixteenth is the beat. A review note SHALL name both tempos. Tracked beats that fit the hits SHALL stay, and a tempo or beats that the musician gave SHALL come first.

#### Scenario: Four beats counted where three are played
- **WHEN** a funk groove at 96 with sixteenth hi-hats is tracked at 128
- **THEN** the draft is written at 96 and a note says that the beat was first followed at 128

#### Scenario: The tracked beats fit
- **WHEN** the hits stand on the sixteenths of the tracked beats
- **THEN** the beats stay as they were tracked

#### Scenario: Hits that keep no time
- **WHEN** no tempo fits the hits clearly
- **THEN** the tracked beats stay

#### Scenario: Fast double kicks heard roughly
- **WHEN** metal at 184 with a backbeat is tracked at two thirds of that speed and its hits stand out at 184, but not sharply
- **THEN** the draft is written at 184

#### Scenario: Rough hits without a backbeat
- **WHEN** a tempo stands out among the hits, but not sharply, and the snares play no backbeat there
- **THEN** the tracked beats stay

### Requirement: Swing is written at the speed that is played
When the cymbals swing and the bass walks, the draft SHALL take as beats those under which the short strokes fall two thirds into the beat and the bass walks, also where the tracker followed every other beat, three beats for every four, two for every three, or the short strokes. A review note SHALL say so. Music that fits no such way SHALL keep its tracked beats, and a tempo or beats that the musician gave SHALL come first.

#### Scenario: Swing tracked at half its speed
- **WHEN** a swing piece at 196 is tracked at 98
- **THEN** the draft is written at 196 and a note names both tempos

#### Scenario: The short strokes are followed
- **WHEN** the tracked beats slip onto the short strokes of the ride cymbal
- **THEN** the beats are moved back to the walking bass

#### Scenario: A shuffle
- **WHEN** strokes swing at 130 but the bass plays on every other beat alone
- **THEN** the tracked beats stay

#### Scenario: Two beats followed in a bar of three
- **WHEN** a jazz waltz at 190 is tracked at 127
- **THEN** the draft is written at 190

### Requirement: Running sixteenths are not written as thirty-seconds
When the beats are tracked at 110 a minute or more and sixteenths run between them, the draft SHALL NOT be written at half that tempo.

#### Scenario: Fast guitar over drums in half time
- **WHEN** hi-hats play sixteenths at 144 with a snare on beat 3 alone
- **THEN** the draft is written at 144

### Requirement: A beat that glides onto a sixteenth is put back
When the groove of a stretch of a straight song with drums surely lies a sixteenth beside that of the rest, the draft SHALL put the beats of the stretch back, with the snare saying which side is the beat, and a review note SHALL say so. Beats that fit the groove throughout, and beats that the musician gave, SHALL stay.

#### Scenario: A glide over running sixteenths
- **WHEN** the tracked beats lie a sixteenth late for eight bars in the middle of a song
- **THEN** the bar lines of these bars are written where the drums play them

#### Scenario: A fill
- **WHEN** the snare plays sixteenths for a bar and the rest of the groove goes on
- **THEN** the beats stay

### Requirement: Long recordings are drafted in parts without changing the draft
Steps that work on the sound of a recording SHALL work a stretch of time at a time where their result does not depend on it, so that the memory they need beyond the recording itself grows little with its length.

#### Scenario: Half an hour
- **WHEN** a recording of half an hour is drafted
- **THEN** its notes, drum hits and chords are the same as if the recording had been worked on at once

### Requirement: A song that stops is counted on by its groove
When a song with drums is silent for 1.5 seconds or more, the draft SHALL count its bars after the silence so that the groove before it goes on, whatever part of a beat the silence lasts. Every note and bar line SHALL keep the time it has in the recording, and a review note SHALL name the place. Beats that the musician tapped and music without drums SHALL stay as they are.

#### Scenario: A silence that is no whole number of beats long
- **WHEN** a song stops after a whole bar for 2.63 seconds and goes on with the first beat of a bar
- **THEN** the bar lines on both sides lie where the drums play them

#### Scenario: Long notes
- **WHEN** a slow piece has a new note every four seconds
- **THEN** its beat is followed as one piece

### Requirement: Five and seven beats per bar are heard with drums
Without a chosen time signature, a song with drums whose drums, bass and notes clearly repeat every five or seven beats, and after no other count as clearly, SHALL be written in 5/4 or 7/4. Where it repeats so every ten or fourteen tracked beats, it SHALL be written at half the tracked tempo, unless the musician set the tempo.

#### Scenario: A band plays in seven
- **WHEN** a song with drums in 7/4 is drafted without a chosen time signature
- **THEN** its bars hold seven beats and a review note says where the bar length comes from

#### Scenario: A slow song in five tracked in eighths
- **WHEN** a song in 5/4 at 60 beats per minute is tracked at 120
- **THEN** it is written in 5/4 at 60, and a review note names the tempo that was first counted

#### Scenario: The musician chose
- **WHEN** the musician chose 4/4 for such a song
- **THEN** it is written in 4/4 at the tracked tempo

### Requirement: Long odd bars start where the harmony changes
In 5/4 and 7/4, heard or chosen, bars SHALL start on the beat where the harmony changes once a bar, and a kick inside the bar SHALL NOT move them. A bar line that the musician set SHALL decide before that.

#### Scenario: A kick inside the bar
- **WHEN** the kick of a song in 5/4 is heard mostly on beat 3
- **THEN** its bars still start where the chords change

### Requirement: Bars follow a change of tempo
Where a song with drums clearly goes on at a tempo at least 4% faster or slower, at once or over some seconds, the bars on both sides SHALL follow their own tempo, and a review note SHALL name the place. A song at one tempo SHALL keep its bars. Beats or a tempo that the musician set SHALL be followed as they are.

#### Scenario: The second half is faster
- **WHEN** a song plays 45 seconds at 105 beats per minute and goes on at 112
- **THEN** the bar lines follow the music before and after the change, and a review note names its time

#### Scenario: The song slows down over some seconds
- **WHEN** a song slows down by a tenth over twenty seconds
- **THEN** its bars get longer step by step there

#### Scenario: One tempo
- **WHEN** a song keeps its tempo
- **THEN** it has the same bars as without this

### Requirement: Parts keep their own time signature
Where a song with drums clearly has parts of at least four bars with three, four, five or seven beats, each part SHALL get bars of its own length, the score SHALL print the time signature at each change, and a review note SHALL name the bars. A song in one time signature SHALL keep its bars. A time signature that the musician set SHALL be followed instead.

#### Scenario: A middle part in three
- **WHEN** a song plays ten bars of 4/4, sixteen of 3/4 and goes on in 4/4
- **THEN** the sheet, MusicXML and MIDI change to 3/4 and back at those bars, and a review note names them

#### Scenario: The bar lines are moved
- **WHEN** the musician moves the bar lines of such a song and drafts again
- **THEN** a bar starts at the beat they marked, and the parts keep their time signatures

#### Scenario: A time signature is chosen
- **WHEN** the musician chooses 4/4 for such a song
- **THEN** every bar is written in 4/4

#### Scenario: One time signature
- **WHEN** a song keeps its time signature
- **THEN** it has the same bars as without this

### Requirement: A late drummer does not shift the bars
In a song in 4/4 with drums, a bar with one beat less or more SHALL be written only where the music after it clearly speaks for the moved bar lines. Drums that enter during the song SHALL NOT be enough for it.

#### Scenario: The drums enter in bar 9
- **WHEN** a swing piece plays eight bars without drums and the drummer then enters
- **THEN** the bar lines go on every four beats

#### Scenario: A real bar of three
- **WHEN** one bar of a song in 4/4 has three beats and the song goes on clearly from there
- **THEN** that bar is written with three beats

### Requirement: A snare on every slow beat means twice the tempo
When a song with drums is followed at 95 beats a minute or less and the snare plays on even and odd beats about as often, or halfway between all beats, the draft SHALL be written twice as fast. Up to 110 the same SHALL hold where the kick plays between the snares and hardly ever with one. A review note SHALL name both tempos. Swing SHALL be judged by its own rule first, and a tempo or beats that the musician gave SHALL come first.

#### Scenario: Fast metal followed at half its speed
- **WHEN** metal at 180 with a snare on beats 2 and 4 is followed at 90
- **THEN** the draft is written at 180 and a note says that the beat was first followed at 90

#### Scenario: A slow backbeat
- **WHEN** a song is followed at 90 and the snare plays on every other beat
- **THEN** it stays at 90

#### Scenario: Fast punk
- **WHEN** punk at 205 with a snare on beats 2 and 4 and the kick between them is followed at 103 or at 137
- **THEN** it is written at 205

#### Scenario: Soul
- **WHEN** a song at 105 has a snare on every beat and a kick on beats 1 and 3
- **THEN** it stays at 105

#### Scenario: Ghost notes beside a backbeat
- **WHEN** a song at 94 has its snare on beats 2 and 4 and ghost notes on most third beats
- **THEN** it stays at 94

### Requirement: The harmony says the bars of a jazz waltz
When a song swings and its drums and bass do not clearly repeat every three or four beats, the harmony, the lowest notes and the long notes SHALL decide between 3/4 and 4/4. In swinging 3/4 they SHALL also decide where the bars start. A time signature, a bar line or beats that the musician gave SHALL come first.

#### Scenario: Brushes on every beat
- **WHEN** a jazz waltz has a ride cymbal on every beat and chords that change every three beats
- **THEN** the draft is written in 3/4 and its bars start where the chords change

#### Scenario: Swing in four
- **WHEN** a swing piece has drums and a bass that repeat every four beats
- **THEN** it is written in 4/4 as before

### Requirement: A jazz ballad is written in four
When the strokes of a song clearly swing at 45 to 80 beats a minute and its bass plays every other beat, the draft SHALL take those as the beats, also where the tracker followed three beats for every two, or the thirds of the beat. Triplets in the other parts SHALL NOT turn swing into 12/8. A song whose strokes play the first third of the beat too SHALL stay in 12/8 or 6/8, and a tempo or beats that the musician gave SHALL come first.

#### Scenario: A ballad with brushes
- **WHEN** a jazz ballad in 4/4 at 60 with brushes and a bass on beats 1 and 3 is tracked at 90
- **THEN** it is written in 4/4 at 60

#### Scenario: A slow rock song in 12/8
- **WHEN** the hi-hat plays all three thirds of every beat at 60
- **THEN** it is written in 12/8 or 6/8 as before

### Requirement: No bar is over before the recording starts
When a song in four is written in 6/8 and the first half of its first bar lies before the recording, the draft SHALL begin with the next bar of 6/8, so that every bar has a length and the score is built.

#### Scenario: The first bar begins early
- **WHEN** a song whose bars of four beats are written as two bars of 6/8 has its first bar line 1.5 seconds before the recording and the next 6/8 bar line at 0
- **THEN** the score is built and its first bar starts at 0

### Requirement: The kick of a samba says where the beat is
When the kick of a song plays twice in every beat, a sixteenth apart, all the time and hardly anywhere else, the draft SHALL take the later of the two as the beat. Below 82 beats a minute the draft SHALL be written twice as fast, as a bossa nova. Snares between the beats SHALL NOT move such beats. A tempo or beats that the musician gave SHALL come first.

#### Scenario: A samba followed beside its beat
- **WHEN** a samba with the kick on every beat and a sixteenth before it is followed on the earlier kick
- **THEN** the beats are moved to the later kick before the bars are found

#### Scenario: A bossa nova followed at half its speed
- **WHEN** a bossa nova at 140 is followed at 70
- **THEN** it is written at 140

#### Scenario: Running sixteenths
- **WHEN** the kick plays every sixteenth
- **THEN** it says nothing about the beat

### Requirement: Drums that nobody seems to play in swing are left out
When a song swings and its drums were heard in the full mix, the draft SHALL leave out the kick, or the snare and toms, when none of their strokes is heard surely in the whole song. A review note SHALL say how many strokes were left out. The raw transcription SHALL keep them, and the other drums SHALL stay.

#### Scenario: A plucked bass
- **WHEN** a jazz piece has a ride cymbal and a pedal hi-hat, and the plucked bass is heard as 100 weak kicks
- **THEN** the score has no bass drum, and a review note names the 100 strokes

#### Scenario: A kick that is played
- **WHEN** the drummer plays the bass drum in swing and some strokes are heard surely
- **THEN** all its strokes stay, the weak ones too

#### Scenario: Nothing is left
- **WHEN** every drum stroke of a swinging song is left out
- **THEN** the score is built without a drum part

### Requirement: A busy drummer does not hide swing
Where hardly any stroke falls on the first third of the beat, the draft SHALL take a piece for swing also when up to 35% of the drum strokes fit no swing but the bass plays most even and most odd beats, or when nearly all strokes fit but the bass is heard on only a fifth of every other beat.

#### Scenario: Fills beside the ride cymbal
- **WHEN** 70% of the strokes are on the beat or two thirds into it and the bass walks on every beat
- **THEN** the piece is written as swing at the speed of the bass

#### Scenario: A bass on every other beat
- **WHEN** all strokes swing but the bass plays on every other beat alone
- **THEN** the tracked beats stay

### Requirement: A slow shuffle is written at the speed of its backbeat
When evenly spaced snares make beats 2 and 4 of a song at 45 to 85, with kicks between them, a bass on most beats and hardly any stroke elsewhere than on the beat or on the short stroke of a shuffle, the draft SHALL take its beats from these snares. A review note SHALL name the tracked tempo when it was another one. Slow songs with straight eighths or full triplets SHALL keep their tracked beats.

#### Scenario: A slow blues tracked at three halves of its speed
- **WHEN** a slow blues at 77 is tracked at 115
- **THEN** the draft is written in 4/4 at 77 and a note names both tempos

#### Scenario: Ghost strokes
- **WHEN** the snare also plays a few soft strokes before the beat
- **THEN** the beats stay on the backbeat

#### Scenario: A slow song in triplets
- **WHEN** the hi-hat plays all three triplets of each beat
- **THEN** the tracked beats stay

### Requirement: Songs in 7/8 and 5/8 get bars of eighths
Without a chosen time signature or tempo, a song with drums that repeats every five or seven beats and as clearly after half or a quarter of them SHALL be written with that shorter bar: in 5/4 or 7/4 when its pulses are at most 200 a minute, and in 5/8 or 7/8 otherwise. Its time signature SHALL be named so on the pages and in the exports, and a review note SHALL say why.

#### Scenario: A prog song in 7/8
- **WHEN** a song in 7/8 at 131 quarters a minute is drafted
- **THEN** each bar has seven eighths, and the score and its MusicXML file say 7/8

#### Scenario: A song in 7/4
- **WHEN** a song repeats every seven beats but not after three and a half
- **THEN** it is written in 7/4

#### Scenario: A song in 7/4 followed at half its speed
- **WHEN** a song in 7/4 at 157 is first followed at 79
- **THEN** it is written in 7/4 at 157

#### Scenario: The musician chose 7/4
- **WHEN** the musician chose 7/4 for a song in 7/8
- **THEN** two of its bars are written as one in 7/4

### Requirement: The bar lines of 7/8 and 5/8 move by eighths
When the bars of a score in 7/8 or 5/8 start in the wrong place, the musician SHALL be able to move them by any number of eighths within a bar.

#### Scenario: Two eighths late
- **WHEN** the musician counts beat 1 two eighths after the written bar lines and says so
- **THEN** the next draft starts its bars there and stays in 7/8

### Requirement: Choosing bars of five or seven eighths
The musician SHALL be able to choose 5/8 or 7/8 as the time signature of a recording. The draft SHALL then have bars of that many eighths, taken from the drums where they show such bars and otherwise from halves of the followed or tapped beats. A marked bar line or the first tap SHALL start a bar. Where too few beats are known, the draft SHALL say that the choice could not be written.

#### Scenario: A song without drums
- **WHEN** the musician chooses 7/8 for a song without drums whose quarters are followed
- **THEN** every bar holds seven eighths and the score, MusicXML and MIDI say 7/8

#### Scenario: Tapped beats
- **WHEN** 7/8 is chosen and the musician taps even quarters or eighths
- **THEN** the first tap starts a bar and each bar holds seven eighths

#### Scenario: Too few beats
- **WHEN** 5/8 or 7/8 is chosen and too few beats were found
- **THEN** the draft stays in quarters and tells the musician to tap every beat

#### Scenario: A tempo set for a song heard in 7/8
- **WHEN** a draft was written in 7/8 and the musician sets its tempo
- **THEN** 7/8 is kept as the choice

### Requirement: Accents against the bar do not move the bars
In music without drums, a few bars whose accents fall on another beat SHALL NOT move the bar lines there and back while the followed beats stay even. Where the accents stay on the other beat for the rest of the song, the bar lines SHALL follow them. Such doubtful bars SHALL lower how sure the bar start is said to be.

#### Scenario: A mazurka
- **WHEN** three of forty bars in 3/4 have their accents on the second beat
- **THEN** every bar has three followed beats

#### Scenario: A lost beat
- **WHEN** the accents move by a beat in the middle of a song and stay there
- **THEN** one bar takes up the difference and the later bar lines follow the accents

### Requirement: Fast songs in 6/8 without drums
Where the dotted quarters of a song without drums are followed and its eighths are faster than 300 a minute, the draft SHALL take the eighths from thirds of the followed beats and write bars of 6/8 at the song's own speed. Notes on both thirds of the beat SHALL be needed for it, so that a shuffle stays in 4/4.

#### Scenario: A presto
- **WHEN** a song in 6/8 without drums has 110 dotted quarters a minute and notes on all its eighths
- **THEN** the draft is in 6/8 with a bar for every two of those beats

#### Scenario: A fast shuffle
- **WHEN** a song without drums at 110 beats a minute plays only the last third between its beats
- **THEN** the draft stays in 4/4

### Requirement: Bar lines of 6/8 moved by half a bar
Where the eighths of a song without drums were followed, a bar line that the musician marks SHALL be read on the nearest of those eighths, also when it lies between two quarter notes. The bar lines SHALL then lie on followed eighths, and the time signature SHALL stay.

#### Scenario: Half a bar
- **WHEN** the musician moves the bar lines of a 6/8 draft without drums by three eighths
- **THEN** every bar starts three eighths later, on a note, and the draft stays in 6/8

### Requirement: Followed beats survive moved bar lines
Moving the bar lines of a song without drums SHALL keep its followed beats. Where a bar would then start on a beat just before the recording, the draft SHALL leave out that beat only.

#### Scenario: A song that starts at once
- **WHEN** the first followed beat lies just before the recording and the musician moves the bar lines so that a bar starts on it
- **THEN** the other beats stay as followed and the bar lines lie where the musician put them

### Requirement: Half beats at a tempo the musician gives
Where the musician gives a tempo of up to 110 beats a minute for a song without drums, the draft SHALL follow half beats and let the bars decide which of them are beats. The time signature SHALL be chosen as it was from whole beats. The score SHALL be written at the given tempo and SHALL NOT say that beats were counted twice.

#### Scenario: A slow syncopated song
- **WHEN** the musician types the real tempo of a song without drums at 76 beats a minute whose tune falls between the beats
- **THEN** the bars have whole beats at 76 a minute that lie on the beats of the song

#### Scenario: Other ways of counting
- **WHEN** the tempo is above 110, or the musician chose 5/8, 7/8, 6/8 or 12/8
- **THEN** the beats are followed as before

### Requirement: A typed tempo keeps the beats found at it
Where the musician gives a tempo for a song with drums that is at most 4% beside the one the draft finds by itself, the draft SHALL keep its beats and bars. At twice or half of that tempo it SHALL divide or join the found beats and look for the bars again. At any other tempo it SHALL follow the sound at the given one.

#### Scenario: The tempo it already has
- **WHEN** a song with drums is drafted at 100 beats a minute and the musician types 100
- **THEN** beats and bars stay as they were

#### Scenario: Twice as fast
- **WHEN** the musician types 200 for the same song
- **THEN** every beat is divided in two and the bars are written at 200

### Requirement: A forgotten tap is filled in
Where the musician tapped every beat and one or two are missing between even taps, the draft SHALL fill them in when something is struck on each missing beat, and SHALL say where. A gap in which nothing is struck SHALL stay one beat.

#### Scenario: One tap left out
- **WHEN** one of 48 even taps is missing while the music goes on
- **THEN** the draft has all 48 beats and a review note names the moment

#### Scenario: A held note
- **WHEN** the player waits for twice the usual beat and nothing is struck meanwhile
- **THEN** that is still one beat

### Requirement: Bars of five and seven on tapped beats
Where the musician tapped the beats of a song with drums and left the time signature on automatic, the draft SHALL look for bars of five and seven beats as it does without taps. The tapped beats SHALL stay, and the first of them SHALL start a bar.

#### Scenario: A tapped song in 7/4
- **WHEN** the musician taps every beat of a song with drums that repeats every seven beats
- **THEN** the draft is in 7/4 with bars counted from the first tap

### Requirement: Late taps with hi-hats between the beats
When the draft looks for the common delay of tapped beats, strokes on hi-hats and cymbals SHALL count less than those on kick and snare, so that eighths on a hi-hat do not pull the taps between the beats.

#### Scenario: Wireless headphones
- **WHEN** a song has kick and snare on the beats and hi-hats between them, and every tap comes 0.18 s late
- **THEN** the beats of the draft lie on kick and snare

### Requirement: A song in 7/8 or 5/8 can have bars of another length
In a score in 7/8 or 5/8 the musician SHALL be able to give a bar any other length in eighths, from one beat to a quarter more than the other bars. Drafting again SHALL keep the side called right and place the bars on the other side by that length. The score SHALL keep its time signature, and the sheet and the exports SHALL print the other one at that bar. Only bars that the musician marked SHALL be listed and named in a review note.

#### Scenario: One bar of 4/4 in a song in 7/8
- **WHEN** the musician gives bar 9 of a song in 7/8 four beats, with the bars before it right, and drafts again
- **THEN** bar 9 is written in 4/4, bar 10 returns to 7/8 an eighth later than before, and the score is still named 7/8

#### Scenario: A second bar
- **WHEN** another bar after it is marked as 9/8 and the song is drafted again
- **THEN** both bars have their own length

#### Scenario: Nothing marked
- **WHEN** a song is heard in 7/8
- **THEN** no bar is listed as shorter

### Requirement: Passages far above the staff have an 8va line
Where at least three notes of a passage stand on the fourth ledger line above their staff or higher, the sheet and the MusicXML SHALL write the passage an octave lower under an 8va line. The pitches that the MusicXML and the MIDI file give, and the numbers of the TAB, SHALL stay the same.

#### Scenario: A high guitar solo
- **WHEN** a line runs up to C7 and back within two bars
- **THEN** the sheet shows an 8va line from its first to its last high note, and the notes under it stand within or near the staff

#### Scenario: One high note
- **WHEN** a melody near the staff has a single note on the fourth ledger line
- **THEN** it is written where it sounds, without a line

#### Scenario: One bar out of the passage
- **WHEN** the musician shows only a bar in the middle of such a passage
- **THEN** the line covers that bar, and its notes stand where they stand in the full score

#### Scenario: A high line for a flute
- **WHEN** such a passage is written for a flute
- **THEN** it has no 8va line, as in printed parts for wind instruments

### Requirement: A shorter bar counts for its own part
In a song whose parts have different time signatures, a bar that the musician marks as shorter SHALL change the bars of its own part only. The bars on the side the musician called right SHALL stay, and those on the other side SHALL be counted from the mark up to the next part. The other parts SHALL keep their time signature and their bar lines, and each part SHALL be able to have marks of its own.

#### Scenario: One short bar in the middle part
- **WHEN** a song goes from 4/4 to 5/4 and back, and the musician marks a bar of three beats in the middle part
- **THEN** the next draft still has 4/4, 5/4 and 4/4, with one bar of three beats and the bars after it counted from its end

#### Scenario: Two parts that start late
- **WHEN** two parts start two beats late and the musician marks a shorter bar at the start of each
- **THEN** the bar lines of both parts are right

### Requirement: Tapped beats keep the parts
In a song with drums whose every beat the musician tapped, parts with different time signatures SHALL be found as they are without taps. The first tap SHALL start a bar. A song in one time signature SHALL keep its bars, and a time signature that the musician chose SHALL hold for the whole song.

#### Scenario: A tapped song with a middle part in five
- **WHEN** the musician taps every beat of a song that plays twelve bars of 4/4, sixteen of 5/4 and goes on in 4/4
- **THEN** the sheet changes to 5/4 and back at those bars, and the first tap is beat 1 of a bar

### Requirement: A part can be in 7/8 or 5/8
Where a song with drums has a part whose bars have seven or five eighths, that part SHALL get bars of 7/8 or 5/8, not bars of twice that length. A part that only repeats after seven or five quarters SHALL keep bars of 7/4 or 5/4. The sheet, MusicXML and MIDI SHALL print the time signature at each change.

#### Scenario: A middle part in 7/8
- **WHEN** a song plays twelve bars of 4/4, sixteen of 7/8 and goes on in 4/4
- **THEN** the sheet changes to 7/8 and back at those bars, and a review note names them

#### Scenario: A middle part in 7/4
- **WHEN** the middle part repeats after seven quarters and not after half of that
- **THEN** it is written in 7/4

### Requirement: A bar line between two beats
In a song with a part in 7/8 or 5/8, the musician SHALL be able to set a bar line between two beats. A bar SHALL start there in the next draft, and the parts SHALL keep their time signatures.

#### Scenario: The second bar of a part in 7/8
- **WHEN** the musician sets the bar line where the second bar of 7/8 starts
- **THEN** the next draft has the same bars as before, and it says that the bar line is theirs

### Requirement: The musician sets where the time signature changes
The musician SHALL be able to give the song from a bar on its own time signature, in quarters or eighths, up to the next change. The draft SHALL count the bars of each part from its start and print the time signature at each change. The choice SHALL be saved apart from what was heard, SHALL move with the bar lines and SHALL be removable. Songs in 6/8 or 12/8 SHALL NOT be offered it.

#### Scenario: A part in 7/8
- **WHEN** the musician sets 7/8 from bar 12 and 4/4 from bar 25 and drafts again
- **THEN** bars 12 to 24 are written in 7/8 and the others in 4/4

#### Scenario: A time signature for the whole song
- **WHEN** the musician then chooses one time signature for the song
- **THEN** the changes are removed

#### Scenario: The same time signature again
- **WHEN** the musician sets a time signature that the bar already has
- **THEN** PopEx refuses it and says so

### Requirement: Uneven taps in a part in eighths
Where the musician tapped the beats and set a part in 7/8 or 5/8, the draft SHALL read the taps of that part in eighths, so that a tap can stand for one to four of them, and SHALL start its bars where they were tapped. Even quarters tapped through the bars SHALL stay quarters. In other parts every tap SHALL stay one beat. The saved taps SHALL NOT change.

#### Scenario: One, two, one-two-three
- **WHEN** a part in 7/8 is set and each of its bars is tapped at the first, third and fifth eighth
- **THEN** every tap on a first eighth starts a bar

#### Scenario: Even quarters
- **WHEN** the same part is tapped in even quarters
- **THEN** the bars start on a tap and halfway between two taps in turn

### Requirement: Songs in eighths can be tapped in groups
Where the musician chose 7/8 or 5/8 for the song and tapped it unevenly, the draft SHALL read the taps in eighths, one to four for each tap, and SHALL start every bar where it was tapped. Even taps SHALL be read as quarters, or as eighths where they are faster than 200 a minute. The saved taps SHALL NOT change.

#### Scenario: Two, two and three
- **WHEN** 7/8 is chosen and every bar is tapped at its first, third and fifth eighth
- **THEN** every third tap starts a bar

#### Scenario: Even quarters
- **WHEN** the same song is tapped in even quarters
- **THEN** every tap is one quarter

### Requirement: Late taps are judged by the bars
When the draft looks for the common delay of tapped beats, the first tap of every bar SHALL count more than the others where clearly more is struck on it. Where no beat stands out, or the bars end between two beats, all taps SHALL count alike.

#### Scenario: Wireless headphones
- **WHEN** a song at 120 with chords at the bar lines and eighths between the beats is tapped 0.2 s late
- **THEN** the beats lie on the notes that were tapped, and not on the eighths beside them

### Requirement: The beat lies on a kick that plays all the time
Where the kick plays between nearly all tracked beats and seldom on one of them, the score SHALL move its beats by half a beat onto the kick. A kick that is heard on many of the tracked beats as well SHALL move nothing when a snare is on many of them too. Without one, the beats SHALL lie where the kick is heard more often.

#### Scenario: Dance music without a snare
- **WHEN** a song has a kick on every beat, and the tracker followed the open hi-hat between them
- **THEN** the bar lines of the score lie on the kick

#### Scenario: Metal with its kick all over the bar
- **WHEN** the tracked beats are right and the kick is heard between them more often than on them
- **THEN** the beats stay

#### Scenario: A bass between the beats that sounds like a kick
- **WHEN** kicks are heard on most tracked beats and on nearly all places between them, and hardly any snare is on a tracked beat
- **THEN** the beats lie between the tracked ones

### Requirement: Kick and claps together place the beat
Where the kick plays a sixteenth beside nearly all tracked beats and seldom on one, the score SHALL move its beats onto it. Where the kick is heard on the tracked beats and between them, and nearly all claps or snares lie between them, the beats SHALL move there. Beats that nearly all have a kick SHALL NOT be moved because the hi-hats seem to swing.

#### Scenario: A bass that sounds like a kick
- **WHEN** a house song has kicks and claps between the tracked beats, and its bass on them is taken for a kick
- **THEN** the bar lines lie on the kick that has the claps

#### Scenario: Hi-hats in sixteenths
- **WHEN** the tracked beats have a kick nearly all the time
- **THEN** the hi-hats do not move them

### Requirement: A steady kick says how fast the beat goes
Where nearly all kicks of a song lie on one even line, and the tracked beats go at a speed that does not fit that line, the score SHALL take the line as its beat. A kick on every other tracked beat SHALL NOT change the speed. Where a kick plays once in nearly every beat, hi-hats that seem to swing SHALL NOT place the beat elsewhere.

#### Scenario: A tracker that lost the tempo
- **WHEN** a techno piece at 132 has a kick on every beat, and the tracker follows 105 beats a minute
- **THEN** the score is written at 132, with its beats on the kick

#### Scenario: Rock with a kick on every other beat
- **WHEN** the kick plays evenly on beats 1 and 3
- **THEN** the speed stays as it was found

#### Scenario: Hi-hats beside the kick
- **WHEN** the kick lies between all tracked beats and the hi-hats look like swing
- **THEN** the beats are moved onto the kick, and the song is not called swing

### Requirement: Triplets keep their speed and their beat
Where the drum hits divide the tracked beats in three and most snares lie on every other one of these beats, the score SHALL keep their speed. Where such beats lie on the second or third stroke of the triplet, for the whole song or a part of it, the score SHALL move them onto the stroke that the kicks and the snares mark.

#### Scenario: Metal in triplets at 120
- **WHEN** the drums play three strokes to each of 120 beats a minute, with the snare on beats 2 and 4, and the tracker follows 120
- **THEN** the score is written at 120 and not at 90

#### Scenario: Sixteenths of a slower song
- **WHEN** the same strokes have a snare on every other beat of 90 beats a minute
- **THEN** the score is written at 90

#### Scenario: A tracker on the second stroke
- **WHEN** the tracked beats lie a third of a beat beside the snares
- **THEN** the beats of the score lie on the snares

### Requirement: Fast music in triplets is written in 12/8
A song in four whose notes between the beats lie mostly on both thirds of the beat SHALL be written in 12/8 up to 145 beats a minute. Above 120 fewer such notes SHALL be enough when the drums divide the beat in three and the snare has its backbeat there. Music that plays on the second third but hardly on the first, as swing and shuffles do, SHALL stay in 4/4.

#### Scenario: Metal in triplets at 135
- **WHEN** guitars and drums play three strokes to each of 135 beats a minute
- **THEN** the score is in 12/8 and every stroke is an eighth note

#### Scenario: A fast shuffle
- **WHEN** a shuffle at 139 has most of its other notes on the second third of the beat
- **THEN** it stays in 4/4

### Requirement: Swung sixteenths are not written half as fast again
Where the drum hits fit a tempo half as fast again as the tracked one, the draft SHALL take it only if the snare has clearly more of a backbeat there than on the tracked beats.

#### Scenario: Hip-hop with swung sixteenths
- **WHEN** a groove at 85 has its snare on 2 and 4 and strokes late in the beat, which also lie on the sixteenths of 127
- **THEN** the draft stays at 85

#### Scenario: Fast metal tracked at two thirds of its speed
- **WHEN** the snare has its backbeat at 184 and not at the tracked 123
- **THEN** the draft is written at 184

### Requirement: Steady drums that swing mend a slipping beat
Where the drum hits of a whole song fall clearly better on the sixths of one steady beat than on the tracked beats, and kicks and snares point to one place as the beat, the score SHALL follow that steady beat.

#### Scenario: A machine with swung sixteenths
- **WHEN** hip-hop keeps exactly 85 beats a minute and the tracked beats slip by half a beat near its end
- **THEN** all beats lie on the drums

#### Scenario: A slow shuffle counted half as fast again
- **WHEN** no kick lies on the beat that the snares point to
- **THEN** the steady beat is not taken

### Requirement: No song with drums is written below fifty by itself
In 4/4 with drums, tracked pulses slower than 100 a minute SHALL be counted as beats and never as eighths. A slower tempo that the musician sets SHALL be followed.

#### Scenario: A jazz ballad at 76
- **WHEN** a ballad with a ride cymbal is tracked at 76 beats a minute and looks like a slower song counted in eighths
- **THEN** it is written at 76, not at 38

#### Scenario: A ballad tracked in eighths
- **WHEN** a song at 60 is tracked at 120 and its drums play the groove of a slow song
- **THEN** it is written at 60

### Requirement: Beats lie on the sixteenth that makes likely bars
In 4/4 with drums, the beats of a whole song SHALL move by a quarter, a half or three quarters of a beat where only the moved beats make likely bars, and a note on the score SHALL say so. Swing, and beats under a bar line that the musician set, SHALL stay.

#### Scenario: Funk with many ghost notes
- **WHEN** a funk song is tracked at its tempo with every beat a sixteenth late
- **THEN** its beats move to the real ones and a note says that they were moved

#### Scenario: Dance music with a busy bass
- **WHEN** another sixteenth looks only a little likelier and its bars are not likely in themselves
- **THEN** the beats stay

### Requirement: The backbeat of dense metal says where its beats are
In 4/4 with drums, where no sixteenth of the beat makes likely bars, the beats of a whole song SHALL move by half a beat if the snare plays a backbeat halfway between them and the kick does not play on most of them.

#### Scenario: Kicks in running sixteenths
- **WHEN** a metal song with kicks on all sixteenths is tracked half a beat late
- **THEN** its beats move onto those of the snare

#### Scenario: Claps in dance music
- **WHEN** a kick plays on every beat and claps play between the beats
- **THEN** the beats stay on the kick

### Requirement: The snare chooses the speed of dense metal
Where the drum hits do not fit the tracked beats and no tempo is clear, the draft SHALL take the likely tempo on which the snare has most of a backbeat, if that is clearly more than on the tracked beats. Beats found in this way SHALL stay where most snares lie on them, unless the kick plays hardly anywhere but beside them.

#### Scenario: Fast metal with many fills
- **WHEN** a song at 180 is tracked at 120 and fills hide part of its backbeat
- **THEN** it is written at 180

#### Scenario: A galloping kick
- **WHEN** the kick plays more often between such beats than on them and the snare lies on them
- **THEN** the beats stay

### Requirement: Rough drum hits mend beats that slip
Where drum hits are heard roughly, the draft SHALL still hold the beats to one steady tempo if the hits stand on it far better than on any near it and the snare has clearly more of its backbeat there than on the tracked beats. Otherwise the tracked beats SHALL stay.

#### Scenario: Metal whose tracked beat slips
- **WHEN** a song with dense guitars keeps one tempo and the tracked beat jumps by half a beat inside it
- **THEN** all its beats lie on the played ones

#### Scenario: A band that speeds up and slows down
- **WHEN** the tempo of the drums moves
- **THEN** the tracked beats stay

### Requirement: Bars of swing from its chords
In 4/4 with drums and a walking bass, the draft SHALL place the bar lines where the chords explain the notes best, when that reading is clearly better than every other. Bar lines and shorter bars that the musician set SHALL stay.

#### Scenario: Cymbals alike on every beat
- **WHEN** the drums play alike on every beat and the chords change every fourth beat with the root in the walking bass
- **THEN** the bars start where the chords change

#### Scenario: The musician set a bar line
- **WHEN** the musician marked another beat as the first
- **THEN** the bars start there

### Requirement: Metre from the chords over a walking bass
With drums and a walking bass, the draft SHALL use bars of three or of four beats as the chords tell, when one of the two explains them clearly better. Otherwise the metre SHALL be found as in other songs. A time signature that the musician chose SHALL stay.

#### Scenario: Drums that go round in three under chords in four
- **WHEN** kick and snare repeat every three beats, and the chords change every four with their roots in the walking bass
- **THEN** the song is written in 4/4

### Requirement: Jazz without drums is counted on its bass
In a song without drums, the draft SHALL take the notes of a walking bass as the beats when the other notes swing over them. A tempo that the musician set SHALL be kept.

#### Scenario: A piano over a walking bass
- **WHEN** the bass plays another note on nearly every beat and the piano plays on the beats and two thirds into them
- **THEN** each of these beats is a quarter note of the draft

#### Scenario: A running bass in classical music
- **WHEN** the notes over the bass lie halfway between its notes
- **THEN** the beats are found as in other songs without drums

### Requirement: Without drums the notes divide the beat evenly
In a song without drums whose tempo nobody set, the draft SHALL look for another tempo when the notes lie on neither halves nor quarters of the followed beats. It SHALL take one only where the notes clearly do and the bars fit about as well or better. Where the notes lie on thirds, the bars at the new tempo SHALL also count four and fit clearly better.

#### Scenario: A plucked pattern leads the tracker astray
- **WHEN** a song without drums at 143 has low notes every beat and a half, and its beat was followed at 95
- **THEN** it is written at 143

#### Scenario: A beat that is divided in three
- **WHEN** a piece in 6/8 was followed at its dotted quarters
- **THEN** its tempo stays

#### Scenario: The musician sets the tempo
- **WHEN** they set 95 for the first song
- **THEN** the beat is followed at about 95, and no other tempo is looked for
