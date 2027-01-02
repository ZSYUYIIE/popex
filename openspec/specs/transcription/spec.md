# transcription Specification

## Purpose

Turns the recording, or its stems, into raw pitched-note events and percussion events, kept separate and never rewritten, as the evidence every score is built from.

## Requirements

### Requirement: Pitched notes per source line
The system SHALL transcribe pitched notes locally: from each separated vocal, bass and accompaniment stem when stems exist, otherwise from the full mix split by register into a top line, a lowest line and the chords between. Each note SHALL keep its confidence and source line.

#### Scenario: Transcribe with stems
- **WHEN** transcription runs on a separated recording
- **THEN** notes are saved per stem, with bass and vocals reduced to one line each and the accompaniment keeping its chords

#### Scenario: Transcribe without stems
- **WHEN** transcription runs on a recording without stems
- **THEN** the full mix is split into three labelled estimated lines, and the result says the lines are estimates of the mix

### Requirement: Percussion events kept apart
Percussion hits SHALL be saved as their own events (time, strength, broad kind, confidence), never mixed into pitched notes. One event SHALL hold every drum that sounds at that moment, such as a hi-hat with a kick.

#### Scenario: Drums are heard
- **WHEN** the recording contains drum hits
- **THEN** percussion events are saved separately from pitched notes, with unresolved hits labelled as unresolved

#### Scenario: A hi-hat sounds with the kick
- **WHEN** a hi-hat plays eighth notes over a kick on beats 1 and 3 and a snare on beats 2 and 4, in a drums stem or a full mix
- **THEN** the hi-hat is saved on the beats together with the kick and the snare, and between them on its own

### Requirement: Raw evidence is immutable
Raw transcription SHALL never be modified by later steps or by musician corrections.

#### Scenario: Correcting a note
- **WHEN** a musician corrects a note in the score
- **THEN** the raw transcription file is unchanged

### Requirement: No drums written where none play
A full mix, and a drums stem much quieter than the recording, SHALL get percussion events only where a drum part keeps coming back in more than one voice, and, in a recording that surely has such a part, also where one voice alone clearly keeps coming back. When none does, no percussion events SHALL be saved and the transcription SHALL say why. A drums stem at a drum kit's level SHALL keep every hit.

#### Scenario: A song without drums
- **WHEN** a recording of a strummed guitar and a voice is transcribed without stems
- **THEN** no drum part is written, and the result says that no steady drum part was heard

#### Scenario: A song without drums, separated
- **WHEN** the same recording is transcribed from stems and the guitar leaks faintly into the drums stem
- **THEN** no drum part is written, and the result says that noises in the faint drums stem were left out

#### Scenario: A quiet drummer
- **WHEN** a drums stem is faint but kick, snare and hi-hat keep coming back in it
- **THEN** its hits are saved

#### Scenario: A song that begins with a hi-hat
- **WHEN** only a hi-hat plays for the first half minute of a full mix and the whole kit after it
- **THEN** the hi-hat is written from the start

#### Scenario: Noises before the drums come in
- **WHEN** a few single noises sound like a hi-hat long before the drums begin
- **THEN** they are not written as drums

### Requirement: Drums heard anew by a newer detector
Drafting again SHALL transcribe a recording whose saved transcription came from an earlier detector, and a score with drum hits from it SHALL be marked out of date.

#### Scenario: A score from the earlier detector
- **WHEN** a score was built from `stem-notes-onset-v3` or earlier with drum hits
- **THEN** it is marked out of date with the reason `drum-voices`, stays readable, and drafting again hears the drums anew

### Requirement: A melody keeps notes that ring into the next
When vocals or bass are reduced to one line, a note that still sounds when the next one of the line begins SHALL keep both notes, with the earlier one ending where the next begins. A note that sounds inside a longer and stronger one, such as an overtone, SHALL be left out.

#### Scenario: Legato singing
- **WHEN** each sung note rings up to 300 ms into the next
- **THEN** every note of the phrase is in the line, none overlapping

#### Scenario: Overtone of a long bass note
- **WHEN** a faint octave begins inside a long bass note and fades after it
- **THEN** only the bass note is in the line

#### Scenario: Older score from stems
- **WHEN** a score from separated stems was built from `stem-notes-onset-v5` or earlier
- **THEN** the score is flagged and the musician can draft it again, with corrections kept

### Requirement: Notes start where they are struck
Every pitched note SHALL start at the moment its own pitch is struck in the audio, looked for near the start the note model reports. A note that begins softly and swells SHALL start where it begins to sound, not where it rises the most. Where no attack can be heard, the reported start SHALL stay.

#### Scenario: Late or early start
- **WHEN** the model reports a plucked bass note 80 ms late
- **THEN** the saved note starts within 25 ms of the pluck

#### Scenario: A voice that swells
- **WHEN** a sung note begins softly and reaches its full strength 120 ms later
- **THEN** the saved note starts within 25 ms of its soft beginning

#### Scenario: A held note that wavers
- **WHEN** the same pitch sounded until just before a note is heard again
- **THEN** its start does not go back into the note before

#### Scenario: Another instrument is struck
- **WHEN** another instrument plays a different pitch while a note is held
- **THEN** the held note's start does not move to it

#### Scenario: Older score
- **WHEN** a score with notes was built from `stem-notes-onset-v6` or earlier
- **THEN** the score is flagged and the musician can draft it again, with corrections kept

### Requirement: Overtones are not the melody
In a full mix without stems, a note struck together with a clearly stronger one on one of its harmonics SHALL not be taken for the top line for being the highest. A tune an octave or more above its accompaniment SHALL still be found. What is not picked SHALL stay among the chords, so nothing detected is dropped.

#### Scenario: Bright melody note
- **WHEN** a melody note sounds with a weaker overtone nineteen semitones above it
- **THEN** the top line has the melody note, and the overtone is among the chords

#### Scenario: A flute two octaves above a guitar
- **WHEN** a tune starts with the guitar's notes on one of their harmonics
- **THEN** its notes are in the melody

