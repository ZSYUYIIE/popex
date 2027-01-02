# chord-symbols Specification

## Purpose

Puts chord symbols above the score: heard in the audio, placed on the bars where they sound, and left out wherever the evidence is not clear.

## Requirements

### Requirement: Chords placed on bars only where clear
The score SHALL show at most one chord per bar when one chord covers at least half of the bar without a rival covering a quarter. Otherwise it SHALL show changes at the bar's halves, on a 6/8 bar's second dotted quarter, or on beats, but only where each half or beat has one clear chord; anything else shows no symbol.

#### Scenario: Mid-bar change
- **WHEN** a 4/4 bar plays Am for two beats and F for two
- **THEN** the bar shows "Am then F from beat 3"

#### Scenario: Unclear bar
- **WHEN** a bar's harmony is split without a clear winner in any half or beat
- **THEN** the bar shows no chord symbol, its harmony windows stay visible as review evidence, and it is counted in the review notes

### Requirement: Chords export as structured harmony
Chord symbols SHALL export as MusicXML harmony (root, kind, printed text, slash bass) placed where they sound in the bar. Alterations, added notes, suspended sevenths and left out notes SHALL be exported as degrees, with the name printed as typed. A symbol the strict parser does not understand in full SHALL be exported unchanged as words.

#### Scenario: Unknown chord text
- **WHEN** a musician enters a chord such as `Cmaj7 ad lib`
- **THEN** the MusicXML keeps it exactly as words above the bar instead of guessing a kind

#### Scenario: An altered chord
- **WHEN** a musician enters `F#7(b9,#11)/A#`
- **THEN** the MusicXML has a dominant chord on F sharp over A sharp with an added lowered 9 and raised 11, and the sheet shows the name as typed

### Requirement: Shapes for a chosen capo
When the musician has chosen a guitar capo, the score SHALL show, with each chord symbol whose root and kind are clear, the shape that sounds that chord behind the capo, spelled for the key of that bar and counting a guitar tuned a half or whole step down. Chord symbols SHALL stay at concert pitch everywhere. Shapes SHALL be derived from the score being shown, SHALL NOT be exported as MusicXML harmony, and PopEx SHALL NOT recommend a capo or substitute easier chords.

#### Scenario: Capo on fret 3
- **WHEN** a score in Eb major with a capo on fret 3 has the chords Eb, Bb, Cm and Ab
- **THEN** their shapes are C, G, Am and F
- **AND** the MusicXML harmony still names Eb, Bb, Cm and Ab, and the guitar part carries the shapes as bracketed words

#### Scenario: Playing from chord symbols without guitar tablature
- **WHEN** a capo is chosen and no line has guitar tablature
- **THEN** the shapes and the capo mark are written with the chord symbols

#### Scenario: A lowered guitar
- **WHEN** the guitar is tuned a half step down and the capo is on fret 1
- **THEN** each shape has the same name as its concert chord

#### Scenario: Correcting a chord
- **WHEN** the musician changes a bar's chord symbol
- **THEN** the shape shown for that bar follows the corrected chord

#### Scenario: Text that is not understood
- **WHEN** a chord symbol is text that is no chord name
- **THEN** it is shown unchanged and gets no shape

#### Scenario: No capo
- **WHEN** no capo is chosen
- **THEN** no shapes are shown and the exports are unchanged

#### Scenario: The last chorus in another key
- **WHEN** a song in Eb major moves to E major and the capo is on fret 3
- **THEN** the chords E, B, C#m and A after the change have the shapes Db, Ab, Bbm and Gb, in the review and in the notation

#### Scenario: Correcting on the piano roll
- **WHEN** a capo is chosen and the piano roll is shown
- **THEN** each chord has its shape under it, and the chosen chord and the others it could be are named with their shapes

#### Scenario: Chords with additions
- **WHEN** a chord is corrected to Cadd9 or D7sus4 and the capo is on fret 3
- **THEN** its shape is Aadd9 or B7sus4

### Requirement: Chords heard in the audio and the notes
The harmony step SHALL listen to the recording on every beat of the bar grid, from the separated accompaniment and bass when they sound and the harmonic part of the full mix otherwise, and SHALL weigh the transcribed notes as a second witness. It SHALL name major, minor, diminished, 7, maj7, m7 or no chord, each with a confidence, and leave weak segments unnamed.

