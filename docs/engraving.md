# How rhythms and names are written

The score builder decides which notes sound and when. `app/engraving.py` then writes their rhythm in MusicXML the way printed music does. It never changes when a note starts or ends.

- **Rests.** Gaps in the main voice of each staff are rests that keep the beats visible. In 4/4 a half rest starts only on beat 1 or 3. In 6/8 and 12/8 a dotted quarter rest stands for a whole group of three. A bar with nothing written has a whole-bar rest. A second voice on the same staff keeps invisible spacers, so rests don't pile up. TAB staves get no rests or beams, since they repeat the staff above.
- **What a rest means.** Nothing is written there. The recording may still hold a note the transcription missed, which is why the review compares each bar with the audio.
- **Note values.** Every note has its written value and dots. A length that no single note shows, such as two and a half beats, is tied. So is one that would hide a beat, except for the off-beat quarter every player knows, as long as it does not cover the middle of a 4/4 bar.
- **Beams.** Eighths and shorter are beamed by beat, by three eighths in 6/8 and 12/8, and four plain eighths in half a 4/4 bar are beamed together. Sixteenths next to eighths get hooks.
- **Drums.** A hit has no length of its own, so it is written until the next hit or beat. Kicks and snares on the beat are quarter notes.
- **Chord symbols.** Rests break where a chord changes, so the symbol stands on its beat.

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

## Older scores

A saved score does not change. The MusicXML and the notation view are written from it each time, so older scores read better at once, without drafting again. MIDI is unaffected.