### Requirement: Held notes stay whole
A held note whose pitch or loudness wavers SHALL be saved as one note in the vocal, bass and accompaniment stems and in the full mix's top and lowest lines. A pitch that is struck again SHALL start a new note.

#### Scenario: Vibrato
- **WHEN** a singer holds one pitch for two seconds with vibrato
- **THEN** one note is saved, not several short ones

#### Scenario: Repeated pitch
- **WHEN** the same pitch is sung or played three times in a row, each with its own attack
- **THEN** three notes are saved

#### Scenario: Older score
- **WHEN** a score with notes was built from `stem-notes-onset-v7` or earlier
- **THEN** the score is flagged and the musician can draft it again, with corrections kept

### Requirement: Notes that leak into a stem are left out
Where an instrument rests, notes that only leak from other instruments into its separated stem SHALL be left out, and the transcription SHALL say how many. A quiet passage that the instrument plays itself SHALL be kept. Notes heard in near silence, such as after the music ends, SHALL be left out as well.

#### Scenario: The singer rests
- **WHEN** the band plays on through a singer's rest and leaks faintly into the vocal stem
- **THEN** the vocal line has no notes in the rest, and a warning counts what was left out

#### Scenario: A quiet verse
- **WHEN** the singer carries a verse softly while the other stems are silent
- **THEN** its notes are kept

#### Scenario: Older score from stems
- **WHEN** a score from separated stems was built from `stem-notes-onset-v8` or earlier
- **THEN** the score is flagged and the musician can draft it again, with corrections kept

### Requirement: One instrument playing alone is not a drum part
A piano, guitar or other struck instrument playing a piece by itself SHALL NOT be heard as drums, however loudly it plays. In a full mix, a drum hit with weak evidence SHALL be kept only as a possible one, and only within a steady drum part, where at least two kinds of drum keep coming back clearly.

#### Scenario: A loud piano piece
- **WHEN** a piano sonata with loud low octaves and short chords is transcribed from the full mix
- **THEN** no percussion events are written, and the bars are found from the notes

#### Scenario: Stormy chords
- **WHEN** the sudden low chords of a piano piece sound like kicks, and a few faintly like toms
- **THEN** no percussion events are written, because no second kind of drum is clear

#### Scenario: Quiet drums in a band
- **WHEN** drums play softly under a full band
- **THEN** their hits are written with a low confidence where a steady drum part shows

#### Scenario: Older drafts are flagged
- **WHEN** a score with drum hits was built from `stem-notes-onset-v9` or earlier
- **THEN** it is marked out of date with the reason `struck-notes`, stays readable, and drafting again hears the drums anew

### Requirement: The melody of a full mix is the likeliest tune
Without separated stems, the melody line SHALL hold the notes that are together the likeliest tune, judged by loudness, length, attack, register, movement and how much they sound like one voice or instrument all through the song, and not simply the highest ones. Where too few notes are heard to compare, it SHALL keep the highest. Notes that are not picked SHALL stay among the chords.

#### Scenario: A voice under a busy piano
- **WHEN** a song has a held voice and a softer piano that also plays above it
- **THEN** the melody line has the voice, and the piano's notes are among the chords

#### Scenario: A riff as loud as the voice
- **WHEN** a guitar plays as loud and as high as the voice, with a tone of its own
- **THEN** the melody line mostly holds the notes that sound like the voice

#### Scenario: Only a few notes
- **WHEN** a recording has fewer than 24 notes that could be the melody
- **THEN** the highest note at each moment is the melody

#### Scenario: Older drafts are flagged
- **WHEN** a score of a full mix was built from `stem-notes-onset-v10` or earlier
- **THEN** it is marked out of date with the reason `mix-melody` and stays readable

#### Scenario: Drafts from before the tone counted
- **WHEN** a score of a full mix was built from `stem-notes-onset-v14` or earlier, and no older reason applies
- **THEN** it is marked out of date with the reason `melody-tone` and stays readable

#### Scenario: A tune beside a loud band
- **WHEN** chords, bass and drums are about as loud as the tune
- **THEN** the melody line is judged by what a tune looks like in such a mix, not only by standing out from a soft band

#### Scenario: A tune in a finished recording
- **WHEN** the parts went through amplifiers and rooms and the whole is compressed, so that the tune stands out less
- **THEN** the melody line is judged by what a tune looks like in such a recording as well

### Requirement: Echoes are told from played notes
The transcription SHALL judge every note of the accompaniment, which is the accompaniment stem or, in a full mix, all that is neither melody nor lowest line: struck where it is, or probably an overtone or an echo of another note. A held note that is only heard again SHALL go on as one note. Any other echo SHALL be kept in the transcription with its evidence and marked.

#### Scenario: A drum hit during a held chord
- **WHEN** a chord is held and a drum makes its notes seem to start again
- **THEN** the chord's notes are one held note each

#### Scenario: The overtone of a bass note
- **WHEN** a loud bass note makes the octave or the twelfth above it sound
- **THEN** that note is in the transcription, marked as a probable overtone

#### Scenario: Few notes
- **WHEN** a recording has fewer notes than can be compared
- **THEN** nothing is marked

#### Scenario: Another instrument in the stem
- **WHEN** a separated accompaniment holds faint remains of the voice or the bass
- **THEN** most of their notes are marked, and nearly all notes of the accompaniment are not

#### Scenario: A band with loud drums and bass
- **WHEN** drums and bass are as loud as the chords and the tune
- **THEN** the echoes they stir up are marked as reliably as when they are far behind, and no fewer played notes are kept

#### Scenario: A song finished in a studio
- **WHEN** instruments are distorted, stand in a room and are compressed, so that echoes and overtones are nearly as loud as the notes
- **THEN** most of the played notes are kept, and most of the echoes and overtones are marked

### Requirement: Notes far below the voice are not sung
In a vocal stem, the transcription SHALL mark up to three notes in a row that lie more than an octave below the notes around them as probably another instrument. Marked notes SHALL stay in the transcription, SHALL be left out of the score, and SHALL be counted in its review notes.

#### Scenario: The bass in the vocal stem
- **WHEN** a voice sings around B4 and one A2 is heard between its notes
- **THEN** the A2 is marked, and the score's vocal line does not have it