#### Scenario: A clear progression
- **WHEN** a recording plays a clear progression of triads
- **THEN** the heard chords follow the progression, and drum-only or silent stretches get no chord

#### Scenario: A chord outside the key
- **WHEN** a borrowed chord's third is faint in the sound but present in the transcribed notes
- **THEN** the chord is written with that third, not with the key's

#### Scenario: Sevenths from the notes
- **WHEN** the transcribed notes other than the melody clearly hold a minor seventh through a chord
- **THEN** the chord is written with its seventh, also without separated stems

#### Scenario: Seventh only in the melody
- **WHEN** only the melody passes through a chord's seventh
- **THEN** no seventh is claimed

#### Scenario: The last chorus a semitone up
- **WHEN** a song moves to another key for good and the third of a chord is weak
- **THEN** major or minor is settled by the key of that part, before and after the change

#### Scenario: A diminished chord
- **WHEN** a passing chord on B holds D and F, with B in the bass
- **THEN** it is written Bdim

#### Scenario: A dominant seventh
- **WHEN** a chord holds B, D and F over a bass on G
- **THEN** it is written as a chord on G, not as Bdim

### Requirement: The key settles what the sound leaves open
Where the third of a chord is weak, the harmony step SHALL prefer a chord inside the scale of the song, or of the part of the song when it moves to another key for good. The preference SHALL be small where transcribed notes hold the third.

#### Scenario: A major chord outside the scale
- **WHEN** a song in C has an E major chord whose G sharp is among the transcribed notes
- **THEN** it is written E, not Em

### Requirement: A chord symbol names a bass that is not its root
Where the bass line written under a chord starts on its third, fifth or seventh and holds that note for most of its time, the symbol SHALL name it after a slash. The symbol SHALL agree with the written bass line. A bass that starts on the root, walks, or plays a note outside the chord SHALL leave the symbol as it is. Key and song sections SHALL be told by the chord without its bass.

#### Scenario: The third in the bass
- **WHEN** the chord of a bar is C and the bass holds E
- **THEN** the symbol is `C/E`, on the page and in the exports

#### Scenario: Root and fifth in turn
- **WHEN** the bass plays C, G, C, G under a C chord
- **THEN** the symbol is `C`

#### Scenario: Two chords in a bar
- **WHEN** a bar holds C and then G, and the bass moves from C to B
- **THEN** the symbols are `C` and `G/B`

### Requirement: A tune alone gets no chord symbols
Where only one line is heard, the score SHALL NOT name chords, and SHALL say so. The musician can still add them.

#### Scenario: A tune that fits several chords
- **WHEN** a recording holds a flute alone
- **THEN** the score has no chord symbols, and the review says that only one line was heard

### Requirement: A 12/8 bar changes chord on any of its beats
Where every beat of a 12/8 bar has one clear chord, the score SHALL write a chord on each of its four beats where it changes, unless one chord fills each half.

#### Scenario: Three chords in a bar
- **WHEN** a 12/8 bar holds E flat minor on its first beat, A flat on its second and B flat minor on the last two
- **THEN** all three are written, each above its beat

### Requirement: The chords are weighed as songs use them
Where notes are transcribed, the chance of every chord on every beat SHALL come from what sounds in the middle and in the bass and from the notes of the accompaniment, the melody and the bass, weighed as learned from songs with known chords, together with the comparison of shapes. The usual order of chords and the place in the bar SHALL count. The weights SHALL be the same for all twelve roots. The confidence of a chord SHALL be the chance that its root is right.

#### Scenario: The bass walks down under the chords
- **WHEN** the notes above the bass clearly hold another chord than one on the bass note
- **THEN** that chord is written, not one named after the bass

#### Scenario: Another key
- **WHEN** the same song is played a semitone higher
- **THEN** the chords are the same, a semitone higher

#### Scenario: A doubtful chord
- **WHEN** a chord is shown with 60%
- **THEN** its root is right about six times in ten

