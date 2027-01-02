# Local score notation

Implementation and licensing record for issue #151 / PR #152. The notation
view reuses saved exports; it does not construct or infer music.

## Selection and approval

The human approved local OpenSheetMusicDisplay 2.2.1 integration on 2026-10-16,
conditional on verifying bundled dependencies/fonts and including all notices.
The official GitHub release API and npm registry agree on version 2.2.1, released
2026-10-12, with declared BSD-3-Clause licensing. This is third-party software,
not PopEx MIT code. No model weights or training dataset are involved.

Primary evidence:

- https://github.com/opensheetmusicdisplay/opensheetmusicdisplay/releases/tag/2.2.1
- https://github.com/opensheetmusicdisplay/opensheetmusicdisplay/blob/2.2.1/LICENSE
- https://github.com/opensheetmusicdisplay/opensheetmusicdisplay/blob/2.2.1/package.json

## Verified redistribution inventory

The unmodified npm 2.2.1 browser asset is 1,420,444 bytes, SHA-256
`224ee5bee61d31ff3d07ade025f931a6cecd394cb54d2e39b1e7af2f0c7f1f5d`.
The npm archive integrity is recorded in the adjacent vendor manifest. The
official GitHub browser asset is 1,420,498 bytes, SHA-256
`537ed08f9c082ce0d785d21b80485b8d443cfb92ddc7a4ba4977804f09408cf4`;
the only difference is its source-map URL trailer. The npm asset is used so the
browser does not request an absent source map. Neither asset was minified or
rebuilt by PopEx. Git attributes disable newline normalization for this file.

The official release source map identifies the runtime modules. Its JSZip,
loglevel and typescript-collections sources were compared with exact npm package
files. JSZip's browserified submodules were compared with their package sources
(immediate and setimmediate include only the Browserify global wrapper). Every
one of pako's 16 modules matched 1.0.5 exactly, not an assumed latest version.
VexFlow is pinned 1.2.93 by OSMD; OSMD's prebuild copies its tagged VexFlowPatch
over that source. The embedded glyph source matches that tagged patch exactly.

| Component actually redistributed | Version | Applicable license |
| --- | --- | --- |
| OpenSheetMusicDisplay | 2.2.1 | BSD-3-Clause, Copyright 2019 PhonicScore |
| VexFlow with OSMD's tagged patch | 1.2.93 / OSMD 2.2.1 | MIT / BSD-3-Clause |
| loglevel | 1.9.2 matching source | MIT |
| typescript-collections | 1.3.3 matching source | MIT |
| JSZip browser distribution | 3.10.1 | MIT option explicitly selected, not GPL |
| lie within JSZip | 3.3.0 | MIT |
| immediate within JSZip | 3.0.6 | MIT |
| pako within JSZip | 1.0.5 | MIT plus zlib notices on ported zlib files |
| setimmediate within JSZip | 1.0.5 | MIT |
| VexFlow-18/Gonville glyph outlines | tagged VexFlow/OSMD glyph data | Gonville font files unrestricted; additions retain MIT/BSD notices |

JSZip's Node stream dependency resolves to an empty browser stub, not the Node
readable-stream package and its transitive dependencies. Type declarations and
OSMD development tools are not included. No demo/test recordings, standalone
web fonts, Bravura/SMuFL assets, model weights or datasets are bundled.

The upstream min.js points to a LICENSE.txt absent from the release/npm files.
PopEx supplies that exact filename with complete BSD/MIT/zlib notices copied
from the verified packages and source files, plus Gonville attribution and its
author's unrestricted font permission. Commercial use and redistribution are
permitted subject to preserving those notices and not implying endorsement.
These components do not inherit PopEx's MIT license. No paid infrastructure is
required. Self-hosting the bundle is chosen over a CDN to retain offline use and
avoid sending a visitor's address or private score to a rendering host.

Font source/permission: https://www.chiark.greenend.org.uk/~sgtatham/gonville/
Runtime sources: exact npm packages listed above, OSMD 2.2.1 tagged source/map,
VexFlow 1.2.93 source and JSZip v3.10.1 distribution. All checked 2026-10-16.

## Intended workflow