#### Scenario: A second singer
- **WHEN** eight notes in a row lie two octaves below the ones before and after
- **THEN** none of them is marked

### Requirement: A repeated bass note is written as often as it is struck
In a full mix, the lowest line SHALL have a note for every time its pitch is struck again, and one note while it is held, also when a drum sounds during it. A strike SHALL only be written when it is clearly likelier than a held note.

#### Scenario: A bass that repeats one note
- **WHEN** a bass plays the root of the chord in even eighths under a singer and drums
- **THEN** the bass line has the eighths and not one long note

#### Scenario: A kick during a held bass note
- **WHEN** a bass note is held for a bar while a kick plays every beat
- **THEN** the bass line has one note

#### Scenario: Older drafts are flagged
- **WHEN** a score of a full mix was built from `stem-notes-onset-v15` or earlier, and no older reason applies
- **THEN** it is marked out of date with the reason `bass-strikes` and stays readable

### Requirement: Covered drums are known by the hits around them
In every source, the evidence for a drum at an onset SHALL include whether the same drum sounds half a beat, a beat, one bar and two bars away, and whether the onset sounds like the other hits of that drum in the same recording. A hit SHALL only be written where an onset was heard, and a faint sign where that drum does not recur SHALL NOT count as one.

#### Scenario: A kick under a bass note
- **WHEN** a kick falls on beats 1 and 3 of every bar and a loud bass note covers one of them
- **THEN** that kick is written too, with a confidence that follows its evidence

#### Scenario: A bass note without a kick
- **WHEN** a bass note starts and keeps ringing where no kick is played
- **THEN** its hum in the lows is not taken for the thump of a kick

#### Scenario: A faint thump off the pattern
- **WHEN** an equally faint sign of a kick shows at a place where no kick recurs
- **THEN** no kick is written there

#### Scenario: A single clear hit
- **WHEN** a drums stem holds one clear snare hit and nothing around it
- **THEN** the snare is written

#### Scenario: Older drafts are flagged
- **WHEN** a score with drum hits of a full mix was built from `stem-notes-onset-v16` or earlier, and no older reason applies
- **THEN** it is marked out of date with the reason `drum-rhythm` and stays readable

### Requirement: Recordings beside standard tuning are heard on their own semitones
The tuning of the whole recording SHALL be measured, and notes and chords SHALL be named by its own semitones when it lies noticeably beside A = 440 Hz. Event times SHALL stay those of the recording. A recording close to standard tuning, or whose sounds do not agree on a tuning, SHALL be heard at standard pitch.

#### Scenario: Sped up by a third of a semitone
- **WHEN** a song is played 35 cents higher than standard tuning
- **THEN** it gets the notes, chords and key of the song in tune, at the times they are heard

#### Scenario: Halfway between two keys
- **WHEN** a song lies 50 cents beside standard tuning
- **THEN** all its notes, its chords and its key are named by the same neighbour, the upper or the lower

#### Scenario: Only drums
- **WHEN** the recording holds no pitches that agree
- **THEN** standard tuning is assumed

### Requirement: A quiet recording is heard like a loud one
The notes heard in a whole recording SHALL NOT depend on how loudly it was made. A silent recording SHALL give no notes, and a nearly silent stem SHALL NOT be raised.

#### Scenario: A phone across the room
- **WHEN** a recording is forty decibels quieter than usual
- **THEN** it gets the same melody, bass line and chords as at a usual level

#### Scenario: Silence
- **WHEN** a recording holds only faint noise
- **THEN** no notes are written

### Requirement: Drums of a phone recording are heard
A full mix whose drums are blurred by a phone, a room, a hall or a poor copy SHALL still get its drum part when it goes through much of the recording. The transcription and the score SHALL then say that the drums sound far away or dull and that some hits are missing. Recordings whose drums are heard well SHALL keep the hits they have, and music without drums SHALL NOT get any this way.

#### Scenario: A memo from the rehearsal
- **WHEN** a band is recorded with a phone in the room
- **THEN** the draft has kicks, snares and hi-hats on their beats, and its bars follow them

#### Scenario: A guitar on a phone
- **WHEN** one instrument without drums is recorded with a phone
- **THEN** no drums are written

#### Scenario: A few bars that sound like drums
- **WHEN** something like a drum part is heard in a fifth of the recording only
- **THEN** no drums are written

### Requirement: Applause around the music is not written
Where a recording starts or ends with an audience for about three seconds or more, the notes and drum hits heard there SHALL be left out, and the review SHALL say how many seconds. Music at the ends of a recording SHALL be kept, also when only drums play. Applause between the two ends SHALL NOT be looked for.

#### Scenario: A live recording
- **WHEN** a song has thirteen seconds of applause before it and twenty after it
- **THEN** the first bar is the first bar of the music, and no bars are written for the applause

#### Scenario: Drums first
- **WHEN** a song starts with drums alone
- **THEN** their bars are written

### Requirement: Notes that stand wide in the stereo sound are heard
When the two sides of a recording hold a sound in opposite phase, the notes of that sound SHALL be listened to at the loudness it has on one side, not at what is left when both sides are added. A recording with one channel, or whose sides are alike, SHALL be heard as it is.

#### Scenario: A guitar recorded with two microphones
- **WHEN** the sides of a stereo recording work against each other at the pitches of a guitar
- **THEN** its notes are heard as in a recording of one of the sides

#### Scenario: A synthesizer made of two opposite sides
- **WHEN** such a synthesizer is most of what the recording holds
- **THEN** the sides are added as they are, so that it does not drown the other instruments

### Requirement: A tune alone is written as one line
Where a recording without separated stems holds one voice or instrument that sounds one note at a time, its notes SHALL be written as one line, each until the next begins: as a melody, or as a bass line when it is low. No accompaniment SHALL be written. What is probably an echo or an overtone SHALL stay in the raw result, marked, and out of the score. The review SHALL say that one line was heard.

#### Scenario: A hummed tune
- **WHEN** a musician hums a tune into a phone
- **THEN** the score has one melody part and nothing beside it