### Requirement: Sevenths are named as songs use them
Where notes are transcribed, whether a major or minor chord carries a minor or major seventh SHALL be judged from what the accompaniment plays over the whole chord, what sounds, how common the tone is in the song, and the same chord elsewhere in it, by weights learned from songs with known chords. Soft notes SHALL count. Probable echoes and tones that only the melody holds SHALL NOT. A doubtful seventh SHALL be left out.

#### Scenario: A major seventh in a full mix
- **WHEN** a guitar holds a Cmaj7 for two bars under a voice, without separated stems
- **THEN** the chord can be named `Cmaj7`

#### Scenario: The overtone of the third
- **WHEN** a plain C major chord rings and its major seventh is heard as a probable overtone
- **THEN** the chord is named `C`

#### Scenario: Older scores are offered a redraft
- **WHEN** a score with chord symbols was built by score-pipeline-v55 or earlier and no other reason applies
- **THEN** it is marked out of date with the reason `learned-sevenths` and stays readable

### Requirement: Doubtful chords come with what else they could be
A chord symbol heard in the recording whose chance of being right as it is named, its third included, is low SHALL be marked as doubtful in the piano roll and in the table, and SHALL offer the next likely chords, up to three.

#### Scenario: Major or minor
- **WHEN** the root of a chord is clear and its third is not
- **THEN** the chord is doubtful, and the other one on the same root is offered

#### Scenario: Chords from before
- **WHEN** a score with chord symbols was drafted before chords were marked
- **THEN** it stays readable, and says that drafting again shows which chords may be wrong and what else they could be

### Requirement: The musician goes through the doubtful chords
The page SHALL lead from one doubtful chord to the next and say how many are left. It SHALL count chords, not bars, so that the number is the one the notation page gives. Choosing an offered chord, writing the chords of the bar or saying that they are right SHALL settle the bar as a correction that can be undone. Every step SHALL work with a press and with the keyboard.

#### Scenario: One press puts it right
- **WHEN** the musician presses "Am" beside a doubtful C on beat 3
- **THEN** the bar has Am from beat 3 and keeps its other chords, the next doubtful chord is chosen, and "Undo" brings C back with its mark

#### Scenario: The chord is right
- **WHEN** the musician says that a doubtful chord is right
- **THEN** its mark goes and nothing else in the score changes

#### Scenario: Two doubtful chords in one bar
- **WHEN** nine chords in seven bars are doubtful and nothing is chosen
- **THEN** the review offers to check nine doubtful chords, and settling a bar with two of them leaves seven

### Requirement: A note counts for the chords as it was probably played
For naming chords, a transcribed note SHALL count by its chance of having been played, where that is known, also a soft one.

#### Scenario: An echo in a finished recording
- **WHEN** a note outside the chord is loud in the transcription but was probably not played
- **THEN** it hardly counts for the chord

#### Scenario: Notes without a chance
- **WHEN** the notes come from a source that gives no chance
- **THEN** each counts by its confidence, and soft notes do not count

### Requirement: Chords without a third are named as power chords
Where notes are transcribed, a chord whose root and fifth sound without a third SHALL be named as a power chord, such as `C5`. All chords on its root in the song SHALL be judged together, and a song SHALL have such chords on two roots or more. Chords among full ones SHALL stay major or minor. Probable overtones SHALL NOT count as thirds. The triads on the same root SHALL be kept as what the chord could be instead.

#### Scenario: A riff of power chords
- **WHEN** a distorted guitar plays roots and fifths on A, G and D through a song and nothing plays a third
- **THEN** the chords are named `A5`, `G5` and `D5`

#### Scenario: One bare chord in a pop song
- **WHEN** only one chord of a song is played without its third
- **THEN** it is named major or minor as before

#### Scenario: A chorus of full chords
- **WHEN** the verse has power chords and the chorus full chords on some of the same roots
- **THEN** the chords of the chorus are named major or minor

### Requirement: A walking bass gives the root
In a song whose bass walks from beat to beat, the draft SHALL take the root of a chord from the bass where the chord begins and its kind from the thirds and sevenths above, so that a chord played without its root keeps its name. Ninths and thirteenths SHALL NOT be claimed. Each such chord SHALL carry a chance and what else it could be. Songs whose bass does not walk SHALL be read as before.

