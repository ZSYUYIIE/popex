# How rhythms and names are written

The score builder decides which notes sound and when. `app/engraving.py` then writes their rhythm in MusicXML the way printed music does. It never changes when a note starts or ends.

- **Rests.** Gaps in the main voice of each staff are rests that keep the beats visible. In 4/4 a half rest starts only on beat 1 or 3. In 6/8 and 12/8 a dotted quarter rest stands for a whole group of three. A bar with nothing written has a whole-bar rest. It stands in the same voice as the notes of that staff, so a hand that is silent at first is not taken for a staff with two voices, whose lower one has all its stems down. A second voice on the same staff keeps invisible spacers, so rests don't pile up. TAB staves get no rests or beams, since they repeat the staff above.
- **What a rest means.** Nothing is written there. The recording may still hold a note the transcription missed, which is why the review compares each bar with the audio.
- **Note values.** Every note has its written value and dots. A length that no single note shows, such as two and a half beats, is tied. So is one that would hide a beat, except for the off-beat quarter every player knows, as long as it does not cover the middle of a 4/4 bar.
- **Beams.** Eighths and shorter are beamed by beat, by three eighths in 6/8 and 12/8, and four plain eighths in half a 4/4 bar are beamed together. Sixteenths next to eighths get hooks.
- **Drums.** A hit has no length of its own, so it is written until the next hit or beat. Kicks and snares on the beat are quarter notes.
- **Chord symbols.** Rests break where a chord changes, so the symbol stands on its beat.

## Two hands

The accompaniment reduction is written on two staves, one for each hand. Until Cycle 199 every note from middle C up went to the upper one. A chord that lies across middle C, as most chords of a guitar or a piano do, was torn apart: one note alone in the treble, the rest high in the bass, each with rests of its own.

`app/two_hands.py` finds a split for every moment, over the whole song together. It avoids a hand that has to reach more than an octave, a chord within an octave that is shared between the hands, hands that lie close together where there is a gap elsewhere, notes more than a line or two off their staff, and moving the hands without a pause.

Printed piano parts say which hand plays what. On 294 songs of the OpenScore Lieder Corpus that had no part in setting the weights (`scripts/check_two_hands.py`):

| Notes in the printed hand | Split at middle C | Now |
| --- | --- | --- |
| the whole piano part | 84% | 90% |
| without its lowest notes, as when a mix has a bass line of its own | 81% | 87% |

In 84 drafts of pop songs and graded pieces, the chords within an octave that both hands share went from one in six to one in eleven, and the ones that ask a hand to reach further than an octave from one in eighteen to one in two hundred. The price is that one note in nine now has two ledger lines or more, as in the printed parts. Only the notation changes: the saved score and the MIDI file keep every note, and a score drafted before gets its hands the next time it is opened.

## Passages far above the staff