#### Scenario: A bass alone
- **WHEN** a bass guitar plays alone
- **THEN** its line is written as a bass part with tablature

#### Scenario: A song with an accompaniment
- **WHEN** chords or a second voice sound under the tune
- **THEN** melody, lowest line and chords are written as before

#### Scenario: A low note and its overtone
- **WHEN** a bass plays alone and one of its notes is doubted while the overtone that sounds with it is not
- **THEN** the note is written, and not its overtone

### Requirement: Soft notes of the accompaniment are judged and kept
In a full mix, notes that the note model hears below its usual limit SHALL be judged one by one, and those that are probably played SHALL join the chords line with their own confidence. They SHALL NOT change the melody, the bass line or any note heard before, except that a note ends where a soft one of its pitch begins. A recording written as one line SHALL get none. Beat, bars and key SHALL be told without them.

#### Scenario: An inner note of a chord
- **WHEN** a guitar chord sounds under a voice and drums and its middle note is soft
- **THEN** the chords line holds that note, marked as soft

#### Scenario: An overtone
- **WHEN** something is heard faintly where a loud low note has an overtone
- **THEN** it is not written

#### Scenario: A chord note that is covered at once
- **WHEN** a note of the accompaniment is struck clearly in a full mix and the band covers what follows
- **THEN** it is among the notes that are judged, and written when it was probably played

### Requirement: The melody of a mix goes on while its last note rings
Where a note of the likeliest tune still seems to sound when the next one begins, the melody line SHALL keep both, the earlier one ending where the next begins, unless the next one is doubtful. Notes struck together SHALL never both be in it.

#### Scenario: A voice in a hall
- **WHEN** a sung note rings through the next one, or a chord holds the same pitch
- **THEN** both notes are in the melody

#### Scenario: A soft note under a held one
- **WHEN** the accompaniment plays while the voice holds a long note
- **THEN** the long note stays whole

### Requirement: The bass of a full mix is the likeliest low line
Without separated stems, the bass line SHALL hold the notes up to E3 that are together the likeliest bass, one at a time, judged by loudness, length, attack, tone and how they fit the low notes around them, and not simply the lowest ones. Where the line repeats a note, both SHALL stay, unless a new strike is unlikely there. Where too few low notes are heard to compare, it SHALL keep the lowest. Notes that are not picked SHALL stay among the chords.

#### Scenario: A bass that repeats a note
- **WHEN** the bass plays the same note on every beat
- **THEN** the line has one note for each beat

#### Scenario: A kick under a held note
- **WHEN** a kick drum sounds while the bass holds a note
- **THEN** the note stays whole

#### Scenario: Something sounds below the bass
- **WHEN** a tom or an undertone is heard below a clear bass note
- **THEN** the bass note is in the line

#### Scenario: A held note that swells after every kick
- **WHEN** a compressed recording turns a held bass note down at each kick drum and lets it come up again
- **THEN** the note stays whole in most cases, and is not written again at every kick

### Requirement: Played octaves are told from overtones in a full mix
A note heard in a full mix that may be an overtone of a lower one SHALL be judged by how loud the partials of both are beside those of the lower note alone, compared with what is usual for that pitch in the recording, and by how likely the notes around it are. A note that is probably an overtone SHALL be marked, kept in the transcription and left out of the score.

#### Scenario: An octave is played now and then
- **WHEN** a bass note sounds alone in most bars and with its octave in two of them
- **THEN** the octave stands out from the usual tone of the instrument in these two bars

#### Scenario: Too little to compare
- **WHEN** a recording has fewer than 24 notes
- **THEN** no note is marked as an overtone

### Requirement: The tune is chosen among the notes that are played
In a full mix, how likely a note is played SHALL count in the choice of the melody, so that overtones stay out of it. A soft note that may be played SHALL be able to join the melody. It SHALL then carry the mark of soft notes, and beat, bars and key SHALL be told without it.

#### Scenario: A soft end of a phrase
- **WHEN** the voice lets a phrase end so softly that only the second hearing finds the last note
- **THEN** the note is in the melody, marked as soft, and not among the chords as well

#### Scenario: An overtone above the voice
- **WHEN** a loud note has an overtone where the tune could go on
- **THEN** the overtone is not written as a note of the melody

### Requirement: An accompaniment stem is judged like a full mix
The notes of a separated accompaniment SHALL be judged by their partials, by what is usual in the recording and by a second look at the notes around them, as in a full mix. Soft notes that are heard only at a lower limit and are probably played SHALL join it with the mark of soft notes, and beat, bars and key SHALL be told without them.

#### Scenario: A soft inner note in a stem
- **WHEN** a guitar plays a chord whose middle note only the second hearing finds
- **THEN** the note is in the accompaniment, marked as soft

#### Scenario: Remains of the bass
- **WHEN** the separation leaves a faint bass in the accompaniment stem
- **THEN** its overtones are marked and left out of the score

### Requirement: The melody of a voice stem is its likeliest line
The notes of a voice stem SHALL be judged by how likely each is sung, and the melody SHALL be the line of notes that is together the likeliest, one at a time. A note that is probably not sung SHALL be left out even where nothing else sounds, and the transcription SHALL say how many were. Soft notes that are heard only at a lower limit MAY join the line with their mark. With too few notes to compare, the stronger of two notes that sound together SHALL stay.

#### Scenario: An interlude
- **WHEN** the voice rests for four bars and the separation leaves the band faintly in its stem
- **THEN** the melody has rests there

#### Scenario: A wavering note
- **WHEN** a held note is heard in two pieces because the voice wavers
- **THEN** it is one note from its first start on

#### Scenario: A backing instrument louder than the voice
- **WHEN** a remaining note of another instrument is stronger than the sung note at the same time
- **THEN** the sung note is in the melody

### Requirement: Chords struck again and again are played, not echoes
Where an accompaniment strikes the same chord repeatedly while the last one still sounds, as a strummed guitar or a hammered piano does, the notes of the strikes SHALL be judged as played as reliably as those of broken or changing chords, in a full mix and in a separated accompaniment. Notes that only sound on while drums or other instruments strike SHALL still be told apart from them.

