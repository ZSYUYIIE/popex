# Song library

The library keeps every version of a song together: the studio take, a live recording, an acoustic session, a cover. Each version keeps its own analysis, draft score, sections and corrections. The library groups and compares them and never merges one version's parts into another.

Everything stays on this computer. Filing reads only the recording's own name, the artist its file names, and your existing song titles; nothing is looked up online.

## What a recording is called

Music files nearly always carry the song's title and its artist. An uploaded recording takes both from there, so `03 Track 3.mp3` arrives as "Quiet Harbour", and its notation, printed pages and downloads are called that too. The name of the file stands beside it.

- Without a title in the file, the file name is used. The same goes for placeholders such as "Track 03" or "Unknown Artist", and for text in a broken encoding.
- When only the file name tells the version, it is added: `Yellow (Live in Osaka).mp3` with the title "Yellow" becomes "Yellow (Live in Osaka)".
- A recording from a video link has the title of the video.
- **Rename** changes the name at any time, also while the file is still being prepared. No later step replaces a name you gave.

## Adding a recording

While adding a recording (file or link), the optional **Add it to a song in your library** panel takes the song, artist, version and label up front; the new recording is filed as soon as it is created, using the same matching as below.

An ungrouped recording shows **Add to your library**. Its fields start with a suggestion taken from the recording's name:

| Name | Song | Artist or credits | Version | Label |
| --- | --- | --- | --- | --- |
| `Coldplay - Yellow (Live in Buenos Aires).mp3` | Yellow | Coldplay | Live | Live in Buenos Aires |
| `Yellow - Acoustic` | Yellow | | Acoustic | Acoustic |
| `Taylor Swift - Shake It Off (Official Video)` | Shake It Off | Taylor Swift | | |
| `shake-it-off.mp3` | Shake It Off | | | |

The artist in an uploaded file is suggested as the credits when the name does not say it. The channel of a video is not.

Suggestions drop common noise such as "(Official Video)", "(Lyrics)", a download site's name or a track number in front, read "Artist - Title", recognise studio, live, acoustic, unplugged, remix, cover, concert and radio-edit versions, and tidy file-style names. They are only a starting point: check them before adding.

When an existing song's title matches closely, the form says so. Matching ignores case, spacing, punctuation and a leading "The", "A" or "An", and tolerates a small typo.

**Add to library** reuses the song with the same title (with its first arrangement) or creates a new song with a "Main arrangement". Two different songs can have one title. As soon as the title is in the library, the form asks **Which song of this name?** and names who each is by. The song with the same credits comes first. *Another one, not in your library yet* makes a song of its own; it needs credits that differ from those of the first, so that the two can be told apart. **Add song** has the same rule. Where two songs share a title, lists name who they are by.

To move a version to another arrangement or song later, use **Recording version** on that recording.

The library also lists recordings that are **Not in a song yet**, each with a link that opens its form.

## Recognised by its sound

Names do not always help: "Track 07.wav" could be anything. Once a recording that is in no song yet has a draft, PopEx compares it with your other drafts, in all twelve keys. If one is surely of the same song, the form and the list say so: "Sounds like “Evening Song” (Album), but 2 semitones lower". **Use “Evening Song”** puts that title into the form. When the other recording is in no song yet either, **Add both to this song** files the two together: this one as the form says, the other with the version and label its own name suggests. Nothing is filed, renamed or merged by itself, and nothing leaves this computer.