#### Scenario: A chord without its root
- **WHEN** a piano plays F, A, C and E over a bass that walks from D
- **THEN** the chord is written Dm7

#### Scenario: Half-diminished
- **WHEN** the bass stands on B under D, F and A
- **THEN** the chord is written Bm7b5

#### Scenario: A bass that repeats its note
- **WHEN** the bass plays the same note on every beat
- **THEN** the chords are read as in any other song

### Requirement: Songs full of sevenths are read as such
When most chords of a song have a seventh, the draft SHALL read its chords with the root from the bass and the kind from the thirds and sevenths. When the sevenths are mostly in the tune and the roots agree, the draft SHALL take the sevenths from there and keep roots and thirds. A seventh that is not heard SHALL NOT be written, and songs of plain chords SHALL keep theirs.

#### Scenario: One guitar
- **WHEN** a guitar line alone plays the sevenths above a bass on the roots
- **THEN** the chords are written with their sevenths

#### Scenario: Plain chords
- **WHEN** only roots, thirds and fifths are played
- **THEN** no seventh is written

### Requirement: Typed flats and sharps mean the same in both ways of writing
A chord that a musician types with a printed flat or sharp, such as `B♭7`, SHALL be the same chord as one typed with the letters of a keyboard, such as `Bb7`. It SHALL move with the other chords in a part for a transposing instrument and in the shapes for a capo.

#### Scenario: A part for alto saxophone
- **WHEN** a bar was given the chord `B♭7` and the melody is written for alto saxophone
- **THEN** that bar shows G7

### Requirement: A bass between the beats gives the roots
Where most bass notes of a song start halfway through a beat, each of them SHALL count for the beat it starts in when the chords are named. A bass that plays on the beats and between them SHALL count with its notes on the beats.

#### Scenario: House music
- **WHEN** the bass plays D between all beats of a bar, and F, A, C and E sound above it
- **THEN** the bar is written Dm7, not Fmaj7

### Requirement: Chords without their root keep their name
Where the plain reading of a song names chords a fifth above the root that the bass plays, and the rest of the song is full of sevenths, the chords SHALL be named from the bass. Where the readings mostly differ by a third, the plain reading SHALL stay.

#### Scenario: Ninth chords in hip-hop
- **WHEN** a pianist plays Db, F, Ab and C over a Bb that the bass strikes once in the bar
- **THEN** the bar is written Bbm7, not Fm

#### Scenario: Pop with a melody on the sixth
- **WHEN** a pop song has plain C major chords with an A in the tune
- **THEN** they stay C

### Requirement: Played sevenths speak for the roots of the bass
Where the plain reading of a song often names chords a fifth above the root that the bass plays, and the accompaniment plays sevenths to these chords too, the chords SHALL be named from the bass, also when that reading is not sure everywhere. Where the accompaniment plays plain chords, the plain reading SHALL stay.

#### Scenario: Hip-hop whose bass moves to the fifth
- **WHEN** a keyboard holds G, B, D and F# over an E in the bass that goes to B in the middle of the bar
- **THEN** the bar is written Em7, not Em and then Bm

#### Scenario: Pop that goes up a fifth in every bar
- **WHEN** plain chords of C and G share each bar and the bass plays their roots
- **THEN** both chords are written

### Requirement: Usual jazz changes over a walking bass
Over a walking bass, chord reading SHALL prefer changes by a falling fifth, most of all from a minor chord to a dominant and from a dominant onward, where the notes leave the chord open. Songs whose bass does not walk SHALL be read without this preference.

#### Scenario: The pianist rests on the dominant
- **WHEN** the piano plays Dm7 on beat 1, the bass has G on beat 3 and Cmaj7 follows in the next bar
- **THEN** G7 is written from beat 3

#### Scenario: A tune on one chord
- **WHEN** the bass walks through the scale over Dm7 and the piano keeps playing Dm7
- **THEN** Dm7 is written throughout

### Requirement: Roots heard over a walking bass
Over a walking bass, chord reading SHALL prefer chords whose root is heard in the bar, in the bass or above it, to chords that fit as well and whose root is not.

#### Scenario: A plain chord and the seventh chord below it
- **WHEN** the notes are C, E and G, a walking bass plays C, E and G, and no A is heard
- **THEN** C is written and not Am7