#### Scenario: A chord struck on every eighth
- **WHEN** the accompaniment strikes one chord on every eighth for a bar
- **THEN** nearly all of its notes are in the score, each at its own strike

#### Scenario: A chord held under the drums
- **WHEN** a chord is held for a bar while the drums play eighths
- **THEN** it is written as one long chord, and what is heard again at the drum hits is marked as an echo

### Requirement: A long song keeps all of its notes
Transcription and score SHALL have room for every note and drum hit of half an hour of a dense song. Where a recording holds even more, the longest line SHALL give up its faintest notes and the draft SHALL say how many, so that the recording still gets its score.

#### Scenario: A dense song of six minutes
- **WHEN** the accompaniment of a song holds 3000 notes
- **THEN** all of them are in the transcription and in the score

#### Scenario: Stems of a very long recording
- **WHEN** the notes of all stems together are more than a score can hold
- **THEN** the score is written without the faintest notes of the longest line, and a warning says how many were left out

#### Scenario: A score from before
- **WHEN** a score with thousands of notes was drafted when a line could hold 2400
- **THEN** it is marked as out of date, says that it could have lost its softest notes, and drafting again brings them back

### Requirement: Doubtful notes are those that may not have been played
The draft SHALL mark a note as doubtful when it is not sure that it was played, and not because it was heard softly. The transcription SHALL keep the chance of every judged note. A note that a musician corrects SHALL lose its mark. Where a line is not judged, notes that were heard faintly SHALL be marked. The melody and the bass of a full mix SHALL be judged by how likely a note belongs to that line, where this is known. Each line SHALL have its own limit.

#### Scenario: A soft note of a chord
- **WHEN** an inner note of a chord is soft and is probably played
- **THEN** it is not marked

#### Scenario: A loud overtone
- **WHEN** a note is loud and may be an overtone of the note an octave below
- **THEN** it is marked as doubtful in the piano roll and in the table, and the review says how many such notes there are

#### Scenario: A likely note of the tune
- **WHEN** a note of the melody or the bass of a mix has a chance that is low for a chord note, but most notes of that line with this chance are right
- **THEN** it is not marked

#### Scenario: A note of another instrument in the tune
- **WHEN** a note of the melody is surely played, but it is not likely that it belongs to the tune
- **THEN** it is marked as doubtful

#### Scenario: The musician corrects a doubtful note
- **WHEN** the pitch, the time or the line of a doubtful note is changed
- **THEN** its mark is gone, and "Undo" brings it back

#### Scenario: A score from before
- **WHEN** a score was drafted when every faint note was marked
- **THEN** it keeps its marks, is out of date, and says that drafting again shows which notes really are doubtful

### Requirement: A low voice alone is not a bass
A recording of one voice or instrument alone SHALL be written as a bass only when its middle note lies below E3 and it goes below E2. Otherwise it SHALL be written as a melody, in a clef that fits its range. One wrong low note SHALL NOT make a voice a bass.

#### Scenario: A man sings alone
- **WHEN** a man sings a tune between A2 and G sharp 3 without accompaniment
- **THEN** the score has a melody part, without bass tablature

#### Scenario: A bass guitar alone
- **WHEN** a bass guitar plays a line that goes down to A1
- **THEN** the score has a bass part with tablature

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes but neither drums nor chord symbols was built from `stem-notes-onset-v33` or earlier
- **THEN** it is marked out of date with the reason `low-voice` and stays readable

### Requirement: A band heard thinly is not a solo
A recording without separated stems whose notes reach over more than 30 semitones SHALL be written as one line only when its notes hardly ever sound together. Otherwise it SHALL be written with melody, bass, accompaniment and chord symbols, however few of its notes are heard. The highest and the lowest twentieth of the notes SHALL NOT count, so that single wrong notes change nothing.

#### Scenario: A dense band recording
- **WHEN** a band plays in a dense mix, and PopEx hears bass, chord and melody notes that hardly overlap
- **THEN** the score has the parts of a band and chord symbols

#### Scenario: A violin alone over its whole range
- **WHEN** a violin plays alone over three octaves and its notes hardly ring into each other
- **THEN** the score has one melody part

#### Scenario: Older drafts are flagged
- **WHEN** a score with notes and drums but without chord symbols was built without stems from `stem-notes-onset-v37` or earlier
- **THEN** it is marked out of date with the reason `band-as-line` and stays readable

### Requirement: Drums are heard in finished recordings
The drums of a full mix SHALL be told apart in recordings whose parts went through amplifiers, rooms, tone controls and compression, as in a studio, as well as in plain ones. A drummer who plays no hi-hat SHALL be possible: the hiss of a snare alone is not evidence of one.

#### Scenario: A compressed pop song
- **WHEN** a song with kick, snare and hi-hat is compressed and its guitars go through an amplifier
- **THEN** most hits of each of the three are in the draft

#### Scenario: Only kick and snare
- **WHEN** the drummer plays kick and snare and never a hi-hat or cymbal
- **THEN** most of the snare hits are written without a hi-hat

### Requirement: A repeated note of the tune is written as often as it is played
In the melody of a full mix, a note that is sung or played again on the same pitch SHALL be a new note where its own harmonics, the sounds beside them and the rhythm of the tune say so. A held note that only wavers or swells SHALL stay one note, also where the note model reports it in pieces. A rest before a repeated note SHALL stay a rest.

#### Scenario: Two syllables on one pitch
- **WHEN** a tune over chords, bass and drums plays the same note four times in a bar without a rest
- **THEN** the melody has four notes in that bar

#### Scenario: A held note over drums
- **WHEN** the tune holds a note for a bar while drums play every beat
- **THEN** the melody has one note in that bar

### Requirement: Consonants are not drums
In a full mix, an s, t or breath of a singer SHALL NOT be written as a hi-hat or snare merely because it is a short noise. Hits that the drummer plays under the voice SHALL still be found. A voice without a drummer SHALL get no drum part.

#### Scenario: A singer over a band
- **WHEN** someone sings words between and on the eighths of a hi-hat, as loud as the band
- **THEN** nine in ten of the written hi-hats are played ones, and nine in ten of the played ones are written