The bars are compared as in [Bar by bar](#bar-by-bar), also where one draft counts twice as fast. Something is only said when the likeness is clearly above what different songs reach. The page asks for the five newest recordings in no song; against 300 songs that takes under a second each.

Tested on covers made from pop songs: another key and tempo, strummed chords instead of the piano part, another bass and other drums, a tune phrased freely with one note in eight missing, and in some of them eight bars less:

| | Recognised | Different songs taken for the same |
| --- | --- | --- |
| 24 songs of 44 to 106 bars | 24 of 24 | none of 1,104 pairs |
| 41 songs of one minute, each against five mixes | 80% | none of 1,640 pairs |

These covers keep the chords and the tune, and all of it is played by sampled instruments. A version with new chords or a very free melody will be missed more often.

## Library rows

Each version shows:

- its kind and label, for example "Live · Live in Buenos Aires";
- length, tempo, key and bars;
- its section sequence, for example `sections A B C D E C …`;
- **Open notation**, **MusicXML** and **MIDI** once a draft score is saved, or "no draft yet".

The key comes from the draft score's tonal context when the score was confident enough to write a key signature. Otherwise the audio analysis's major/minor estimate is shown, marked "rough estimate". The tempo is the score's too, counted the way the score is (dotted quarters in 6/8 and 12/8). Before a score is saved the first estimate is shown as "about 83 BPM". The comparison does the same.

Once a score is corrected, its row says the key and the sections of the corrected score, as the comparison, the notation page and the downloads do. The predicted ones are kept and come back when the corrections are undone or reset. An open comparison follows a correction after a moment.

**Find a song or version** filters by song title, credits, arrangement, version title, label and kind. Every word must match, so "live owls" finds the live versions of songs by Night Owls.

**Compare versions** can be pressed once a song has two versions. The song then takes the whole width of the page. It places each version's estimates side by side: tempo, tonal context, bars, chords, chords only in that version, drum hits, tab notes, corrections and the section sequence.

## Bar by bar

Below the table, every later version is set beside the first one with a draft: "Bars 15 to 23 are bars 7 to 15 of “Album”", "Bars 7 to 14 are extra in this version", "Bars 17 to 20 of “Album” are left out in this version". Each names the bars of its own score and links to them in the notation. Where the two write other chords in the same bar, it says which. That can be a real difference or a mistake in one of the drafts, so it is a good place to listen.

Every bar is described by the pitches of its melody, of its bass and of all its notes, without octaves, and the versions are set in one key where their distance is sure. [`app/version_bars.py`](../app/version_bars.py) then looks for the path through both that takes like bars together; leaving out a part costs the same wherever it is. Fewer than four bars in a row prove nothing. When less than a third of the shorter version finds its place, nothing is claimed.

One draft may count the song twice as fast as the other, and then has bars half as long. Two of them are taken as one, starting with the first or the second, whichever fits better, and the page says which draft it is. If that one is too fast, *Half as fast* under *How the song is counted* and drafting again writes both alike. Two short bars together resemble those of any song, so more has to match here: 60% of the shorter version, and clearly better than by chance.

Measured on 41 pop songs of about 20 bars, each drafted from two different mixes, with bars cut out, repeated or moved to another key. Pairs whose drafts count the song at different speeds are not in the table:

| | |
| --- | --- |
| Bars set beside each other that belong together | 97% |
| Bars that belong together and are found | 95% |
| A part of 4 bars that is new, or left out, is named | 99% and 96% |
| A part of 8 bars that is new, or left out, is named | 97% and 89% |
| Pairs without a change that are said to have one | 3% |
| Bars with the same chords that are said to have others | 2% |
| Pairs of two different songs that are matched all the same | 2% |

Five of these songs were counted twice as fast in some of their mixes, which makes 22 pairs. All were matched from the first bar to the last or nearly so, and none of the 388 other pairs was taken for one. Of 181 pairs of different songs whose bars are about twice as long in one, 7 were matched.

When a song plays the same eight bars twice and a version leaves out one of them, nobody can say which. These mixes have the same notes in the same order; two real performances differ more, so expect less. No pair of real recordings with known bars was at hand.

## API

- `GET /api/library`: songs, arrangements and versions. Each version carries `durationSeconds`, `tempoBpm`, `tempoSource` (`score`, `analysis` or `null`), `keySymbol`, `keySource` (`score`, `analysis` or `null`), `sectionForm`, `bars`, `notationUrl` and `downloadUrls` (the last three only when a score is saved). Each entry in `unassigned` also carries `suggestion` (`title`, `credits`, `kind`, `label`, `matchingSongId`) and `fileUrl`.
- `GET /api/jobs/{job_id}/library/alike`: the recording that is surely of the same song, as `{"alike": {"jobId", "title", "songId", "songTitle", "semitones"}}`, or `{"alike": null}`. `songId` and `songTitle` are `null` when that recording is in no song. Recordings in no song have this address as `alikeUrl` in `GET /api/library`, or `null` when there is nothing to compare.
- `POST /api/jobs/{job_id}/library` with strict JSON `{"title": "...", "credits": null, "kind": null, "label": null, "songId": null, "newSong": false}`: file the recording in one step. The song is found by its title, and by the credits when several have it. `songId` names one of them, `newSong` makes another one; it is refused with 409 when its credits do not tell it from a song of that name. Returns `songId`, `arrangementId`, `createdSong`, the updated `job` and the `library`. 404 for an unknown recording, 422 for invalid text or an unknown kind.

The score's key name and section sequence are copied to the recording when its score is saved, so the library does not read every score file. Scores saved before this show the analysis key until they are drafted again.

## Limits

- Suggestions only parse names; a recording called "track01" gets "Track01" as its song.
- There is no shared or public library yet. Publishing, rights and moderation remain deferred.