Open notation from one recording's saved score. The page opens with the music:
the full score with the musician's corrections, or the bars a section link asked
for, up to 400 of them. Part, size and version act at once; the sections and
**All** show their bars with one press, and **Show bars** takes any other
range. The line under the title says what the score is: key, tempo, time
signature, length and when it was drafted. **Edit**, **Print or download** and
**Full screen** stand beside the title at every width. The player at the bottom
is one line on a laptop or a tablet on its side; *Repeat*, *Count in* and
*Follow* are filled and outlined while they are on. A full score starts in the small
size, with four bars on most lines and staves about as high as in print, and one
part in the normal size. A size you choose stays on this device, for parts and
for full scores each. On a phone every size starts small, part
names are listed above the music instead of beside it, and the rarer choices are
folded. A tablet folds them too: below 1180 pixels part, size, version and bars
are one line that names what is shown, and they unfold when the device is turned
and has the room. The page uses the app's theme; the notation itself is always black on
white. A failed load says so and keeps the music that was there.
No score construction, inference or private recording upload to a service occurs.
No runtime CDN, account, telemetry, paid API or model download is permitted.

The view renders a selected window of 1–400 bars, with the exact range shown. Only the chosen bars are loaded into the renderer (with the clef, key and time carried forward and the full score's bar numbers kept), so section marks and other directions on the first shown bar are drawn;
change the range to read the rest of a long score. Downloads always contain the
whole score/part. Browser XML reads are capped at 8 MiB and 20,000 notes; larger
scores keep working through downloads and the existing structured review.
The MusicXML is parsed as a Document, never passed to a URL-loading code path.
DTD/entity declarations are refused. Same-origin fetches reject redirects;
the page's CSP refuses remote scripts/connections and framing. Renderer scripts
are loaded only by the explicit notation page, not the ordinary app view.

Saved export responses add X-PopEx-Score-Created-At, X-PopEx-Correction-Revision
and X-PopEx-Score-View headers from the actual exported snapshot. The view checks
these against loaded metadata and refuses a render if another window changed
the score in between, rather than labelling a different revision. Download
semantics and files are unchanged; responses are no-store. Missing parts/ranges
are reported, not silently replaced. A failed render retains any previous visual
and all original saved files/corrections. Show the bars again to see new edits.

The notation view must show honest warnings, preserve original artifacts and
offer retry on rendering failure. The SVG is a visual aid, not a replacement for
the structured accessible review or a publication-quality engraving guarantee.

## Key signatures

The key signature is that of the MusicXML file. OpenSheetMusicDisplay 2.2.1 draws one
for major, minor and unnamed keys only, so the page leaves out the name of a mode
such as Dorian before it hands the music over. Until Cycle 320 songs in a mode were shown
and printed without their sharps or flats, which made their notes wrong to read. The
downloads were right. Look at this again when the renderer is updated; a test asks for it.

## Chord symbols

Chord symbols are drawn with the signs of printed music, B♭7 and F♯m7♭5, and a sixth
chord as it was written, C6. Chords that MusicXML has no name for, and the shapes for a
capo, are plain words in the file and get the same signs on the page. The file itself is
unchanged: notation programs draw their own signs from it. The review, the piano roll and
the library name notes, chords, keys and tunings the same way (Cycle 323). Fields to type
into keep the letters of a keyboard and accept both: Bb7 or B♭7.

A chord you type may have alterations, added notes, a suspended seventh or `alt`: `C7#9`, `Gadd9/B`,
`A7sus4`, `F6/9`, `E7alt`. The sheet shows it as you typed it, and the MusicXML file carries its kind and its
degrees, so other programs can transpose it ([`app/chord_names.py`](../app/chord_names.py)). A name that is not clear
in full, such as `C(9)`, stays words there.

## The staves of the full score

Every staff has notes. Tempo, chord symbols, section letters and a capo stand above
the first part that has some, so a song with bass and drums only has them above the
bass. Drums alone get a staff called "Chords" where there are chord symbols. Until
Cycle 318 such songs had an empty staff at the top: 87 bars of bass and drums took 5
pages of A4 instead of 3.

## Long rests

In a single part, silent bars without chord symbols are drawn as one long rest with the number of bars above it. It ends where a section starts, and the next rest carries the letter of that section. While the recording plays, the rest stays shaded until all its bars are over.

## Printing and PDF

*Print* above the music leads here; on a phone it stands among the options.

**Print or save as PDF** lays the bars shown on screen out on A4 or US Letter
pages (Letter by default in the US, Canada, Mexico and the Philippines, A4
elsewhere) and opens the browser's print dialog, where "Save as PDF" keeps a PDF.
Lines break between systems, never through one. The music fills the paper within
margins of 10 mm, with staves of the same size on every page: 6.4 mm high as a
rule, and down to 5.1 mm where that saves clearly more of the pages than it takes
from the size. So a drum part does not need a second page for its last line, but a
score of twelve pages does not shrink to save one. The heading names the song as
its downloads do, who it is by where that is known (the credits in the library, or else
the artist in the uploaded file), and what is on the sheet, and says that it is a draft, and a sheet of several pages says at the foot of each which
one it is. Controls, warnings and the review player are left out. Nothing is sent
to a service.

Ctrl+P, ⌘P and the browser's own menu print the same pages: they are laid out in
the moment before the dialog opens, for the part, bars and paper chosen then. An
87-bar score takes about half a second. Until Cycle 316 they printed the screen,
with empty pages in front and every line cut off at the right. Should the pages
ever fail to be laid out, the music is printed as shown, no wider than the paper;
then a line can be cut between two pages.

A song of 48 bars with five staves takes 3 pages of A4 or 4 of US Letter (6 and 6
before Cycle 245), its four parts 5 sheets in larger notes than before.

**Print every part** lays out all parts of the score for the same bars and opens one
print dialog for them: each part starts on a page of its own under the song's title and
its own name, so a band gets its sheets from one press, or one PDF. An instrument chosen
under **Written for** applies to the part that is shown. If the score changes meanwhile,
nothing is printed.

Safari and other WebKit browsers scale a sheet to the width between the margins, and before
Safari 18.2 those are the margins of the printer. Pages are therefore 10 mm lower there (9 mm
on US Letter), so that none runs over onto an empty sheet. The bottom of the page stays a little emptier.

## Browsers

Cycle 269 went through the workflow on Linux in Firefox 162 and in WebKitGTK 2.52, which has the
engine of Safari: adding a recording, drafting, listening to every sound at full and half speed,
correcting a note and undoing it, the notation, full screen, and printing on both papers with
margins from 5 to 20 mm. Chromium is used in every cycle. Safari itself, on a Mac or an iPhone, was not at hand.

## Another width

When the page becomes at least 24 pixels wider or narrower, as when a phone is turned, the bars on screen are laid out again for the new width from the drawing in memory. Nothing is loaded again, and what plays goes on with its bar marked in the new drawing. A change of height alone, such as the address bar of a phone browser, draws nothing.

## Reading while you play

*Full screen* beside the title leaves only the notation and its player. The right arrow or Page Down turns to the next page and the left arrow or Page Up back, so a page-turning pedal works too. On a tablet or phone the two arrows in the player do the same. A page starts at the first line of music that was not wholly in view: no line is cut, and none is skipped. Turning a page by hand while music plays switches *Follow* off until the next Play. The screen is kept on where the browser allows it (over `localhost` or HTTPS). A tablet that opens PopEx over the home network has neither, so its browser does not allow it. The page then says so, and a longer time in the settings of the tablet helps. Escape or *Leave* goes back, to the same bars. A browser without a full screen, such as an iPhone's, uses its whole window instead.

## Recording review beside notation

Once the notation is shown, the native audio player uses only that recording's
existing normalized WAV preview, or the [written notes](hear-the-score.md) of the
shown score under **Hear**. The playback controls stay at the bottom of the
window while the page scrolls. Loading the page or changing what it shows never
starts playback. Play shown bars seeks to the first
displayed bar and stops at the end of the last. A click or a tap on
a bar in the music plays from that bar to the end of the shown bars, also while
something else plays. In the player, choose a bar and *From here* for the same,
or *Only this* to hear it alone. Repeat shown bars goes back to the first shown bar
at the end; one bar alone never repeats. Speed slows everything to three quarters or half, at the same pitch, and holds
when the sound or the bars change. Stop pauses, and *From here* then goes on from the bar where it stopped. The position cue reports when it is outside the displayed bars or in a gap.

*Correct bar 23* in the player means the bar that plays, stands paused or was
chosen last. It opens the [review](hear-the-score.md) of the same recording at these bars, with
the bar framed and named in the piano roll, which has the focus for its keys. *Open
these bars in notation* leads back. The address is `/jobs/<recording>#correct-<recording>-<bar>`;
when the recording or the bar no longer exists, that page says so.

The strict optional `includeMeasureTiming=true` saved-score query returns only
measure index/start/end from the same saved corrected/original document. It does
not add notes to the default payload or estimate a new uniform timing grid.
Negative pickup starts are clamped to zero for playback. Timing is copied and
bound to the successful rendered snapshot, not mutable controls or a later
metadata refresh. A new successful render pauses/rebinds playback; a failed
render retains the previous visual and its timing. No source or correction is
written. Missing audio never prevents notation or downloads.

The current bar is shown as text; the already-bundled renderer's public cursor
API also shades that bar when available. Cursor iteration is bounded. With
**Follow** on (the default, remembered in this browser), the page scrolls so that
the line of music that plays stays in view, without animation for people who asked
for less motion. A musician who scrolls while it plays takes over: Follow goes off
until the next Play. A phone has no room for the choice, so the page always
follows there and offers **Repeat** instead. Cursor failure is cosmetic and
cannot stop the recording. Audio failures and rejected Play requests are
retryable, and Stop/new render supersede pending playback requests.

This is estimated draft synchronization, not verified alignment or sample-accurate
stopping. Browser media events/timers and background-tab throttling can affect
boundary precision. The view plays the normalized full recording or the written
notes, not a selected part or its stem. Existing structured review still offers stem
selection and corrections. No new dependency, vendor file, font or license was
added for this playback layer.

## The strings of a TAB

While a part with TAB is shown, **Tuning** stands beside **Part**. Another tuning changes the string and fret of the notes and nothing else: the score is written again from what was heard, which takes a few seconds, and corrections stay. The choice is the one under **Tablature** in the recording's score, so printed pages and downloads have it too.

Use **Guitar capo** to choose a fret from 1 to 9 or **No capo**. The same bars come back with frets counted from the capo and chord shapes in brackets. Look for the choice in the full score or the guitar part. If there is no guitar TAB, it appears wherever the chord symbols can show shapes. The choice applies to the whole recording.

Where a note lies below the lowest string, the TAB has no number for it. A line above the music then says how many there are. If another tuning has a place for at least three of them, and for at least half, it is named, and **Write the TAB that way** uses it. PopEx does not know how the recorded instrument was tuned.

## Playing techniques

PopEx does not hear how a note is played. The musician writes it, one note or up to 500 at a time. Every note of every part can be short (staccato), held (tenuto), accented, accented hard (marcato), held freely (fermata), or played with a trill, a mordent with the note below or above, or a turn. A chord gets its sign once, and a tied note where it starts; a fermata stands where the tied note ends. These signs do not change the MIDI file. Beside a TAB the sign stands on the staff.

A note can also be a grace note of the plain note of its line that starts with it or at most half a beat later. It is written small before that note: one with a stroke through its stem, several in a row beamed. Its place goes to the note that ended where it began. When it was played on the beat, the note it leads to takes the beat. Hammer-ons, pull-offs and slurs to the next note work from a grace note too. If the other note is taken away later, the grace note is written with its own length again. The saved score and the MIDI file keep it where it was played. The bundled renderer does not draw a slide that starts at a grace note on a TAB; the file has it.

A note of a part without strings can also be slurred to the next note of its line that starts within two beats after it ends. Notes that follow each other so are under one slur, and a slur over several chosen notes ends at the last of them. A chord takes one slur. On a grand staff each hand gets its own, over the notes it plays. The file holds a `slur` from the first written note to the last. If a later correction takes the next note away, or the sheet leaves it out, the slur is not written. A note that goes to a part with strings loses its slur. When the line gets a TAB later, the slur is a hammer-on or pull-off where another fret follows on the same string, and is left out elsewhere; an accent or another sign of the note stays. When a line loses its TAB, hammer-ons and pull-offs are slurs, and bends, slides, taps and the like are left out.

A note of a guitar or bass part has two lists beside its string and fret:

- how it is played: as above, or tapped, palm muted, muted, as a harmonic, with vibrato, or bent by a semitone or a whole tone;
- how the hand gets to the next note on the same string: a hammer-on or pull-off, or a slide. The frets say which of the first two it is.

A join needs another fret on the same string within two beats after the note ends (`app/playing_techniques.py`). When a later correction takes that next note away, the join is kept with its note but not written. A technique stays with its note when its pitch, time or string changes, and is dropped when the note leaves the tablature; the signs that every note can have go along.

| Technique | In the MusicXML file | On the sheet |
| --- | --- | --- |
| Grace note | `grace`, without a length | a small note, with a stroke if it stands alone |
| Staccato, tenuto, accent | `staccato`, `tenuto`, `accent` | the sign at the note |
| Marcato, fermata | `strong-accent`, `fermata` | the sign at the note |
| Trill, mordent below, mordent above, turn | `trill-mark`, `mordent`, `inverted-mordent`, `turn` | the sign above the note |
| Tapped | `tap` | T below the strings |
| Palm muted | the words P.M. and dashes over each run in a bar | P.M. and dashes below the strings |
| Muted | `x` noteheads | x in place of the fret |
| Harmonic | `harmonic`, without saying natural or artificial | Harm. below the strings |
| Vibrato | `wavy-line` | a wavy line |
| Bent | `bend` with 1 or 2 semitones | an arrow with 1/2 or Full |
| Hammer-on, pull-off | `hammer-on`, `pull-off` and a `slur` on both staves | H or P over an arc |
| Slide | `slide` on both staves | a line with sl. |

The fret of a bent note is the one that is held, so the written pitch is the one before the bend. The MIDI file and the sound of the written notes stay as they are.

The bundled renderer counts a bend from the open string and labels it wrongly. The page gives it the number it needs; the file holds the real one.

## Words and dynamics

While editing, *Words and dynamics* writes one line of up to 60 characters at the start of a bar: "rit.", "let ring", "solo". The words stand once, above the first part shown. When the line starts with a dynamic (`ppp` to `fff`, `sf`, `sfz`, `fp`, `fz`, `sfp`, `rf`, `rfz`), that mark stands under every part, and what follows it is words: "mf cresc." gives **mf** below and "cresc." above. An empty line takes them away.

They are corrections: undo works, they stay at their moment when the song is drafted again, and the original score does not have them. PopEx never hears how loud a part is meant to be, so it writes none itself. In the MusicXML file they are `<dynamics>` and slanted `<words>`. The MIDI file and the sound of the written notes stay as they are. There is one line for each bar, at its start; a mark in the middle of a bar, or for one part only, needs another program.

## Lyrics

PopEx does not hear words. While editing a score with a melody, *Lyrics* takes those the musician types, from a bar on: `hel-lo my | friend _ so`. Each syllable goes under the next note of the melody that starts in the bar. A hyphen parts the syllables of a word, also over a bar line (`to-|ge-ther`), `_` is a note on which the syllable before it is still sung, and `|` starts the next bar. Chords of the melody take one syllable; grace notes and the tied rest of a note take none. If a bar has more syllables than notes, the last note gets all that are left, so nothing is lost. An empty line takes the lyrics of a bar away.

The melody is the sung line, or else the melody heard in the whole mix. The lyrics belong to the bar, not to its notes: after a note is added or deleted they move on by one. They are corrections with undo, and stay at their moment when the song is drafted again. In the MusicXML file they are `<lyric>` elements of the melody part; the MIDI file has none.

## Doubtful notes in grey

Notes that were heard, but that perhaps nobody played, have grey noteheads on the page, so a reader sees where to listen twice. The count beside the box is that of the part and the bars shown. [Doubtful chords](audio-chords.md#doubtful-chords), of which two in five are wrong, are grey with a question mark, as in the piano roll: `Am?`. *Doubtful in grey* above the music says how many of both there are and turns the grey off; the browser remembers it. A note or a bar of chords that was changed or called right in the review is black. Printed pages and downloads are always black.

The page asks for `GET /api/jobs/{job_id}/score/saved/download?format=musicxml&doubtful=grey`, which writes `<notehead color="#949494">` for these notes and `<harmony color="#707070">` for these chords. The contrast to white is 3.0 and 5.0 to 1; WCAG 2.1 asks at least 3 of graphics and 4.5 of text. The renderer reads no colour for chords, so the page gives it to them and adds the question mark. Saved scores count them as `counts.doubtfulNotes` and `counts.doubtfulChords`.