#### Scenario: A hi-hat counts in
- **WHEN** a drums stem begins with a hi-hat alone
- **THEN** its strokes are written as hi-hats

#### Scenario: A singer and chords
- **WHEN** someone sings words over chords and bass without a drummer
- **THEN** no drums are written

### Requirement: A file without high sounds is named when no drums are heard
When no drums are heard in a file with at most 11,025 samples per second, the score SHALL say up to which pitch the file holds sound, that drums are often missed in such files, and that a better copy helps. It SHALL NOT say so about other files without drums.

#### Scenario: A band over the phone
- **WHEN** a song from a file with 8,000 samples per second is drafted and no drums are heard
- **THEN** the notes on the score say that the file holds no sounds above 4,000 hertz and to look for a better copy if somebody drums

#### Scenario: A piano recorded well
- **WHEN** a piano piece in an ordinary file is drafted
- **THEN** the notes say nothing about missing drums

### Requirement: The lowest notes of a bass are known by their overtones
The bass line SHALL hold notes from B0 to Eb1 where their own harmonics are heard, in a full mix and in a bass stem, although the note model hears only overtones of most. A note that rings on SHALL NOT be written again. With fewer than three such notes, or none that the note model heard by itself, the line SHALL stay as heard. A note that a deep note replaces in a full mix SHALL stay among the chords.

#### Scenario: A five-string bass in a band
- **WHEN** a bass plays the low B in a mix with drums and chords
- **THEN** most of these notes are written as B0, not an octave higher

#### Scenario: A guitar plays the riff an octave above
- **WHEN** a distorted guitar plays the line of a bass in drop C in fifths, an octave above
- **THEN** the bass line has the low notes

#### Scenario: A bass that stays above
- **WHEN** the lowest note of a bass is E1 or higher
- **THEN** its line comes out as before

#### Scenario: A four-string bass in a finished mix
- **WHEN** some notes of a bass with four strings sound as if they were an octave lower, and the note model hears no note below E1
- **THEN** no note below E1 is written

### Requirement: What the tune was in one verse counts in the next
In a full mix, PopEx SHALL look for passages of the recording that sound alike and SHALL let what stands at the same place there, and whether it looked like the tune, count for whether a note belongs to the tune. It SHALL NOT add a note that was not heard, and SHALL NOT ask another recording. Notes that are not in the tune SHALL stay in the chord line.

#### Scenario: Covered for a moment
- **WHEN** a note of the tune is covered in the second verse and is plain at the same place of the first and the third
- **THEN** the note is in the melody of the second verse too

#### Scenario: Accompaniment that stands out once
- **WHEN** a piano note looks like the tune in one chorus and like accompaniment in the others
- **THEN** it is more likely written in the chord line

#### Scenario: Nothing comes again
- **WHEN** no passage of a recording is like another
- **THEN** the tune is chosen by the sound of the notes and by the notes around them

#### Scenario: Not played by a machine
- **WHEN** a verse is played a little slower than the one before, with notes a little early or late
- **THEN** it still counts as the same music

### Requirement: The strokes of a lively drummer
Drums SHALL be heard whatever the balance between the limbs: a kick that is played softly under a loud hi-hat is a kick, and a loud hi-hat is not a snare. The model SHALL be taught by made-up drummers whose limbs have a touch and a timing of their own, and not by recordings.

#### Scenario: A soft kick under a loud hi-hat
- **WHEN** a drummer plays soft kicks, some of them between the beats, under loud hi-hats in sixteenths
- **THEN** the kicks, the snares and the hi-hats are each written, in a drums stem and in a full mix

#### Scenario: A poor recording
- **WHEN** the second opinion for phone recordings, halls and poor copies is taken
- **THEN** it keeps the evidence that it needed before, whatever the usual model needs

### Requirement: Notes that begin under a drum are heard
A full mix SHALL be heard twice, as it is and without what is short and noisy, and both views SHALL count when notes are found and judged. What was taken out SHALL NOT change the audio that is kept, played or used for the drums. Stems and recordings of one voice or instrument SHALL be heard once, as they are.

#### Scenario: A note of the tune under a snare
- **WHEN** a note of the tune starts together with a loud snare
- **THEN** the start of the note stands out more clearly than in the mix alone

#### Scenario: A long recording
- **WHEN** a recording lasts ten minutes
- **THEN** the drums are taken out piece by piece, without a seam and without more memory than for a short one

#### Scenario: A stem
- **WHEN** the source is a separated stem
- **THEN** it is heard once, as before

#### Scenario: A voice alone
- **WHEN** what is heard is one voice or one instrument
- **THEN** its notes are taken from the recording as it is

### Requirement: Low voices are heard in a full mix
The melody of a full mix SHALL be looked for down to G2, and how a tune is told from its accompaniment SHALL be learned from low voices as well as from high ones. A note SHALL never be written in the melody and in the lowest line at once. Where too few notes are heard to tell a tune, the highest note from G3 on SHALL be taken for it.

#### Scenario: A baritone
- **WHEN** the tune is sung around G3 and goes down to D3, below the chords of the accompaniment
- **THEN** the melody line has the voice, and the chords stay in the accompaniment

#### Scenario: A voice near the bass
- **WHEN** the lowest line plays a note that a low voice could sing
- **THEN** the note is in the lowest line only

#### Scenario: A second tune in the accompaniment
- **WHEN** an instrument plays a tune of its own below the voice
- **THEN** each note is judged again by those that already look like the tune, twice, so that the song settles on one of the two

#### Scenario: A high voice
- **WHEN** the tune lies above the accompaniment
- **THEN** the melody is found as before

### Requirement: Soft hits under a full band are heard
Drum hits SHALL be looked for in the recording without its lasting tones, and what kind of drum a hit is SHALL be judged both there and in the whole recording. A hit SHALL only be written where one was heard. A recording without drums SHALL still get no drum part.

#### Scenario: A soft kick under a band
- **WHEN** a kick is struck softly while a guitar, a bass and a voice sound on
- **THEN** its onset is heard, and it is written when it sounds like a kick