A lead guitar, a synthesizer or a bass high on the neck can need four ledger lines or more. Where at least three notes of a passage do, an *8va* line stands over it, from the first to the last note above the second ledger line, and the notes are written an octave lower. The line ends before a note that would then stand below the middle of the staff, and at a bar of rest. Where a staff has two voices there is no line, and neither has [a line written for an instrument](#a-line-for-a-clarinet-trumpet-saxophone-or-horn), whose players read their highest notes where they stand. The TAB below keeps its numbers, and MusicXML (`octave-shift`, `app/octave_lines.py`) and MIDI keep the pitches that sound.

## Names of chords and notes

A sharp and B flat are the same key on a piano, but only one of them reads right in a given song. `app/spelling.py` picks the name; the pitch never changes.

- **Notes of the key** keep the name the key signature gives them.
- **Chords outside the key** take the nearest name on the circle of fifths. C major borrows B flat, E flat and A flat, E major has a G sharp minor and a D sharp minor, and A minor has a B flat.
- **Notes of a chord** follow its root: a C sharp in A7, an A flat in F minor, an E sharp in C sharp major.
- **Other notes** take the nearest name around the key. E sharp, B sharp, C flat and F flat are only written where the key or a chord asks for them.
- **Without a key signature** the names come from the signature that most of the notes fit. The signature itself is still not written.
- **What you type stays.** A chord you corrected keeps your spelling.

Checked on public-domain songs whose composers spelled every note (OpenScore Lieder Corpus, 184,000 notes outside their key signature): 72% matched with the old rule, flats in flat keys and sharps elsewhere. With this one, 78% match from the key alone and 82% with a chord to go by. The rest is mostly music that changes key without changing its signature.

**Sharp, flat and natural signs** are written once a bar for each line or space, a note that returns to the plain pitch in the same bar gets a natural, and a note tied over the bar line needs no new sign.

**Which signature.** The notes decide, by the share of them that each signature holds. Many tunes leave out the one or two notes that tell neighbouring signatures apart: F, G, A, C and D belong to F, C and B flat major alike. Among the signatures that the notes leave at least 10% likely, the chords heard in the recording then choose, by the share of their tones that each holds (Cycle 163). Clear notes are never overruled, so the major dominant of a minor key and other borrowed chords do not change the signature. On 183 measured drafts, 175 got the published signature, against 169 before; 7 had none before and none lacks one now, while wrong ones went from 7 to 8. The songs are played by sampled instruments, and some of the signatures they are compared with were estimated by others.

## A song that changes key

Many songs lift their last chorus by a semitone or a whole tone: 146 of the 909 songs in POP909 move to another key signature for at least 15 seconds. The score changes its key signature there (`app/key_changes.py`), with the signs of the old one cancelled, and names chords and notes for the key of their bar.

- Every bar votes for the twelve key signatures by how well its notes fit each. The likeliest path through the bars keeps to one signature unless many bars in a row fit another one clearly better. A borrowed chord or a short excursion keeps its accidentals, and a key has to hold for at least eight bars.
- Each part is named on its own, from its own bars, so the key of the verse is not guessed from a mixture. The score gives the first key and lists the others as `tonality.keyChanges` (score schema 24).
- Neighbouring keys, such as C and G major, differ in one note. A move between them is written only when that note is heard often enough, which may take 40 bars.
- A middle part can be too short for its notes to pay for the change, while its chords say it plainly: G, E7, Am, D7, then E flat, C minor, F minor, B flat 7. Where the notes alone find one signature for the whole song, notes and chords together may propose a change (Cycle 204), and it counts when the notes gain clearly from it too. The chords do not decide alone, because they follow every excursion of a sonata: weighed like notes, they put a change into five more of 36 classical pieces and standards that have one signature in print. With the notes having to agree, one of 200 test songs changes, "Dream a little dream", which stood under two flats from beginning to end and now starts in G major.

On 110 whole songs from POP909, played with sampled instruments and transcribed by PopEx, 95% of the bars stand under the published key signature, against 87% with one signature for the whole song. All 17 songs that change key for more than six bars get a change, 14 of 18 changes within one bar of the published place and all within two, and no other song gets one. Among 36 classical pieces and standards three get one: Mozart's *Turkish March*, where the printed music has it too, and two with a long passage in another key that the printed music writes with accidentals. A made-up tune that moves a whole tone up for only ten bars is missed.

**You can set it.** While editing, choose the key signature from any bar on; it holds to the next change of key. To take a change back, write the key of the bars before it; to move one earlier, write the new key there. It is a correction (`set_key`) like the others: applied at once, undoable, with the prediction kept.

When the home note of a key is unclear, the page shows the signature and the two keys it usually stands for ("5 sharps, B major or G# minor") instead of the likeliest guess.

## Which note is home

A key signature says which notes a song uses, not where it rests. Until `score-pipeline-v41` the home note came from how long each note and chord sounds, and a song in C major that stays on its G chords was called G Mixolydian. Now the order of the chords decides ([`app/home_note.py`](../app/home_note.py), Cycle 136). For each of the seven notes of the signature nine signs are weighed: how long its chord, its dominant and its subdominant sound, a major dominant in minor, the first and the last chord, how often the dominant goes home, and how much the melody rests there and ends there. A home whose chord is hardly played is unlikely.

The weights were fitted by `scripts/fit_home_note.py` on the published chords, keys and melodies of 781 songs of POP909 (MIT). These keys are major or minor only, so Dorian, Phrygian, Lydian and Mixolydian start with a handicap that was set by hand: they need clear signs. Dorian and Mixolydian lose it in a song that opens at home and never leads the dominant of the major key to its tonic, as in the loops G F C G and Dm G.

| Home note right | Before | Now |
| --- | --- | --- |
| 40 whole pop songs that were not fitted, drafted by PopEx | 28 | 37 |
| 29 classical pieces and standards with printed keys, drafted by PopEx | 20 | 26 |
| When the page names a key, on the 40 pop songs | 21 of 27 | 35 of 38 |

The certainty shown is how often such a call is right: of the 23 pop songs where it is 90% or more, all are right. A song that moves between a major key and its relative minor can be read both ways. With fewer than four chord changes the notes decide as before.

A stretch of eight bars that rests on another chord of the same key is no longer listed as another key.

## A line for a clarinet, trumpet, saxophone or horn

These instruments sound at another pitch than they read. On the notation page, choose a line of one voice under **Part** and the instrument under **Written for** (Cycle 131, [`app/written_for.py`](../app/written_for.py)): flute, violin, clarinet, trumpet, soprano, alto, tenor or baritone saxophone, horn, trombone, cello, double bass, bass clarinet or tuba.

- **Key, notes and chord symbols move together**, by one step along the line of fifths for each key, so chords and accidentals keep their meaning. A song in B major is written in A flat for an alto saxophone, not in G sharp: a signature has at most six signs.
- **The octave follows the instrument.** When at least 2% more of the notes come to lie in its comfortable written range an octave or two away, the line is written there and the page says that it sounds an octave higher or lower than in the recording.
- **Print and download** give the part on screen. The MusicXML file says how the instrument sounds (`transpose`), so notation programs play it at the right pitch. The browser remembers the instrument.
- The saved score, the written notes you can hear and the MIDI file stay at the pitch of the recording. An accompaniment on two staves, a guitar part and drums cannot be written for another instrument.
- **The bass part** loses its TAB and its playing techniques then, and what was hammered on or pulled off is slurred. It has a choice of its own, so the TAB stays when only the melody was chosen for another instrument.

`GET /api/jobs/{id}/score/saved/download?format=musicxml&part=melody&instrument=alto-saxophone` gives the same file. The saved score lists `instruments`, and each of its `exportParts` says whether it can be written for one. Every pitch was checked in 61 lines of 61 scores for all 11 instruments: written notes and `transpose` together give the notes of the score.

## Read by other programs

Of the programs that read MusicXML, only MuseScore 3.2.3 has been checked. It opened 86 draft scores of pop songs with melody, chords, accompaniment for two hands, bass with tablature and, in half of them, drums, in 3/4, 4/4, 5/4, 6/8 and 12/8. All 39,576 written notes and drum hits were there, at their place and pitch, and nothing else was. A key that one hand strikes while the other holds it (41 times) sounds once in its playback. So were all notes of 45 separate parts, among them melodies written for each of the eleven instruments, and of guitar tablature with a capo and in drop D. Newer versions, and how pages look in them, have not been checked one by one.

MuseScore 3.2.3 reads the frets of a tablature staff but not the strings, and then chooses a fingering of its own, also for files it has written itself. The notes stay right. Its source code shows that by 3.6.2 both are read. If you use the older version, print guitar tablature from the notation page.

The name of a separate part is in the file, but MuseScore hides it on a page with one instrument. The notation page prints it.

With MuseScore installed you can repeat this for your own downloads:

```bash
python scripts/check_in_musescore.py song.musicxml
```

## Older scores

A saved score does not change. The MusicXML and the notation view are written from it each time, so older scores read better at once, without drafting again. MIDI is unaffected.