#### Scenario: A band without a drummer
- **WHEN** a recording holds instruments and a voice but no drums
- **THEN** no drums are written

### Requirement: Drums are heard on recorded kits
The kicks, snares and hi-hats of a drum kit SHALL be recognised by what drums have in common, and not only on kits that a synthesiser plays. This SHALL hold for a kit heard by near microphones and for one heard from a distance. How well drums are recognised SHALL be measured on kits that were left out of teaching.

#### Scenario: A plain beat on a recorded kit
- **WHEN** kicks, snares and hi-hats of a recorded drum kit play a plain beat without other instruments
- **THEN** every kick and snare is written, and nearly every hi-hat

#### Scenario: A drum part without a hi-hat
- **WHEN** only kicks and snares are played
- **THEN** few or no hi-hats are written

### Requirement: Doubtful drums need a second witness
A drum part heard in a full mix in which few hits are sure SHALL be written only when the trees taught with phone recordings and halls hear a drum part in the same recording too, or when snares or toms come back clearly in it and enough of its hits are sure or most are clear. Otherwise no drums SHALL be written and the transcription SHALL say so. A part with many sure hits SHALL need no second witness.

#### Scenario: Plucks that resemble drums
- **WHEN** a song without drums has many short notes that weakly resemble drums, none of them surely
- **THEN** no drum part is written, and the result says that no steady drum part was heard

#### Scenario: A distant kit
- **WHEN** a real kit is heard so distantly that few hits are sure, and both sets of trees hear a drum part
- **THEN** the drum part is written

#### Scenario: Drums behind distorted guitars
- **WHEN** hardly any hit of a dense metal song is sure, but most are clear and snares are among them
- **THEN** the drum part is written

#### Scenario: Distorted guitars alone
- **WHEN** chugging guitars without a drummer resemble kicks and hi-hats, and no snare is clear
- **THEN** no drum part is written

### Requirement: Open hi-hats are told from cymbals and closed hi-hats
A hi-hat or cymbal that clearly rings like an open hi-hat SHALL be saved as an open hi-hat, judged by how it rings until the next stroke and by the other hi-hats and cymbals of the same recording. Where this is not clear, the closed hi-hat or cymbal SHALL stay.

#### Scenario: The last eighth of the bar
- **WHEN** a drummer plays closed hi-hats in eighths and opens the hi-hat on the last one of every bar, until the next stroke closes it
- **THEN** most of these are written as open hi-hats, and the others as closed ones

#### Scenario: A hi-hat that is never opened
- **WHEN** the hi-hat stays closed all through a song
- **THEN** no or hardly any open hi-hat is written

#### Scenario: A phone recording
- **WHEN** the drums of a recording sound far away or dull
- **THEN** its hi-hats and cymbals keep the broad voices that they had

#### Scenario: Too few to compare
- **WHEN** a recording holds only a few hi-hats and cymbals
- **THEN** none of them is written as an open hi-hat

### Requirement: Naming open hi-hats changes nothing else
Telling open hi-hats apart SHALL NOT add, remove or move a hit, change its confidence, or change a kick, snare or tom.

#### Scenario: The other drums
- **WHEN** a song is heard with and without this judgement
- **THEN** both hold the same hits at the same times with the same confidence, and only closed hi-hats and cymbals have become open hi-hats

#### Scenario: The judgement cannot be made
- **WHEN** the judgement fails
- **THEN** the drum part is still written with its broad voices

### Requirement: One quick line over a bass is the melody
When hardly any two notes above the bass of a full mix start together and the starts are quick, the transcription SHALL take all notes that are likely played there as the melody. What is left beside the line SHALL be marked as a probable echo unless it is heard very surely. Music with chords beside its tune, and slow music, SHALL be split as before.

#### Scenario: One guitar over bass and drums
- **WHEN** a guitar plays sixteenths alone above a bass
- **THEN** its notes are the melody

#### Scenario: Chords beside the tune
- **WHEN** another instrument strikes chords with the line
- **THEN** the tune is picked as in any other song

#### Scenario: A slow tune over broken chords
- **WHEN** notes start alone but less than two and a half times a second
- **THEN** the tune is picked as in any other song

### Requirement: The tune over a walking bass is chosen less strictly
When the bass of a full mix walks, with one note on every beat and nearly always another one, the transcription SHALL take more of the doubtful notes into the melody than in other music, as long as nothing likelier sounds there. Notes of the bass SHALL stay out of it.

#### Scenario: A solo over a walking bass
- **WHEN** a bass walks and a quick line plays above it
- **THEN** doubtful notes of that line are in the melody where nothing likelier sounds

#### Scenario: A bass that repeats its note
- **WHEN** the bass plays the same note on every beat
- **THEN** the tune is chosen as in other music

### Requirement: The bass line weighs how likely a note is played
When the chance that each note of a full mix is played is known, the choice of the bass line SHALL weigh it beside how much the note looks like a bass, so that a low note that is surely played is not left to the chords only because the bass is of an unusual style. A note that sounds while the line surely holds another one SHALL count as less likely. Notes not chosen SHALL stay in the transcription, unless they were heard only softly.

#### Scenario: A bass the trees are unsure of
- **WHEN** low notes look only a little like a bass but are surely played
- **THEN** the bass line has them

#### Scenario: Echoes among the low notes
- **WHEN** a low note looks like a bass but is most likely an echo
- **THEN** the bass line leaves it out

#### Scenario: A piano plays low while the bass holds a note
- **WHEN** the left hand of a piano plays a note up to E3 during a bass note that is surely held
- **THEN** the bass line keeps its held note whole in most cases

### Requirement: A bass hidden by guitars is found
When many bass notes of a full mix are surely covered by instruments an octave above, the bass line SHALL hold the covered notes from E1 to E2 by their own harmonics. What the line had there SHALL stay among the chords. Where few notes are covered that way, the line SHALL stay as heard.

#### Scenario: Guitars double the riff
- **WHEN** distorted guitars play the line of the bass an octave above it through a song
- **THEN** most of the bass line is written at the pitch the bass plays

#### Scenario: A bass that is heard well
- **WHEN** the note model hears the bass of a pop song by itself
- **THEN** its line comes out as before

#### Scenario: A few doubtful places
- **WHEN** only a few notes of a song look as if something were hidden below them
- **THEN** nothing is added to the bass line

### Requirement: The tune under loud guitars is chosen by what is surely played
Where guitars hide the bass of a full mix, the melody SHALL be chosen with the chance that a note is played counting as much as how much it looks like a tune.

#### Scenario: A lead over rhythm guitars
- **WHEN** a lead guitar plays above rhythm guitars that hide the bass, and its notes are surely played but look little like a tune
- **THEN** the melody has them

#### Scenario: A pop song
- **WHEN** the bass of a song is not hidden
- **THEN** the chance that a note is played counts no more than in other music

### Requirement: The tune of swing also follows what is surely played
Over a walking bass, the melody of a full mix SHALL be chosen with the chance that a note is played counting beside how much it looks like a tune.

#### Scenario: A surely played note over a walking bass
- **WHEN** a note over a walking bass looks little like a tune but is surely played
- **THEN** it is likelier to be in the melody than by its looks alone

#### Scenario: No walking bass
- **WHEN** the bass does not walk and no guitars hide it
- **THEN** the melody is chosen as before

### Requirement: A walking bass is known with some notes between its beats
A quick bass that nearly always moves to another note SHALL count as walking when about half of its steps are one or two beats long. The busy bass of fusion SHALL NOT.

#### Scenario: Swing mastered loud
- **WHEN** a walking bass is heard with some further notes between the beats
- **THEN** the melody is chosen as for swing

### Requirement: No bass is written while the bass rests
In a full mix with drums, low notes that lie clearly above the bass of the rest of the song SHALL go to the accompaniment where the drums are silent for at least six seconds. No note SHALL be dropped. A bass that plays there as low as elsewhere, and low notes that sound with drums, SHALL stay in the bass part.

#### Scenario: A piano begins alone
- **WHEN** a piano plays eight bars alone and then bass and drums enter
- **THEN** the left hand of those bars is in the accompaniment, and the bass part begins where the bass enters

#### Scenario: The bass begins alone
- **WHEN** the bass plays its line alone before the drums enter
- **THEN** its notes stay in the bass part

#### Scenario: A high bass solo
- **WHEN** the bass plays high for some bars while the drums go on
- **THEN** its notes stay in the bass part

### Requirement: A bass is known by its pattern
In a full mix the choice of the bass line SHALL also weigh whether a low note stands where the bass plays in the rounds of its pattern before and after, and whether it has the same pitch there. The bass line MAY take notes that were heard only softly. Such a note SHALL be in no other line.

#### Scenario: A bass note under a kick drum
- **WHEN** a low note is heard softly where the same bass note is clearly played in the bars around it
- **THEN** it counts as more likely to be the bass

#### Scenario: An echo beside the pattern
- **WHEN** a low note stands at a place where the bass never plays
- **THEN** it counts as less likely to be the bass

#### Scenario: A song too short to compare
- **WHEN** the song ends before any pattern could come again
- **THEN** the bass is chosen without an error

### Requirement: The tune of other styles than pop is known
In a full mix, the choice of the melody SHALL also count what trees say that have learned from pieces in many styles, beside what those say that have learned from pop and art songs. They SHALL be told which notes the bass has. Where it is not known how likely each note is played, the melody SHALL be chosen without them.

#### Scenario: A lead in samba or metal
- **WHEN** a lead plays in a style where it does not stand out as a singer does in pop
- **THEN** more of its notes are in the melody, and fewer are left among the chords

#### Scenario: A pop song
- **WHEN** a voice sings over piano, bass and drums
- **THEN** the melody is found about as well as without the further trees

### Requirement: The accompaniment is judged beside the tune and the bass
Once the melody and the bass of a full mix are chosen, every other note SHALL be judged again: by how it lies to them, by what sounds with it, and by how much of the music around it has the same pitch. Trees that have learned from pieces in many styles SHALL decide together with the first opinion. The notes of the melody and the bass SHALL keep theirs. A recording of one line alone SHALL NOT be judged again, and no accompaniment SHALL be left out altogether by it.

#### Scenario: An octave above the bass
- **WHEN** a note is heard an octave above each bass note, and no instrument plays it
- **THEN** it is more likely to be marked as an echo than before the bass was known

#### Scenario: A strummed chord taken for an echo
- **WHEN** a guitar strikes a chord again and some of its notes were taken for echoes
- **THEN** more of them are in the accompaniment

#### Scenario: One voice
- **WHEN** a recording holds one voice alone
- **THEN** it is written as one line, as before

### Requirement: Repeated chords are completed from the strikes around them
In the accompaniment of a full mix, a note that the chords struck up to four seconds before or after a strike have and it has not SHALL be added when it is at least as likely played there as not. It SHALL keep this chance apart from that of a heard note, and SHALL be marked as doubtful like any other unlikely note. Beat, bars, key and chord symbols SHALL be told without such notes.

#### Scenario: One strike lacks a note
- **WHEN** a chord of three notes is struck on every beat and one of them is not heard in a single strike, though it is probably played there
- **THEN** that strike is written with all three notes

#### Scenario: A note taken for one that goes on
- **WHEN** a note is heard as held while the chord is struck again, and it is probably struck too
- **THEN** the held note ends there and a new one begins

#### Scenario: The melody plays the note
- **WHEN** the note that a strike lacks is played by the melody or the bass at that moment
- **THEN** it is not added to the accompaniment

### Requirement: A nearly empty melody is filled
Where the melody of a full mix sounds for only a small part of the song, the transcription SHALL let less likely notes in step by step until it is long enough or a fixed limit is reached. Melodies that are long enough SHALL stay as they are.

#### Scenario: Another instrument sounds like the tune
- **WHEN** the notes of the tune are unlikely by themselves but likelier than all others
- **THEN** they are written as the melody

#### Scenario: A tune with rests
- **WHEN** the melody sounds for more than a third of the song
- **THEN** no note is added
