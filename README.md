# PopEx

PopEx is a free and open-source, local-first music-transcription workspace for intermediate musicians. It is intended to convert a **specific recording or arrangement** of a pop song into an editable draft score containing standard notation, guitar and bass tablature, drum and percussion notation, chord symbols, and recording-specific parts.

PopEx is released under the [MIT License](LICENSE). Its core self-hosted functionality must remain usable without a subscription, mandatory paid API, mandatory cloud service, or mandatory hosted GPU.

## Quick start

PopEx runs on your own computer. You need Python 3.10 to 3.14 ([which one](#which-python)) and FFmpeg (with ffprobe) on `PATH`; nothing else is downloaded to make a score.

1. Start it:
   - **Windows:** `powershell -ExecutionPolicy Bypass -File .\scripts\run_windows.ps1`
   - **Linux or macOS:** `python -m venv .venv && source .venv/bin/activate && pip install -e . && uvicorn app.main:app --host 127.0.0.1 --port 8000`
   - **Docker:** `docker compose up --build`
   Only the first start, and the first one after an update, needs the internet. Later, leave out the `pip install -e .` part on Linux or macOS and `--build` with Docker.
2. Open <http://localhost:8000>.
3. Press **Add recording** and choose an audio or video file (MP3, WAV, AIFF, M4A, Opus, MP4, MOV and [many more](#current-processing-workflow)), or several at once, and press **Add**, or drop them anywhere on the page. Drafting the score starts by itself; the list shows how far each one is, and several recordings are drafted one after another. A file that carries the song's title and artist is [named by them](docs/song-library.md#what-a-recording-is-called). Without stem separation, a three-minute song took about a minute on a four-core computer in testing, and a medley of 29 minutes five and a half minutes and 4 GB of memory. On the disk, a minute of music takes about 15 MB, next to the file itself.
4. When the draft is ready, press its name for the sheet music, or **Edit** for the page where it is corrected. There:
   - Open **Tempo and bar lines** and press **Hear the count** first. If the clicks are too fast, or the higher one is not on beat 1, open the line that says so, choose, and press **Draft again**. Everything else is written on these bars.
   - Then listen to the written notes against the recording, and [correct the score on the piano roll](docs/note-timing-corrections.md): press a note, a drum hit or a chord to change it, or an empty place to add a note. Every correction can be undone.
5. **Open notation** shows the sheet music. Press a bar to play from it, choose a part, print it or save it as PDF. **Print every part** gives each player a sheet. **Full screen** is for playing from: arrow keys, a pedal or two buttons turn the page.
6. **Download** holds MusicXML and MIDI for MuseScore, Sibelius, Dorico or a DAW ([checked in MuseScore](docs/engraving.md#read-by-other-programs)).

Without the optional stem separator, PopEx hears the full mix and writes an estimated melody ([the likeliest tune](docs/melody-line.md) among its notes, also by what it was in the other verses), bass line with tablature (its lowest line), the chords between them, a drum part and chord symbols, all labelled as drafts. Installing the separator (see [Local setup](#local-setup)) gives cleaner vocal, bass and accompaniment lines. Your recordings and scores stay in the `data` folder on your computer. **Save a backup**, under **Settings**, puts [all of them in one file](#backup-and-moving-to-another-computer).

A score is a draft to correct. [What to expect](docs/what-to-expect.md) says how good it usually is, in numbers, and where to look first.

---

## Product source of truth

This section defines the intended product. It takes precedence over outdated branch descriptions, pull-request summaries, experimental scopes, and implementation shortcuts.

All people and AI agents working on this repository must read this section before changing the project. Product decisions in this section may only be changed following an explicit user-approved decision. Branch-specific documentation should describe implementation status without silently redefining the product.

### Product purpose

PopEx exists to reduce the time musicians spend manually transcribing different versions of pop songs.

The same composition may have substantially different:

- studio arrangements;
- live arrangements;
- acoustic arrangements;
- concert arrangements;
- covers;
- remixes;
- radio edits;
- instrumentation, riffs, fills, grooves, voicings, keys, structures, and endings.

PopEx therefore transcribes the selected **recording version**, not merely a song title or a generic lead sheet.

### Intended user

The primary user is an intermediate musician who:

- reads standard notation, tablature, drum notation, or chord symbols;
- needs to rehearse a particular recording or arrangement;
- can review and correct an AI-generated draft;
- may create their own riffs, fills, voicings, and instrument assignments;
- values saved transcription time more than beginner teaching features.

The MVP is not primarily a beginner chord-learning application. Do not prioritize chord diagrams, capo recommendations, simplified harmony, gamified lessons, basic theory tutorials, or automatic easy-chord substitutions.

### MVP goal

The MVP goal is **version-specific sheet-music generation**.

The defining workflow is:

```text
select a recording
→ prepare analysis-quality audio
→ analyze timing, meter, tuning, and tonal context
→ separate useful stems
→ transcribe pitched notes and percussion events
→ detect chord symbols
→ construct readable measures and rhythms
→ generate a full score and individual parts
→ generate guitar and bass tablature
→ review the score against synchronized audio
→ correct the generated transcription
→ export MusicXML and MIDI
```

A chord-only player is not the MVP. A chord-oriented play-along view may be added later, but it must not replace or redefine the score-generation objective.

### Required MVP score package

For each recording version, PopEx should aim to generate:

- a full combined score;
- individual parts where extraction is sufficiently reliable;
- lead melody or lead-vocal notation;
- bass-clef notation;
- bass tablature;
- guitar standard notation and tablature where viable;
- standard drum-kit notation;
- auxiliary-percussion notation where detectable;
- keyboard or accompaniment reduction for unresolved harmonic layers;
- chord symbols above the score;
- tempo, meter, measure, and section information;
- MIDI export;
- MusicXML export;
- synchronized source-audio review.

PDF export may follow MusicXML rendering. The MVP should produce a rehearsal-ready **draft**, not claim publication-quality engraving without human review.

### Chord symbols

Chord extraction is required, but chords are one layer of the score rather than the complete product.

Chord symbols allow musicians to:

- create alternate voicings;
- add or replace riffs;
- improvise;
- redistribute harmony between instruments;
- simplify or enrich an arrangement;
- build a different live implementation.

The architecture must not be restricted to major and minor triads. It must remain able to represent:

- sevenths and extensions;
- alterations;
- suspensions and added notes;
- inversions and slash chords;
- pedal harmony;
- modal borrowing;
- incomplete or ambiguous harmony;
- honest broad labels when precise extensions are not supported by the audio.

### Tonality, modes, and scales

PopEx must not assume that every recording uses one major or minor scale throughout.

Later harmonic analysis must be able to represent:

- tonal centre;
- ranked scale or mode candidates;
- local tonal regions;
- modulation;
- tonicization;
- modal mixture;
- borrowed harmony;
- chromaticism.

Significant candidate collections include:

- Ionian;
- Dorian;
- Phrygian;
- Lydian;
- Mixolydian;
- Aeolian;
- Locrian;
- harmonic minor;
- melodic minor;
- major and minor pentatonic collections;
- blues collections;
- later altered, whole-tone, diminished, and relevant Japanese collections.

The current baseline may support fewer collections, but persisted schemas and APIs must not permanently type-restrict the product to `major | minor`. A recording must not be forced into one scale when the evidence indicates modal mixture or changing tonal regions.

### Drums and percussion

Rhythm is a first-class transcription output.

The architecture must support both:

- pitched note events;
- percussion hit events.

Drum and percussion output must eventually use real percussion notation rather than ordinary pitched notes placed on a standard staff. The MVP should cover, where detectable:

- kick;
- snare;
- hi-hat;
- toms;
- ride and crash cymbals;
- claps;
- broad auxiliary-percussion events;
- simultaneous hits;
- rests;
- accents;
- open and closed hi-hat states;
- fills and repeated grooves.

When exact classification is uncertain, PopEx should use broader honest labels instead of inventing precision.

### Guitar and bass tablature

Tablature is part of the MVP score objective.

Pitch transcription and tablature generation are separate problems. Once notes are detected, PopEx must assign playable string and fret positions using:

- instrument tuning;
- playable range;
- hand-position continuity;
- chord and phrase context;
- user correction.

Standard notation and tablature must remain synchronized. Generated fingering may require correction, but it should be structurally editable rather than embedded as an irreversible rendering choice.

### Accompaniment reduction and instrument honesty

Dense pop production may contain several overlapping guitars, keyboards, synthesizers, strings, backing vocals, and sound-design layers. PopEx must not fabricate separate instrument parts when the source does not support reliable separation.

When necessary, generate an explicitly labelled **accompaniment reduction** containing the important harmony, rhythm, hooks, and countermelodies. Additional instrument-specific parts should appear only when confidence is sufficient.

### Arrangement and recording identity

The conceptual hierarchy is:

```text
Composition
└── Arrangement
    └── Recording version
        └── Transcription revision
```

Each recording version must retain its own:

- source assets;
- timing map;
- tonal analysis;
- stems;
- pitched note events;
- percussion events;
- chord events;
- instrument parts;
- tablature;
- score documents;
- exports;
- corrections and revisions.

Parts from different versions must never be silently combined.

A practical MVP acceptance scenario is:

```text
import a studio version and a live version of the same song
→ generate separate score packages
→ inspect vocal, bass, drums, accompaniment, tabs, and chord symbols
→ review each score against its own recording
→ correct a manageable number of errors
→ export MusicXML and rehearse from the generated parts
```

### Accuracy principle

PopEx produces an AI-assisted draft, not a guaranteed publication-ready score.

The system must:

- preserve confidence and warnings;
- retain raw model output;
- store user corrections separately;
- support correction, undo, and recovery;
- prefer broad honest outputs over false precision;
- avoid claiming that every instrument in a dense studio mix can be separated exactly;
- record model and analysis versions for reproducibility.

A failed later stage must not destroy successful earlier artifacts.

### Personal-use-first boundary

Development currently targets a private, local-first workflow:

- one local user is sufficient;
- files and generated results remain private;
- processing and storage are local by default;
- no public library is required;
- no account system is required;
- no collaboration is required;
- no public publishing is required;
- private uploads are not used for model training.

Public-product design is deferred. Do not add public catalog, moderation, payment, publishing, or licensing workflows to the personal MVP unless explicitly requested.

### Deferred public direction

A later public version may focus on clearly identifiable popular recording versions and arrangements available through public platforms, with exact attribution to composers, original artists, arrangers, performers, and source versions.

The following decisions are preserved for that later phase:

- public entries must identify the exact arrangement and recording version;
- private uploads must never be automatically added to a public library;
- public availability or citation alone must not be treated as permission to redistribute recordings, lyrics, or generated scores;
- platform integrations must comply with the then-current platform rules;
- public release requires separate design for attribution, rights declarations, privacy, notices, takedowns, moderation, and operator responsibilities.

These public features are not part of the current implementation roadmap.

### Free and open-source commitment

PopEx is intended to be free software available to everyone.

Original PopEx source code and project documentation are released under the MIT License unless a file explicitly states otherwise. Core self-hosted transcription capabilities must not require:

- a subscription;
- a paid account;
- a mandatory paid API;
- a mandatory cloud service;
- a mandatory hosted GPU;
- proprietary infrastructure controlled by the project maintainer.

Optional third-party hosting or paid compute may be supported later for convenience, but local operation must remain a supported path.

“Free for everyone” refers to software access and core functionality. Users may still incur their own hardware, storage, electricity, bandwidth, or optional hosting costs.

The MIT License applies to PopEx code, not automatically to:

- user music;
- recordings;
- compositions;
- arrangements;
- lyrics;
- generated transcriptions of third-party works;
- third-party datasets;
- model weights;
- dependencies;
- fonts or other bundled assets.

Every dependency, model, dataset, and bundled asset retains its own license. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

### Design principles

PopEx adopts the general principles of the MuseScore design handbook and translates them to an accessible web application:

- separate musical data from presentation;
- accessibility from the start;
- clear affordances and natural control placement;
- discoverability over hidden behaviour;
- continuous status feedback;
- user control, undo, and recovery;
- consistent interaction patterns;
- plain musician-facing language;
- minimal interface scope;
- no inactive placeholders for speculative future modules.

The interface should help musicians review and correct transcription results. It should not organize the user experience around worker processes, database rows, model tensors, or other implementation details.

### Architectural invariants

Do not design PopEx around chords alone.

The domain model must remain able to support:

```text
RecordingVersion
├── SourceAssets
├── TimingAnalysis
├── TonalAnalysis
├── Stems
├── PitchedNoteEvents
├── PercussionEvents
├── ChordEvents
├── InstrumentParts
├── Tablature
├── ScoreDocuments
├── Exports
└── TranscriptionRevisions
```

Required separation rules:

- raw model output is separate from cleaned notation;
- user corrections are separate from original predictions;
- analysis data is separate from UI layout;
- pitched events are separate from percussion events;
- score generation is separate from inference;
- tablature generation is separate from pitch recognition;
- every recording version has independent analysis and score data;
- schemas must remain versioned and migratable;
- expensive completed stages should be reusable and retryable.

### Canonical implementation order

The planned order after the audio-analysis foundation is:

1. Demucs stem separation using the maintained `adefossez/demucs` project;
2. raw pitched-note and percussion-event schemas and transcription;
3. baseline chord-event extraction for score symbols;
4. measure, rhythm, MIDI, and MusicXML score construction;
5. drum and auxiliary-percussion notation;
6. guitar and bass tablature generation;
7. synchronized score review and correction;
8. private arrangement/version grouping and comparison;
9. instrument-specific and modal-analysis accuracy improvements;
10. later chord-oriented play-along presentation;
11. separately designed public-library features, if approved.

This order may be adjusted when technical evidence requires it, but the MVP must remain centred on version-specific sheet music.

### Agent rules

Every agent working on this repository must:

1. Read this Product source of truth before beginning work.
2. Inspect current `main` before modifying a branch.
3. Preserve completed functionality unless explicitly instructed otherwise.
4. Keep each cycle narrow, independently testable, and reversible.
5. Avoid speculative empty modules and inactive UI placeholders.
6. Avoid redefining the MVP in branch documentation or PR descriptions.
7. Update the Current implementation status when behaviour changes.
8. Record material product changes here only after explicit user approval.
9. Treat this section as authoritative when older prompts or branch text conflict with it.
10. Clearly state limitations rather than exaggerating transcription accuracy.
11. Preserve the free, local-first, MIT-licensed core.
12. Verify third-party licensing before adding or redistributing models, data, or assets.

See [AGENTS.md](AGENTS.md) for the concise repository workflow.

---

## Current implementation status

The current implementation provides local ingestion, baseline audio analysis, optional local four-stem separation, baseline raw transcription, editable interpretation drafts, evidence-aware harmonic context, and persisted, versioned draft scores (pitched notes with chord symbols and part labels where available, plus a separate broad-voice drum part and guitar/bass tablature suggestions) with MIDI and MusicXML downloads, a structured review panel, and a local browser notation view. Musicians can review each bar against the recording and correct the draft; corrections are stored separately from predictions and can be undone. Recordings of the same song can be grouped privately by arrangement and version and compared side by side. The notation view renders existing draft MusicXML; it does not provide publication-quality engraving or reliable instrument-specific parts beyond the separated bass line.

Implemented capabilities:

- local audio/video upload;
- supported YouTube URL ingestion for user-authorized use;
- safe source retention;
- 44.1 kHz PCM `analysis.wav` normalization; a stereo recording with one side upside down, which would cancel out to silence, is put right in that copy, and so is one whose samples all lie beside zero, as some sound cards record them;
- persistent SQLite job history;
- separate source-preparation, audio-analysis, stem-separation, raw-transcription, interpretation, harmony, and score states;
- deterministic tempo, beat, tonal-centre, chroma, and tuning estimates with librosa;
- versioned analysis JSON;
- optional worker-isolated Demucs `4.1.0` separation into vocals, bass, drums, and other/accompaniment; the manual [real-model workflow](docs/runtime/demucs-linux-real-model-e2e.md) downloads the audited model with consent, separates a synthetic mix with it, then drafts the score and checks that every note comes from the separated stems (last passed 2026-12-22);
- explicit first-use consent before any model preparation or download;
- revision- and SHA-256-backed schema-3 stem manifests;
- safe stem details, preview, and download endpoints;
- recordings [beside standard tuning](docs/note-model.md#recordings-beside-standard-tuning), from tape speed or a guitar tuned by ear, are heard on their own semitones, and the review says how far to retune to play along;
- local raw transcription (`stem-notes-onset-v71`, schema 1) with separate pitched-note events, percussion events, and advisory beat alignment; [each drum is heard on its own](docs/drum-voices.md) (`drum-voices-v8`), learned from [recorded kits](docs/drum-voices.md#real-drum-kits) too, [an open hi-hat that is clearly heard](docs/drum-voices.md#open-hi-hats) is written as one (`open-hihat-v1`), also where [one drum plays alone](docs/drum-voices.md#one-drum-alone) in a song with drums, so hi-hats sounding with a kick or snare are found, [covered kicks and hi-hats are known by their lows and by the hits around them](docs/drum-voices.md#covered-hits) (older scores of a full mix with drums are flagged `drum-rhythm`), a loud piano or guitar playing alone does not pass for drums (older scores with drums are flagged `struck-notes`), and a mix, or a faint drums stem, without a steady drum part gets no drums, while the drums of [phone recordings, halls and poor copies](docs/drum-voices.md#phone-recordings-halls-and-poor-copies) get a second opinion of their own (scores from the earlier detector are flagged `drum-voices` until drafted again); [one quick line over a bass](docs/melody-line.md#one-quick-line-over-a-bass) is taken whole for the melody; separated vocal, bass and accompaniment stems use the bundled [Basic Pitch note model](docs/note-model.md) (Apache-2.0, run on the CPU with ONNX Runtime, nothing downloaded), which hears several notes at once, with bass and vocals reduced to one line that keeps the next note when the one before it still rings (older scores from stems are flagged `legato-lines`), and every note starts where its own pitch is struck, not where the model reported it (older scores are flagged `note-attacks`), and a held note with vibrato stays one note unless the model hears it struck again (older scores are flagged `held-notes`); notes that only leak from other instruments into a resting stem, and notes heard in near silence after the music, are left out and counted; up to three notes in a row more than an octave below the voice around them are marked and left out of the score (older scores from stems are flagged `leaked-notes`); without stems, the same model hears the full mix once and splits it into three estimated lines ([melody](docs/melody-line.md), [bass](docs/note-model.md#the-bass-of-a-mix), the chords between), each labelled as a line of the mix; the melody is the likeliest tune by loudness, length, movement and the tone of its notes (`melody-line-v6`; older scores of a full mix are flagged `mix-melody` or `melody-tone`), the bass is the likeliest line of low notes (`bass-line-v2`), and a repeated bass note is written [as often as it is struck](docs/note-model.md) (`bass-strikes-v2`; older scores are flagged `bass-strikes`), [the notes below E1 are known by their overtones](docs/note-model.md#the-lowest-string-of-a-five-string-bass) (`deep-bass-v1`), as is a [repeated note of the melody](docs/note-model.md#a-tune-that-repeats-its-notes) (`tune-strikes-v1`), and [overtones and echoes](docs/struck-notes.md) among the chord notes, of a full mix or of the accompaniment stem, are marked, kept in the transcription and left out of the score, and the melody of a voice stem is [its likeliest line](docs/melody-line.md#the-melody-of-a-voice-stem) without what the band leaves in it (`played-notes-v7`; older scores are flagged `echo-notes`), and [soft notes](docs/struck-notes.md#soft-notes) of the chords are heard at a lower limit and judged one by one, and [overtones are told from played octaves](docs/struck-notes.md#a-second-look-at-a-full-mix) (`played-notes-v7`); a line holds up to 12000 notes ([limits](app/score_limits.py) for half an hour of a dense song; older scores with thousands of notes are flagged `note-limit`); the notes that may not have been played are marked [doubtful](docs/struck-notes.md#doubtful-notes) (older scores marked every faint one and are flagged `doubtful-notes`); scores of a full mix from before the melody, bass and soft notes were heard this well are flagged `full-lines`, and drafting again hears the recording anew and keeps corrections; any source the model cannot process uses the pYIN pitch tracker, and the result says so;
- editable interpretation drafts (`editable-interpretation-v1`, schema 1) with source-aware pitched parts/phrases, conservative rhythm grid, and broad drum structure;
- evidence-aware harmonic context (`pitch-class-window-v1`, schema 1) with conservative chord candidates, unresolved accounting, and per-event warning preservation;
- attempt-scoped, nonce-bound harmony publication with previous-result preservation and orphan reconciliation;
- read-only, versioned pitched-note score previews built from matching completed transcription and analysis evidence;
- stdlib-only MIDI and MusicXML exports with explicit quantization warnings, raw-event provenance, ties across measure boundaries, notes of one source line that start and end together written as one chord in one voice, and a further voice only for notes that overlap with different timing; in the notation the accompaniment is a reading reduction (one chord per staff held until the next, at most four notes per staff, the most confident kept; a faint (below 0.4 confidence), very short (under 0.2 s) note that starts in the same written slot as a drum hit is left out as the drum heard as a pitch, and the review warnings count them) and fretted parts end overlapping holds at the next note, so every part reads in one voice per staff, while the score data and MIDI keep every note;
- bars that follow the recording (`beat-grid-v91`): a slow song whose eighths were tracked as beats is written at its own tempo, by the snare and what plays between the beats or, without drums, [by its notes](docs/free-bars.md#quarters-or-eighths), which also have to [divide the beat evenly](docs/beat-grid.md#a-tempo-that-the-notes-do-not-divide) (a long song is judged [stretch by stretch](docs/free-bars.md#long-songs); older scores tracked at 110 or more, or at 96 or more without drums or in a long song, are flagged `beat-level`); a tracked tempo at which the snare never repeats and notes fall on thirds of a beat is replaced by the related tempo at which it does repeat, and the score says so; beats that [stumble](docs/beat-grid.md#how-the-grid-is-built) are followed at the related tempo at which they run evenly; a beat that [slides between the beats](docs/beat-grid.md#a-beat-that-slides-to-the-side) in the middle of a song is put in line; a song that [changes its tempo](docs/beat-grid.md#a-song-that-changes-its-tempo) is counted on both sides; [parts in another time signature](docs/beat-grid.md#parts-with-different-time-signatures) keep their own bars in a song with drums; a song that [stops for a few seconds](docs/beat-grid.md#a-song-that-stops) is counted so that its groove goes on in whole bars; a tracked beat that [slips against steady drums](docs/beat-grid.md#a-beat-that-slips-against-steady-drums) gives way to the beat the drums keep; where the tracked beats [fit none of the drum hits](docs/beat-grid.md#a-tempo-that-nobody-plays), the hits say the tempo; [swing and running sixteenths](docs/beat-grid.md#swing-and-sixteenths-that-run-on) are written at the speed that is played; in 4/4 with drums, [the whole groove decides](docs/beat-grid.md#bars-under-a-real-groove) between beats and eighths and where bars start, also with syncopated kicks, sixteenth hi-hats and fills (older scores are flagged `groove-bars`); the number of beats per bar comes from where the kick drum, snare and bass notes repeat (3 or 4) when they clearly agree, and from the notes where the drums leave it open, as with a kick on every beat (older scores with drums are flagged `open-meter`); without drums, the bars [follow the harmony, the lowest notes and the long notes](docs/free-bars.md) from bar to bar, so a beat that was lost where a player stretches time no longer shifts every later bar, [a bar of two beats](docs/free-bars.md#half-a-bar) before a chorus is found there too, and it is heard when the tracker counted eighths or the music is in 6/8 (`meterSource: notes`; older scores without drums are flagged `free-bars`); else from the analysis, else an announced 4/4 fallback, and the harmony stage uses the same meter; a draft's bar lines come from the beats the analysis tracked, not from one global tempo, so a slightly wrong tempo estimate no longer slides the bars away from the music; steady recordings get one straight grid, recordings whose tempo moves get beats smoothed along a local curve, so a swinging or slowing tempo is followed and not flattened, detected onsets settle the grid on the played beat, and beat 1 comes from the kick and snare pattern together with where chords and bass change, so a kick on beats 1 and 3 alike no longer leaves it to chance, and with two chords in every bar the larger change marks the bar line (otherwise from confident analysis downbeats, otherwise from the likeliest beat, and the score says the bar start is unconfirmed; older scores are flagged `bar-start` until drafted again); measure times are the real times of each bar line and raw event times are never changed; see [bar grid](docs/beat-grid.md);
- persisted draft scores (`score-pipeline-v76`, builder `score-construction-v12`, document schema 28; schema-1 to schema-27 scores stay readable) built by an explicit action, with one-winner attempt claims, attempt-scoped immutable artifacts, and a SHA-256 fingerprint of the exact analysis, transcription, interpretation, and harmony versions used;
- [a tune alone](docs/note-model.md#a-voice-or-instrument-alone): a recording of one voice or instrument is written as one line without an accompaniment or chord symbols, and [its beat](docs/beat-grid.md#a-tune-alone) comes from where its notes start (`tune-beats-v1`);
- [slash chords](docs/audio-chords.md#the-bass-after-a-slash): a chord symbol names the bass where the written bass line holds another note of the chord than its root, as in `C/E` or `Am/G`; older scores with chord symbols are flagged `slash-chords`;
- chords heard in the audio (`audio-chords-v22`), the unsure ones [marked, with what else they could be](docs/audio-chords.md#doubtful-chords) (older scores with chord symbols are flagged `doubtful-chords`): the harmony stage also listens to the recording on every beat of the bar grid, using the separated accompaniment and bass where they sound and the harmonic part of the full mix where they fall quiet, and names major, minor, diminished, or no chord with a confidence, [chords whose root is in a walking bass](docs/audio-chords.md#over-a-walking-bass), [the sevenths of fusion and guitar music](docs/audio-chords.md#songs-full-of-sevenths), and [power chords](docs/audio-chords.md#power-chords) such as `C5` in songs that use them; [whether a chord has a seventh](docs/audio-chords.md#which-chords-have-a-seventh) (`7`, `maj7`, `m7`) is told by small decision trees learned from songs with known chords (`chord-sevenths-v1`; older scores with chord symbols are flagged `learned-sevenths`); the notes other than the melody settle major against minor where the sound alone is unclear, so a chord outside the key keeps its own third; a song that moves to another key is heard in the scale of each part; drum-only and silent stretches get no chord, weak segments are left unnamed, and suspensions and extensions are not claimed; the bass supports a chord's root and, at half that weight, its fifth, so a bass line moving between root and fifth stays on one chord instead of showing a second chord on beat 3; in 6/8 the chords are heard in eighth notes, so a change on the bar's second dotted quarter is found; a chord that lasts one beat (a push on beat 4, one chord per beat) is kept where the separated accompaniment clearly names it with the bass on its root, and the full mix keeps one only when it clearly outweighs the cost of a change; drafting again re-hears chords saved by earlier versions, and older scores with chord symbols are flagged `seventh-chords` or `bass-fifth` until drafted again, and 6/8 scores from before chord changes on the second dotted quarter are flagged `compound-chords` (each saved score records its written time signature; scores saved before that are read once at startup to fill it in); the score uses these chords when they exist and falls back to chords named from transcribed notes otherwise; no model is downloaded; see [chords heard in the audio](docs/audio-chords.md);
- chord symbols placed per measure only when one resolved harmonic candidate covers at least half the measure without a competing candidate, with every overlapping window (including unresolved ones) kept as review evidence; in 2/4, 4/4 and 6/8, a bar with no such chord shows two half-bar chords instead (in 6/8 the second starts on the second dotted quarter, shown as "G then A halfway through the bar") when each half has one resolved candidate covering at least 60% of it with no competitor at 20% or more and the two differ (saved as `chordChanges`, each traced to a harmonic window overlapping its half, exported as a second MusicXML `<harmony>` placed in the bar where it sounds, so notation viewers draw it over the right note, and shown as "Am then F from beat 3"); the halves follow each bar's own length on the beat grid, a musician's whole-bar chord correction replaces the pair, and scores built before this report the stale reason `half-bar-chords`;
- chord symbols exported as structured MusicXML `<harmony>` elements (root and alteration, kind, the printed suffix exactly as shown, and slash bass), so notation software can transpose and play them back; corrected symbols follow the same rule, and any symbol the strict parser does not fully understand is exported unchanged as words;
- editable-interpretation part labels on notes whose raw event maps to exactly one part; MIDI and MusicXML parts follow the source lines the notes were transcribed from rather than these labels;
- MIDI downloads with one named track per part (lead vocal, accompaniment, bass, guitar, drum kit), each with a General MIDI instrument, matching the MusicXML parts; drums use channel 10; the tempo changes at bar lines so that every bar starts where it does in the recording, every section start has a [marker](docs/song-sections.md#naming-sections), and the recording card says how to line the two up in a DAW;
- [a rhythm for every beat of every line](docs/rhythm-grids.md): each beat is divided in one, two, four, three or six, whichever explains its notes best, given how exactly the line is played, the beats around it, and what the other lines and the drums do at the same time (older scores with notes are flagged `beat-rhythm`);
- [swung eighths](docs/rhythm-grids.md#swing): when at least 16 confident offbeat note or drum onsets sit between 0.58 and 0.72 of the beat and outnumber straight offbeats at least 7 to 3, with few sixteenths, every line and the drum part are quantized against the swung offbeat and written in straight eighths under a "Swing" marking on bar 1; timing warnings measure from the swung position, the MIDI file plays the offbeats swung, and the score records `timing.swing`;
- no rest for [the short gap that is heard](docs/rhythm-grids.md#the-rule) before the next note of a line, because the note is nearly always still held (older scores with notes are flagged `short-rests`);
- [triplets](docs/rhythm-grids.md#triplets): eighth-note triplets, sixteenth-note sextuplets and quarter-note triplets across two beats, written as bracketed groups;
- [6/8](docs/beat-grid.md#how-the-grid-is-built): when the drums and bass give three beats per bar, the second accent on the "and" of beat 2, or a kick every six tracked eighths with the snare three later, marks 6/8; tracked eighths are thinned to every other one on the kick and quarter notes tracked between the kick's eighths are moved onto them, so each bar of three quarter-note beats is one 6/8 bar; the MusicXML is written in 6/8 with a dotted-quarter tempo mark, MIDI carries a 6/8 time signature, the recording page and comparison show 6/8, and the score records `timing.compound`; a fast waltz with its kick on every bar stays 3/4; without drums, a root-and-fifth bass marks 6/8 at the quarter-note pulse and bars of six eighths in threes mark it at the eighth, and fast three-beat bars that may be half of a 6/8 bar say so in the review notes;
- [bar lines the musician can move](docs/beat-grid.md#bar-lines-the-musician-sets) by one or more beats when beat 1 is in the wrong place: drafting again moves all bars there (older scores without drums are flagged `moved-bars`), re-hears the chords on the new bars and records `barPhaseSource: musician` and `sources.barLine`;
- a [change of time signature](docs/beat-grid.md#a-change-of-time-signature-set-by-hand) that you set from any bar on, up to the next one, in songs not counted in 6/8 or 12/8
- [single shorter bars](docs/beat-grid.md#a-single-shorter-bar), such as one bar of 2/4 before a chorus: in songs in 4/4 with drums they are looked for by the harmony, the bass and the drummer (`drummed-bars-v2`) and written, and a note names each one; the musician can remove one or mark another by giving the number of the bar, its beats and the side of it where the bars are right, drafting again leaves that side and moves the other, and re-hears the chords, MusicXML changes the time signature for that bar, MIDI plays no empty beats, and the score records `sources.shortBars` and the measure's own `beats`;
- a [tempo choice](docs/beat-grid.md#a-tempo-the-musician-sets) per recording, typed or tapped along with the recording, for a draft that counts half, twice or otherwise the wrong speed: drafting again follows the beat in the recording at about that tempo, re-hears the chords on the new beats and records `sources.tempo`; the saved analysis is unchanged;
- [every beat tapped by the musician](docs/beat-grid.md#beats-the-musician-taps) for a player who speeds up, slows down or waits: tap along on a phone or with the space bar, and drafting again puts bars, rhythms and chords on those beats, each moved to the notes played there; on 12 recorded piano performances this raises the correct bar lines from 55% to 98%;
- [6/8 and 3/4 told apart by the notes](docs/free-bars.md#three-or-six) in music without drums, whether the tracker followed quarters, eighths or dotted quarters, and the eighths of a 6/8 or 12/8 you choose found at any usual tempo (older scores in threes without drums are flagged `note-metre`);
- [songs whose beats divide in three](docs/beat-grid.md#beats-that-divide-in-three) but are counted in four, as many slow ballads, are written in 12/8 by themselves, and shuffles stay in 4/4;
- a [time signature choice](docs/beat-grid.md#how-the-grid-is-built) per recording (detect, 2/4, 3/4, 4/4, 5/4, 7/4, 6/8 or 12/8) beside the draft score: it replaces the detected meter when drafting again, re-hears the chords on the new bars, marks the saved score out of date until then, and is recorded as `meterSource: musician` and `sources.meter`; a 6/8 or 12/8 score's tempo is shown in dotted quarters; 12/8 is written from bars of six quarter beats in eighths (score schema 16), built as 6/8 and paired so that the heard chord changes fall on bar lines, because a 12/8 groove repeats its kick and snare every half bar; a slow detected 6/8 (66 dotted quarters per minute or slower) carries a review note suggesting 12/8;
- a separate drum part built from the raw percussion events, on eighths, or on sixteenths when the hits clearly show them by the same evidence a pitched line needs (`percussion.gridUnit`, schema 19; older scores with drums are flagged `drum-sixteenths`): broad voices (low drum, mid drum, tom-like, closed/open high-frequency, cymbal-like) come from a matching editable interpretation, otherwise from the documented raw hit-kind table; unresolved hits keep their own flagged lane and are never assigned to a drum; every hit keeps its raw event ID, time, strength and confidence, and same-voice duplicates in one slot are kept as evidence but written once;
- drum exports: a MusicXML percussion part (percussion clef, `unpitched` notes, documented display positions and noteheads, hands and low drum in two voices) and General MIDI channel-10 notes from a documented table; pitched notes never use channel 10;
- guitar and bass tablature (`tab-fingering-v3`) as a fingering layer separate from pitch transcription: standard tunings by default (guitar E2 to E4, 21 frets; bass E1 to G2, 20 frets) or a tuning the musician chooses per instrument (bass: 5-string, 6-string, Drop D, half step down, whole step down, Drop C#, Drop C; guitar: 7-string, 7-string with drop A, 8-string, 8-string with drop E, Drop D, half step down, whole step down, Drop C#, Drop C, DADGAD, Open G, Open D, Open E; when three or more notes have no place on the strings, the review names the nearest tuning that has one for most of them) and an optional guitar capo on frets 1 to 9 (frets then count from the capo, and the MusicXML marks "Capo n"), used for fingering, corrections and the MusicXML TAB staff, a deterministic Viterbi over hand positions that prefers compact shapes and staying in position and does not send the hand up the neck and back within a beat for one stray note (older scores with a guitar line are flagged `guitar-reach`), keeps a string free on which another note still sounds where the hand has a choice (older ones are flagged `ringing-notes`), and explicit `out_of_range`/`unplayable` statuses instead of dropped or transposed notes;
- chord shapes for a capo the musician chose: beside each concert-pitch chord symbol, the review shows the shape that sounds it (`Eb (C shape)` with a capo on fret 3), the piano roll writes it under the chord and with the other chords that a doubtful one could be, and the notation writes the shapes in brackets on the guitar part, or with the chord symbols when no line has guitar tablature; after a key change the shapes are spelled for the new key; a guitar tuned a half or whole step down is counted in, chords with additions such as `Cadd9` or `D7sus4` have shapes too, text that is no chord name gets none, and PopEx neither recommends a capo nor substitutes easier chords;
- honest tablature targets: bass tablature fingers the separated bass-stem line by default, or the full mix's lowest line when the recording has no bass stem (the score says so); guitar tablature is only written for a line the musician chooses and is labelled a fingering suggestion, never a detected guitar part; the choice is saved per recording and joins the score's input fingerprint;
- MusicXML instrument parts for tabbed lines with a standard staff (octave-transposing clef) and a synchronized TAB staff (`staff-tuning`, string and fret per note); every note appears once in the score;
- out-of-date detection: a saved score built from older evidence or tablature choices, a pitched-only score built before drum notation for a recording with percussion, a score built before tablature for a separated recording, or a score built on one constant tempo before bars followed the tracked beats, stays readable and downloadable but is flagged for rebuild;
- synchronized review: a persistent review player plays any bar, or all the bars shown, of the recording (or of a separated stem), once or repeated, at full speed or down to half of it in steps of a tenth, at the same pitch (on the sheet music page in steps of 5%, and there a passage that repeats can get 5% faster each time), marks the bar that is playing, and keeps the piano roll and the bars shown with the music; the [written notes themselves can be heard](docs/hear-the-score.md) at the same moment of the song, alone or beside the recording (left and right), and go on playing through a correction; in the notation, [one part can be heard alone or left out](docs/hear-the-score.md#only-your-part-or-without-it), to play it along with the others, and a bar can be [counted in](docs/hear-the-score.md#counted-in) first; a count over the recording, higher on beat 1, tells whether the bars are right, and stands where [tempo, time signature, bar lines and shorter bars](docs/hear-the-score.md#the-count) are set, each on a line that says what sounds wrong;
- a corrected chord is [offered wherever the same music comes again](docs/same-music.md) with the old chord: play each bar, untick what should stay, and write the rest with one press, which one undo takes back; a corrected note can be [corrected in the repeats too](docs/same-music.md#notes), with a tick box or the key R;
- in **Edit in a table**, the beat choices for new notes and drum hits follow the length of each bar. When moving a note or hit, changing the bar updates the beat limit and keeps the beat you typed so you can correct it if necessary.
- [matching drum hits](docs/drum-timing-corrections.md#change-matching-hits) can be heard bar by bar and changed to one voice together, with one undo for the selection.
- [drums can be written](docs/drum-timing-corrections.md#write-drums-where-none-were-heard) into a score in which none were heard, on the piano roll or in the table, and stand in the notation, MIDI and MusicXML like any drum part; [a groove of one, two or four bars](docs/drum-timing-corrections.md#copy-a-groove-to-other-bars) is copied to other bars in one step;
- [corrections on the piano roll](docs/note-timing-corrections.md): notes, drum hits and chords are chosen, changed, deleted and added where they are seen, with a press or the keyboard alone, each as one undoable correction beside the untouched prediction; on a phone the buttons stay in reach while the roll is in sight;
- [a notation page to play from](docs/local-score-notation.md#reading-while-you-play): a bar that is pressed plays from there, more than half of a laptop window is music, a full-screen view turns pages by whole lines of music with the arrow keys or a pedal, and one press leads from a bar to its correction; the strings of a TAB are chosen beside it, a guitarist can set or remove a capo while reading the TAB or chord symbols, bar lines that are off are moved where the count is heard, and an old score is drafted again there while it can still be read and played;
- musician corrections (pitch by semitone or octave, note start and duration, also in triplets, delete note, a doubtful note that is right, add a missing note to a line of the score or to one that was not heard, move a note into the melody or out of it with one press (`M`), or to any other line, tablature position, chord symbols on any beats of a bar, key signature from a bar on, drum voice and timing, delete drum hit, add a missing drum hit, copy the drums or one line of a bar to other bars) for one note or for several that are chosen with the mouse, by touch or with the keyboard (one press, one undo), kept as a versioned, revision-checked operation log in SQLite, separate from the immutable saved prediction; undo, redo, and an undoable reset; corrections survive redrafting: each one remembers the line, pitch and time of its note, the kind and time of its drum hit, or the bar it was written in, so it stays with the same sound when a new transcription numbers things differently, [written notes, drums and chords stay with their moment](docs/note-timing-corrections.md) when the bar lines, the tempo or the time signature change, and one whose target is gone is reported, never applied to something else;
- corrected and original views of the saved score and of every MIDI, MusicXML, and JSON download;
- a modal tonal context (`modal-collections-v8`) per score, whose [home note](docs/engraving.md#which-note-is-home) follows the order of the chords (older scores with chord symbols are flagged `home-note`): ranked candidates across Ionian, Dorian, Phrygian, Lydian, Mixolydian, Aeolian, Locrian, harmonic and melodic minor, major and minor pentatonic, and blues collections, from duration- and confidence-weighted notes, bass emphasis, the analysis chroma, and the chord symbols on the bars (their tones, and their roots as tonic evidence, since a song spends most time on its home chord); when the notes that would tell two same-tonic collections apart are barely heard (under 6% of the evidence), the reading is not counted as a rival and the usual collection (Ionian, then Aeolian, then the other modes) is written, so a song that never sounds its seventh degree gets one stable key signature; where the notes leave several key signatures open, [the heard chords choose among them](docs/engraving.md#names-of-chords-and-notes) (older scores with chord symbols are flagged `chord-signature`); but when one reading's own notes are clearly heard (louder than every stray pitch class outside both readings, at least 2%, and at least twice the other reading's own notes), the notes decide, so a song around G that sounds F natural and never F sharp is written without G major's sharp (older scores with notes are flagged `key-signature-notes`); ambiguity between relative modes, local regions (possible modulation or modal mixture), and a chromaticism score; the global analysis baseline is unchanged;
- [chords and notes named as musicians write them](docs/engraving.md#names-of-chords-and-notes): borrowed chords as flats (B flat in C major, not A sharp), chord notes after their root, and each accidental once a bar with naturals where a line returns;
- key signatures in MusicXML and MIDI: the signature whose seven notes hold most of the heard notes is written when it is at least twice as likely as the one of the best-ranked mode, so a misheard mode no longer writes the wrong sharps or flats (older scores with notes are flagged `signature-share`; music that keeps changing key is not forced into one signature); with their mode when the tonal centre reaches 0.50 confidence, or, when only the centre is uncertain (C major against A minor use the same notes), with MusicXML mode `none` when the notes clearly fit one signature (`signatureConfidence`, the chance of the signature given the heard notes, at least 0.50); flat or sharp spelling follows the signature, and accidentals appear only where a note differs from it;
- [changes of key signature](docs/engraving.md#a-song-that-changes-key): when a song stays in another key for at least eight bars, as in a last chorus a semitone higher, MusicXML, MIDI and the notation change the key signature there, chords and notes are named for the key of their bar, and a review note says where; while editing, the musician can set the key signature from any bar on as a correction;
- instrument parts by source line, the only reliable instrument evidence: lead vocal (vocal stem), melody (picked from the full mix, without stems), pitched lines (full mix, pYIN fallback), an explicitly labelled accompaniment reduction on a grand staff, [divided between the hands](docs/engraving.md#two-hands) the way a pianist would (accompaniment stem, or the rest of the full mix), and a bass line in bass clef (bass stem, or the lowest line of the full mix) when it is not tabbed; clefs follow each part's range, tempo and chord symbols sit on the top part, and each part carries a General MIDI program for playback;
- [rhythms written like printed music](docs/engraving.md): rests that show the beats, whole-bar rests, tied notes where one note cannot show a length or would hide the beat, dots, and eighths and shorter beamed by beat (by three in 6/8 and 12/8), in every pitched, tablature and drum part of the MusicXML and the notation view; a rest means that nothing is written there, not that the recording is proven silent;
- per-part MusicXML downloads for every pitched, tablature, and drum part;
- [a line written for the instrument that plays it](docs/engraving.md#a-line-for-a-clarinet-trumpet-saxophone-or-horn): a melody, vocal or bass line for clarinet, trumpet, four saxophones, horn, trombone, tuba, flute, violin, cello, double bass or bass clarinet, with its key signature and chord symbols, in an octave the instrument plays well, on screen, in print and as MusicXML;
- an [*8va* line](docs/engraving.md#passages-far-above-the-staff) over passages that would need four ledger lines or more;
- one written note per sounded note on a line: when the note model hears a held note as two pieces of the same pitch that land on the same written beat, the draft writes one held note (the more confident piece, lengthened) and says how many it joined; raw events are unchanged, and scores with notes from `score-pipeline-v23` or earlier are flagged `joined-notes` to draft again; the voice and bass lines are written [one note at a time](docs/rhythm-grids.md#one-voice-one-note-at-a-time), so a slide into a note is no chord;
- instrument range checks (`instrument-ranges-v1`) on the vocal line (E2–C6) and the bass line (B0–G4): notes outside the instrument's usual range are flagged in the review as likely octave errors or bleed, with an **Instrument ranges** summary and a suggested octave where moving the note lands inside the range within a fifth of its neighbours (**Use E2** while editing applies it as an ordinary, undoable pitch correction); derived from the shown score each time, so it follows corrections and never changes saved data;
- [words and dynamics](docs/local-score-notation.md#words-and-dynamics) at any bar, such as "rit.", "let ring" or "mf", typed by the musician and written on the sheet and in the MusicXML file;
- [lyrics](docs/local-score-notation.md#lyrics) under the melody, typed by the musician, a syllable for each note;
- locally rendered standard, drum and tablature notation from the existing saved MusicXML, with full-score/individual-part and corrected/original choices, a **Print or save as PDF** button that lays the shown bars out on A4 or US Letter pages without breaking a system across pages, prints on the chosen paper size, and keeps the first systems on page 1 with the title (Ctrl+P, ⌘P and the browser's menu print the same pages), explicit bar ranges and retry; native recording playback beside the displayed score, bar/range seeking and repeat with an estimated current-bar cue; [renderer workflow, limits and license audit](docs/local-score-notation.md);
- a private song library (`Composition → Arrangement → Recording version`): songs with credits, named arrangements, and per-recording version labels and kinds (studio, live, acoustic, concert, cover, remix, radio edit, other), stored as SQLite metadata only;
- side-by-side version comparison built from each version's own artifacts (duration, tempo, key estimate, meter, score status, bars, notes, chord symbols and chords unique to a version, compared by their place in the key when one version is played some semitones higher or lower, drum hits, fingered tab notes, corrections), and [bar by bar](docs/song-library.md#bar-by-bar) (`version-bars-v2`): which bars of a version are which of the first one, what is extra or left out, and where the chords differ; parts from different versions are never merged;
- a neutral web interface that looks like ink on paper, with a yellow highlighter that only marks places in the music; it follows the light or dark setting of the system, or the one chosen for the browser, with one self-hosted OFL font (Geist), and has a live piano roll drawn from saved score data (notes coloured by part, chord and drum lanes, bar numbers) in the hero and in every score panel, where its playhead follows the review player; motion respects reduced-motion settings;
- a keyboard-accessible draft-score panel with progress, layer-by-layer honesty notes, warnings, a piano roll and a bar-by-bar review table that show one section of the song, or sixteen bars, at a time, so that every bar can be reached (notes named by the line they come from; when the table is opened for editing, one compact row of controls per note or drum hit and each bar's harmonic evidence under its chord input, so the table fits the page), and MIDI/MusicXML/JSON downloads;
- retry and restart recovery that preserve completed source, analysis, stems, transcription, interpretation, and previously published harmony and scores;
- source, WAV, metadata, analysis, stem, transcription, interpretation, harmony, and score downloads;
- local Windows, Linux/macOS, and Docker workflows for the base application;
- optional validated Linux and Windows CPU runtime profiles;
- [one-action drafting](docs/one-action-draft.md): adding a recording starts drafting its score straight away, and **Draft the score** on any recording runs separation (when set up and allowed), note and drum detection, parts and rhythm, listening for chords, and score writing in order; finished steps are reused, anything after a step that ran again is redone, optional steps may be skipped with a stated reason, and the list shows how far each one is;
- a page for each recording that leads with its score (key, tempo, time signature, bars, sections, the notation and one download menu) and its piano roll; the notes to check, tempo and bar lines, tablature, drafting again and the steps behind the draft are one closed line each; a recording's score loads only on its own page and **Recording and steps** is one line for each step, with what it wrote as a download, so the page stays fast with long songs and many recordings (four recordings including a 4-minute song: 1.9 MB instead of 23.7 MB on load);
- [song sections](docs/song-sections.md) on the score's bar grid: where the arrangement changes and which sections sound alike (letters, not verse or chorus names), with the stems heard in each; a strip on each recording opens a section's bars in the notation view, MusicXML carries a rehearsal mark at each section start, and the library comparison lists each version's section sequence; musicians can name sections (Intro, Verse, Chorus) as corrections beside the detected letters, and the names appear on the strip, the notation page and the corrected MusicXML;
- a [song library](docs/song-library.md) that files a recording under its song in one step, suggested from the recording's name (title, artist, live/acoustic/remix/cover and other version kinds) and matched against existing songs, by title and, once drafted, [by sound](docs/song-library.md#recognised-by-its-sound) in any key; library rows show each version's length, tempo, key, bars and section sequence with notation, MusicXML and MIDI links, and a search box filters songs and versions; a recording can also be filed under its song while it is being added;
- an offline [accuracy scoreboard](docs/accuracy-scoreboard.md) for development: one command compares a saved draft score with a hand-written reference for the same recording (tempo, bar-grid drift, key, chord symbols and harmony windows over real time, and notes when the reference has them) and keeps runs side by side; it reads artifacts only and reports reference-free indicators separately from accuracy;
- synthetic, offline automated tests for ordinary repository CI.

### Current processing workflow

```text
local upload or supported URL
→ safe source retention
→ analysis.wav normalization
→ signal validation
→ tempo and beat estimation
→ tonal-centre, chroma, and tuning estimation
→ persisted analysis JSON and SQLite summary
→ optional explicit stem-separation action
→ optional first-use model preparation after consent
→ local worker separation into vocals, bass, drums, and other
→ atomic schema-3 stem manifest publication
→ explicit raw-transcription action (pitched + percussion events)
→ explicit interpretation action (parts, rhythm, drum structure, editable draft)
→ explicit harmony action (evidence-aware harmonic context, then chords heard in the audio)
→ optional tablature choices (bass line by default, guitar line chosen by the musician)
→ explicit score action (measures, chord symbols, part labels, drum part, tablature, tonal context, persisted draft score)
→ bar-by-bar review against the recording, separate undoable corrections
→ corrected (or original) MIDI/MusicXML/JSON downloads
→ optional grouping under a song and arrangement, and side-by-side comparison of versions
```

Supported upload formats: MP3, WAV, FLAC, AIFF (`.aif`, `.aiff`, `.aifc`), M4A, M4B, AAC, CAF, OGG (`.ogg`, `.oga`), Opus, MKA, MP2, WMA, the AMR and 3GP files of phones (`.amr`, `.3gp`, `.3ga`), and the sound of MP4, M4V, MOV, WebM, MKV, and AVI. FFmpeg has to be able to read what is inside; copy-protected files stay closed.

Stem separation is off until its runtime is installed: when `STEM_SEPARATION_ENABLED` is not set, PopEx turns it on by itself if the PopEx installer has put the runtime in its default folder, and the draft of a recording without stems offers **Set up stem separation** with the one-time command for this computer. The base application remains usable without the worker runtime, Demucs, PyTorch, model weights, a GPU, or network access to a model host.

## Analysis output

Every successful analysis writes:

```text
data/exports/{job_id}/analysis/audio-analysis.json
```

The versioned JSON contains:

- duration, sample rate, channels, peak amplitude, RMS, and RMS dBFS;
- silent or near-silent validation;
- global tempo estimate and confidence;
- beat timestamps and beat confidence;
- tentative downbeats and meter only when the baseline has enough evidence;
- tempo-stability estimate;
- global tonal-centre candidate, confidence, and ranked alternatives;
- 12-bin mean chroma vector;
- tuning-offset estimate in cents;
- library and analysis versions;
- warnings for uncertain or weak signals.

Detailed beat timestamps stay in JSON rather than being expanded into SQLite rows. SQLite stores compact summary fields for job lists and API responses.

### Tonal baseline and extensibility

The current deterministic baseline compares 24 profiles only:

- 12 Ionian/major candidates;
- 12 Aeolian/minor candidates.

It does not claim to detect Dorian, Phrygian, Lydian, Mixolydian, modal mixture, or modulation in the current cycle. The persisted schema uses open collection names and includes:

- `tonalCenter`;
- `primaryCandidate`;
- `candidates`;
- `localRegions`;
- `chromaticismScore`.

`localRegions` is reserved for later modulation and modal-mixture analysis. Compatibility fields `key`, `mode`, and `symbol` remain available while clients migrate to the extensible candidate structure.

## Stem-separation output

A successful separation atomically publishes:

```text
data/exports/{job_id}/stems/stem-separation.json
```

The schema-3 manifest records the worker profile and version, Demucs/PyTorch/Hugging Face Hub versions, audited model repository and full revision, checkpoint filename and SHA-256, selected device, warnings, and job-relative paths for the four raw WAV stems.

The current profile exposes approximately separated:

- vocals;
- bass;
- drums;
- other/accompaniment.

These stems are model outputs, not guaranteed isolated studio tracks. Musicians should review them against the source recording. Private source audio remains local; model preparation downloads only the approved public model assets after explicit consent.

## Processing status semantics

Source preparation, audio analysis, stem separation, raw transcription, interpretation, harmony, and score construction are tracked independently:

- `preparation_status` reports whether the source and `analysis.wav` were created;
- `analysis_status` reports whether timing and tonal analysis is not started, processing, completed, or failed;
- `separation_status` reports whether stem separation is not started, processing, completed, or failed;
- `transcription_status`, `interpretation_status`, `harmony_status`, and `score_status` report the same lifecycle for their stages;
- ordinary job serialization performs no runtime probe or network-capable operation;
- separation progress remains below 100 during worker execution and reaches 100 only after successful manifest publication and persistence;
- one atomic SQLite claim prevents concurrent duplicate separation attempts;
- transcription, interpretation, harmony, and score construction each use atomic one-winner attempt claims bound to exact attempt identities;
- a score completion is accepted only if the evidence fingerprint captured at claim time still matches the job inside the same write transaction;
- analysis failure does not convert successful source preparation into failure;
- separation failure does not downgrade source preparation or audio analysis;
- transcription failure does not downgrade source, analysis, or stems;
- interpretation failure does not downgrade raw transcription;
- harmony failure does not downgrade transcription or interpretation;
- score failure does not downgrade any earlier stage and keeps the last saved score readable and downloadable;
- a failed retry does not replace the last successful stem, transcription, interpretation, harmony, or score artifact, nor delete its files;
- interrupted separation is marked retryable at restart while earlier artifacts remain readable;
- interrupted transcription, interpretation, harmony, or score construction is marked retryable at restart while earlier artifacts remain readable.

## API

- `GET /api/network` (where another device in the same network can open PopEx, or `null` while only this computer can)
- `GET /api/health` (also reports `stemSeparation`: whether separation is on, whether its runtime was found automatically, and this computer's setup command; it never affects the health status)
- `POST /api/jobs` with `{ "url": "https://www.youtube.com/watch?v=..." }`; a video that is already here gets `409` with the `jobId` of its recording, unless `"again": true` is sent
- `POST /api/uploads` with multipart field `file`; a file that is already here gets `409` with the `jobId` of its recording, unless the field `again` is `true`
- `GET /api/jobs`
- `GET /api/backup` says how many recordings a backup would hold, about how many bytes, and whether it can be made now; `GET /api/backup/download` is the ZIP (409 while a step works on a recording)
- `PATCH /api/jobs/{job_id}` with `{ "title" }` renames a recording
- `DELETE /api/jobs/{job_id}` deletes a recording with its files, score and corrections (409 while a step works on it or a file is in use; then nothing is deleted)
- `GET /api/jobs/{job_id}`
- `POST /api/jobs/{job_id}/analyze`
- `POST /api/jobs/{job_id}/analyze?force=true`
- `GET /api/jobs/{job_id}/analysis`
- `GET /api/jobs/{job_id}/analysis/download`
- `POST /api/jobs/{job_id}/separate` with optional strict JSON `{ "allowModelDownload": true | false }`
- `GET /api/jobs/{job_id}/stems`
- `GET /api/jobs/{job_id}/stems/{kind}/preview`
- `GET /api/jobs/{job_id}/stems/{kind}/download`
- `POST /api/jobs/{job_id}/transcribe` with optional `?force=true`
- `GET /api/jobs/{job_id}/transcription`
- `GET /api/jobs/{job_id}/transcription/download`
- `POST /api/jobs/{job_id}/interpret` with optional `?force=true`
- `GET /api/jobs/{job_id}/interpretation`
- `GET /api/jobs/{job_id}/interpretation/download`
- `POST /api/jobs/{job_id}/harmonize` with optional `?force=true`
- `GET /api/jobs/{job_id}/harmony`
- `GET /api/jobs/{job_id}/harmony/download`
- `GET /api/jobs/{job_id}/score` with optional `?includeMeasures=true`
- `GET /api/jobs/{job_id}/score/download?format=midi|musicxml`
- `POST /api/jobs/{job_id}/draft` with optional strict JSON `{ "allowModelDownload": true | false }`: run every stage in order (see [one-action drafting](docs/one-action-draft.md)); every job carries a `draft` object with its progress
- `POST /api/jobs/{job_id}/score/construct` with optional `?force=true`
- `GET /api/jobs/{job_id}/score/saved` with optional `?includeMeasures=true`, `?includeMeasureTiming=true` (compact saved bar index/start/end only), and `?view=corrected|original` (default `corrected`); with measures, each bar names the others with [the same music](docs/same-music.md) as `sameMusic`
- `GET /api/jobs/{job_id}/score/saved/download?format=midi|musicxml|json` with optional `&view=corrected|original`; MusicXML also accepts `&part=<id>` for one part (ids are listed in the saved score's `exportParts`)
- `GET /jobs/{job_id}/notation` opens the local notation page; saved-export identity headers identify the actual score creation time, correction revision and view so concurrent changes cannot mislabel a render
- `GET /api/jobs/{job_id}/score/corrections`
- `POST /api/jobs/{job_id}/score/corrections` with strict JSON `{ "expectedRevision": n, "operation": {...} }` (`set_pitch`, `set_note_timing`, `delete_note`, `confirm_note`, `leave_out_doubtful`, `add_note`, `set_tab`, `set_technique`, `set_chord`, `set_bar_chords`, `confirm_chords`, `set_bar_words`, `set_bar_lyrics`, `set_drum_voice`, `set_hit_timing`, `set_hit_stroke`, `delete_hit`, `add_hit`, `set_section_name`, `start_section`, `join_section`)
- `POST /api/jobs/{job_id}/score/corrections/again` with `{ "expectedRevision": n, "measureIndex": 17, "bars": [41, 49] }` writes the chords of one bar in others too, as one step. The answer to a chord correction names the bars where [the same music comes again](docs/same-music.md) as `again`, or `null`
- `POST /api/jobs/{job_id}/score/corrections/together` with `{ "expectedRevision": n, "operations": [...] }` changes up to 500 notes as one step, all of them or none: `set_pitch`, `set_note_timing`, `set_line`, `set_tab`, `set_technique`, `confirm_note` and `delete_note`, each note once. A separate group can change up to 500 drum hits with `set_drum_voice`. Each `(eventId, hitIndex)` must be distinct and all operations must name the same destination voice.
- `POST /api/jobs/{job_id}/score/corrections/tune` with `{ "expectedRevision": n, "noteIds": [...] }` puts the notes of one phrase in the melody and [the rest of the tune with it](docs/melody-line.md#one-phrase-shows-the-rest), found by its sound, as one step. The answer says how many notes went `into` the melody and `out` of it as `tune`; a phrase that shows too little returns 422
- `POST /api/jobs/{job_id}/score/corrections/undo`, `/redo`, and `/reset` with `{ "expectedRevision": n }`; a stale revision returns 409
- `GET /api/library`
- `POST /api/compositions` with `{ "title", "credits"?, "arrangementName"? }` (409 when a song of that name exists and the credits do not tell the two apart); `PATCH` and `DELETE /api/compositions/{id}` (delete is refused while recordings are grouped under the song)
- `POST /api/compositions/{id}/arrangements` with `{ "name" }`; `PATCH` and `DELETE /api/arrangements/{id}`
- `PUT /api/jobs/{job_id}/version` with `{ "arrangementId": id | null, "label"?, "kind"? }`
- `GET /api/compositions/{id}/comparison`
- `GET /api/jobs/{job_id}/score/tablature`
- `PUT /api/jobs/{job_id}/score/tablature` with strict JSON `{ "bass": line | null, "guitar": line | null, "tunings"?: { "bass"?: tuning, "guitar"?: tuning }, "capo"?: { "guitar": fret } }`, where a line is `vocals`, `bass`, `other`, `full_mix`, `mix_melody`, `mix_bass`, or `mix_chords` (the last three are the full mix's top line, lowest line and chords when there are no stems), a bass tuning is `standard`, `five_string`, `drop_d` or `half_step_down`, a guitar tuning is `standard`, `drop_d`, `half_step_down`, `whole_step_down`, `dadgad` or `open_g`, and an optional `"capo": { "guitar": 0-9 }` counts guitar frets from a capo; rejected while a score is being built
- `GET /api/jobs/{job_id}/files/{file_name}`

Historical completed jobs are not analyzed, separated, transcribed, interpreted, harmonized, or scored automatically at startup. Use **Draft the score**, the steps under **Recording and steps**, or the corresponding endpoints. Active or already completed attempts are rejected rather than duplicated.

The web API never accepts a worker executable, runtime lock, cache root, model repository, model revision, checkpoint filename, checkpoint hash, device path, or arbitrary artifact path. Stem preview and download resolution always starts from the validated published manifest.

Score previews require completed source preparation, analysis, and raw transcription with matching persisted versions, timestamps, and event counts. They use the same evidence-gated eighth- or sixteenth-note grid per source line and show warnings for uncertain timing and pitch. The current draft contains one pitched part; percussion and harmony-to-measure mapping are reported as omitted. MIDI retains the full MIDI pitch range; MusicXML rejects pitches below C0 instead of shifting or dropping them. The `score` and `score/download` preview endpoints stay read-only and on demand.

Saved scores come from the explicit construct action. Each attempt writes one immutable `score/score-document.<attempt>.json` inside the job directory and becomes current only after its evidence fingerprint is re-checked. Saved-score reads reject symlinks, non-regular files, oversized or non-strict JSON, documents from another job, and metadata that disagrees with the job record. MIDI and MusicXML downloads are rendered from the saved document and are checked before a score is saved. API responses and the JSON download expose layer versions and timestamps but never artifact paths or internal attempt IDs. Superseded or failed attempt files are removed only while the job's database write lock is held.

## Local setup

### Updating

Stop PopEx, get the new version (`git pull`, or the new ZIP with your `data` folder copied into it), and start it as before; without the Windows script or Docker, run `pip install -e .` first. Recordings, drafts and corrections stay. Drafts of every earlier version open, and PopEx says when drafting again would use what it has learned since.

### Backup and moving to another computer

**Save a backup**, under **Settings**, saves one ZIP file with all recordings, scores, corrections and songs. Keep it on another disk. It is not encrypted, and it holds your recordings.

To bring it back, on this computer or another one, stop PopEx, unpack the ZIP into an **empty** `data` folder, so that `popex.sqlite3` and `exports` lie directly in it, and start PopEx, the same version or a newer one. A backup replaces a library and is not joined with one: give a `data` folder that is not empty another name first.

With Docker the library lies in a volume. Where PopEx has not been used yet, build it and unpack the backup, here `popex-backup.zip` in the PopEx folder, before the first start:

```bash
docker compose build
docker compose run --rm -v "${PWD}:/from" popex python -m zipfile -e /from/popex-backup.zip /data
docker compose up
```

Where it has been used, `docker compose down -v` empties the volume first. **That deletes the recordings and scores in it.** A CI job saves a backup, empties the volume and brings the backup back with these commands.

### Which Python

Python 3.12 or 3.13 works on every computer in this list. The newest Python is often too new: PopEx needs packages that follow some months later.

| Computer | Python |
| --- | --- |
| Windows, 64-bit (x64) | 3.10 to 3.14 |
| Windows on ARM | the x64 Python, not the one for ARM |
| Mac with an Apple chip, macOS 14 or newer | 3.10 to 3.14 |
| Mac with an Apple chip, macOS 13 | 3.10 to 3.13 |
| Mac with an Intel processor, macOS 13 or newer | 3.10 to 3.13 |
| Linux, x86-64 or ARM64 | 3.10 to 3.14 |

Linux is tested on 3.10, 3.13 and 3.14 with every change. Windows (x64) and a Mac with an Apple chip are tested on 3.10 and 3.14 after every change: all tests, and a score made from a recording. For the other rows, only the published packages were looked up (December 2026): PopEx has not been run on a Mac with an Intel processor, on macOS 13 or on Windows for ARM.

### Windows without Docker

Base-application requirements:

- Python 3.10 to 3.14, 3.12 recommended ([which one](#which-python));
- FFmpeg and ffprobe on `PATH`;
- optional: Node.js 22 or newer on `PATH`, needed only to add recordings from [YouTube links](#youtube-links).

`check_windows.ps1` lists anything missing. `run_windows.ps1` runs the check, creates `.venv`, installs PopEx and starts it. It installs the first time and after an update that needs other packages; otherwise it starts without the internet. It stops with a message when the check or the installation fails, and `-InstallOnly` installs without starting. A CI job runs these commands and the synthetic score smoke on Windows.

From PowerShell in the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\check_windows.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\run_windows.ps1
```

Common free installations:

```powershell
winget install -e --id Python.Python.3.12
winget install -e --id OpenJS.NodeJS.LTS
winget install -e --id Gyan.FFmpeg
```

Optional Windows x86-64 CPU separation runtime, using 64-bit PowerShell and CPython 3.13:

```powershell
pwsh -File scripts\install_demucs_windows_cpu.ps1
```

The installer creates an isolated runtime and performs `runtime-probe`; it does not download model weights. Restart PopEx afterwards: a runtime in the default folder is found automatically, without any configuration. See `runtimes/profiles/windows-cpu/INSTALL.md` for the trusted worker, runtime-lock, and recommended cache paths.

Close and reopen PowerShell after changing `PATH`. Open <http://localhost:8000>; do not browse to `0.0.0.0`.

### YouTube links

Files need nothing more than the setup above. To add a recording from a link, [yt-dlp](https://github.com/yt-dlp/yt-dlp) also needs a program that runs the site's own scripts: **Node.js 22 or newer**, or **Deno 2.3 or newer**. PopEx uses either one that is on `PATH`. Without Node.js, pip can bring Deno along (about 45 MB); the Docker image has it:

```bash
pip install -e '.[links]'
```

Sites change, and then links stop working until yt-dlp follows. When PopEx says so, stop it, update yt-dlp in the environment of PopEx, and start it again:

```bash
python -m pip install --upgrade "yt-dlp[default]"
```

On Windows, `.\.venv\Scripts\python.exe -m pip install --upgrade "yt-dlp[default]"` does the same, and with Docker `docker compose build --no-cache`. PopEx does not sign in anywhere and does not get around what a site refuses. Use links only for recordings that you may process.

### Linux or macOS without Docker

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e .
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

After that, `source .venv/bin/activate` and the last line start it, without the internet. To work on PopEx itself, install `'.[dev]'` for the tests and add `--reload` to the last line. It starts PopEx again whenever a file of the program changes, also in the middle of a draft.

FFmpeg and ffprobe must be installed separately and available on `PATH`; on a Mac, `brew install ffmpeg` does that. On an Intel Mac Homebrew may have to compile FFmpeg, which can take half an hour or longer.

Optional Linux x86-64 CPU separation runtime, using CPython 3.13:

```bash
bash scripts/install_demucs_linux_cpu.sh
```

The installer creates an isolated runtime and performs an offline-safe `runtime-probe`; it does not prepare or download the model. Restart PopEx afterwards: a runtime in the default folder (or `POPEX_DEMUCS_LINUX_CPU_DIR`) is found automatically. See `docs/runtime/demucs-linux-cpu.md` for the profile identity and trusted paths. Other macOS, ARM, CUDA, and MPS profiles are not enabled by these CPU installers.

### Docker

Docker Desktop or Docker Engine must be running:

```bash
docker compose up --build
```

Open <http://localhost:8000>. The `/data` volume preserves sources, WAV files, analysis JSON, stem manifests, stem WAVs, and SQLite history. The base Docker setup does not install the optional Demucs runtime or bundle model weights. A CI job runs `docker compose up --build` with this Dockerfile, drafts a score through the running container and checks the saved score survives a restart.

### Who can open PopEx

PopEx has no login. Started as above, only programs on the same computer can open it, and it keeps other websites out: it does nothing for their pages, and does not answer under a name that one of them could have set up.

To open it from a phone or tablet, start it with `--host 0.0.0.0` instead of `127.0.0.1` (with Docker, change the port in `docker-compose.yml` to `"8000:8000"`) and open `http://` with the address of the computer and `:8000`. **Everyone on that network can then listen to, change and delete your recordings**, so do it only at home, and never on a computer that the internet can reach. The page then says *Open to your network* at the top, and under *How it works* the address to open. On Windows, start it once with `scripts/run_windows.ps1` as usual, stop it, and then use `.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000`. If the tablet finds nothing under that address, the firewall of the computer keeps it out, and Python has to be allowed in private networks there.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `POPEX_DATA_DIR` | `data` | Local database and artifact root. One PopEx works with it at a time: a second one says so and stops, so a second start by accident cannot interrupt a draft. The compiled code of librosa is kept there too, unless `NUMBA_CACHE_DIR` names another folder |
| `POPEX_MAX_DURATION_SECONDS` | `1800` | Maximum accepted/analyzed duration. A song of a few minutes needs 1 to 2 GB of memory while it is drafted, 29 dense minutes took 2.4 GB |
| `POPEX_MAX_FILESIZE_MB` | `250` | URL source size limit |
| `POPEX_MAX_UPLOAD_MB` | `500` | Direct upload limit |
| `POPEX_SERVER_NAMES` | empty | More names under which PopEx answers, separated by commas, such as the one of a reverse proxy. `localhost`, addresses in numbers, names without a dot and names ending in `.local` always work |
| `POPEX_FFMPEG_BINARY` | `ffmpeg` | FFmpeg executable or explicit path |
| `POPEX_FFPROBE_BINARY` | `ffprobe` | ffprobe executable or explicit path |
| `AUDIO_ANALYSIS_ENABLED` | `true` | Analyze newly normalized media |
| `AUDIO_ANALYSIS_VERSION` | `baseline-librosa-v1` | Reproducibility and cache key |
| `AUDIO_ANALYSIS_TIMEOUT_SECONDS` | `300` | Analysis timeout guard |
| `AUDIO_SILENCE_RMS_THRESHOLD` | `0.0001` | Effective-silence threshold |
| `STEM_SEPARATION_ENABLED` | unset | Expose and run the optional local separation workflow. Unset: on only when the PopEx installer's runtime is found in its default folder (worker, lock and profile then come from there unless set); `false` keeps it off |
| `STEM_SEPARATION_VERSION` | `demucs-worker-v3` | Persisted service/manifest integration version |
| `STEM_SEPARATION_WORKER_EXECUTABLE` | empty | Trusted absolute worker executable path |
| `STEM_SEPARATION_RUNTIME_LOCK` | empty | Trusted absolute external `runtime-lock.json` path |
| `STEM_SEPARATION_CACHE_DIR` | empty | Private local model-cache root; enabled blank value uses a data-directory default |
| `STEM_SEPARATION_RUNTIME_PROFILE` | empty | Expected installed runtime-profile identifier |
| `STEM_SEPARATION_DEVICE` | `cpu` | Worker device: `cpu`, `cuda`, or `mps` when a matching profile exists |
| `STEM_SEPARATION_TIMEOUT_SECONDS` | `3600` | Per-separation worker timeout |

Worker, runtime-lock, cache, and profile values are trusted local configuration. Never derive them from a web request. Enabling the feature does not download a model at startup; the first model preparation occurs only after an explicit separation request with consent.

## Validation

```bash
pytest
python -m compileall -q app tests
node --check app/static/app.js
```

`pytest -n auto --dist loadfile` runs the same tests on every core, as CI does.

End-to-end synthetic smoke (requires FFmpeg and ffprobe; generates a tone melody over a drum pattern and drives upload, analysis, transcription, interpretation, harmony, and score construction, then checks the drum part in MIDI and MusicXML):

```bash
python scripts/smoke_score_pipeline.py
```

The same workflow against a server that is already running (started by `docker compose up`, `run_windows.ps1` or `uvicorn`): it uploads a synthetic recording over HTTP, starts **Draft the score** as the page does, and checks the saved score, its MusicXML and MIDI downloads and the notation page:

```bash
python scripts/smoke_running_app.py --base-url http://127.0.0.1:8000
```

Generated MusicXML can be checked against the official MusicXML 3.1 schema by pointing `POPEX_MUSICXML_XSD` at a local copy of `musicxml.xsd` (with `lxml` installed) and running `pytest -k musicxml_schema`. CI fetches the schema at a pinned W3C commit with SHA-256 checks for validation only; it is not redistributed.

To measure a change against a recording you know, score a saved draft against a reference you write for it (the [accuracy scoreboard](docs/accuracy-scoreboard.md)); save one run before the change and one after, then print them side by side:

```bash
python scripts/accuracy_scoreboard.py --score score.json --reference my-song.reference.json --label main --save results.json
python scripts/accuracy_scoreboard.py --table results.json
```

References for real recordings, the recordings, and scores generated from them stay outside the repository.

Tests generate synthetic click tracks, tonal signals, and tiny WAV stems. Ordinary repository CI does not install Demucs or PyTorch, access the network for model assets, run real inference, use copyrighted recordings, or commit model caches.

## Reliability behaviour

- Existing SQLite databases are migrated in place.
- Previously completed jobs remain readable with independent analysis, separation, transcription, interpretation, and harmony defaults.
- Interrupted analysis retains successful source preparation and becomes retryable.
- Interrupted separation retains source preparation, audio analysis, any previously published manifest, and its stem WAVs.
- Interrupted transcription retains source, analysis, and stems while becoming retryable.
- Interrupted interpretation retains raw transcription while becoming retryable.
- Interrupted harmony retains transcription and interpretation while becoming retryable.
- Interrupted score construction keeps the last saved score and every earlier artifact while becoming retryable.
- Analysis failures retain the source, `analysis.wav`, and metadata.
- Separation failures update only separation state and remain retryable.
- Transcription, interpretation, harmony, and score failures update only their own stage and remain retryable.
- Analysis JSON, stem manifests, raw-transcription, interpretation-draft, harmony, and score artifacts are written atomically.
- Runtime capability is probed at startup or explicit refresh, not once per job serialization.
- A missing or incompatible optional runtime does not prevent the base application from starting.
- Technical tracebacks are logged; user-facing runtime, cache, lock, and artifact paths are redacted or omitted.
- Meter, tonal-centre, separated stems, raw events, interpretation drafts, and harmonic candidates are estimates and carry warnings where applicable.

## Known limitations

- No dedicated PDF export or publication-quality engraving. The local notation view renders 1–400 selected bars at a time (up to 8 MiB MusicXML / 20,000 notes); complete MusicXML and per-part downloads remain available for larger scores. The SVG visual is not a replacement for the accessible structured review.
- Notation recording review follows saved draft bar times, not verified audio alignment. It plays the normalized full recording, the written notes on a plain synthesizer, or both; one shown part can be heard alone or left out, in the recording only when it was written from a separated stem, with the traces that separation leaves; stopping at a bar boundary is browser-timer approximate, not sample-accurate. Render again after editing to update the displayed score and its playback range.
- Tablature uses standard tuning unless the musician chooses one of a fixed list of tunings and capo (PopEx detects neither), and suggests one position per note; some notes (one in seventy of a played accompaniment, more in a draft of a dense mix) still cut off another one on their string, mostly where the hand has no better place, and other tunings are not modelled. Techniques (bends, slides, hammer-ons, tapping, palm mutes) are never heard; the musician [writes them by hand](docs/local-score-notation.md#playing-techniques). Guitar parts are never detected automatically.
- Drum notation uses broad voices on eighths, or sixteenths where most of the song clearly plays them. It does not claim specific kit pieces, sticking, ghost notes, accents, flams, or drum triplets; off-grid hits are counted and warned about. Accents and ghost notes [can be written](docs/drum-timing-corrections.md#accents-and-ghost-notes). So can [fills in triplets](docs/drum-timing-corrections.md#fills-in-triplets). Claps, ride, high and floor tom, side stick, foot hi-hat, tambourine, shaker and cowbell are never detected as such, but [can be written](docs/drum-timing-corrections.md#claps-ride-toms-and-percussion).
- Only the latest successful score is kept; corrections are re-applied to rebuilt scores by stable IDs. Raw predictions, interpretation drafts, and saved score files are never modified by score construction or corrections.
- Note starts and durations can be corrected in explicit quarter-beat steps or [in triplets](docs/note-timing-corrections.md#on-the-piano-roll), and [drum-hit placement](docs/drum-timing-corrections.md) too, within existing saved bars without changing raw timing or predictions; see [note timing corrections](docs/note-timing-corrections.md). Notes can be added to any line of the score, also to [a melody, bass or accompaniment that was not heard](docs/note-timing-corrections.md#on-the-piano-roll) (the same steps) and drum hits to any score that can hold drums (quarter-beat steps, half-beat steps before schema 19), marked as added by the musician; parts beyond these and the drums cannot be added, and drum durations cannot be changed; review playback uses the browser's audio element and each saved bar's start and end time.
- Every beat of a pitched line is written in one, two, four, three or six parts, whichever [explains its notes best](docs/rhythm-grids.md). Other tuplets, thirty-second notes and ornaments are written on the nearest of these places, with a warning about the shift. A clearly swung recording is written in straight eighths under a Swing marking, as one feel for the whole recording. Bars follow the tracked beats, so they are only as good as the beat tracking: a tracker that locks onto half or double tempo, or loses the beat in a free passage, gives wrong bars there until the musician sets the tempo or taps every beat. Where drums and harmony do not settle beat 1, bar lines may start on the wrong beat and the score says so. Apart from single shorter bars, the whole recording has one time signature.
- Chord symbols are review candidates placed at most one per measure, two at the bar's halves in even meters and 6/8, or, in bars of up to six beats that are not 6/8, one on each beat where the chord changes (score schema 17, on the four beats of 12/8 since schema 26; older scores with harmony are flagged `beat-chords`); chord changes on other beats, faster harmonic rhythm, and measures with competing or partial harmony show no symbol, and a half-bar change the chord detector merged into one window (chords that share notes, such as C and G) shows the merged chord; and chord symbols export as structured MusicXML harmony (root, kind, slash bass) only when the whole symbol is understood; anything else, such as `Am(add9)` or `Cmaj7#11`, is kept exactly as words rather than guessed.
- Instrument range checks cover only the vocal stem and the bass line, use general ranges (a singer's, a bass guitar's) rather than the performer's own, and miss octave errors that stay inside the range; a suggested octave is inferred from neighbouring notes on the same line, not heard.
- Interpretation part labels remain review annotations. MusicXML parts follow source lines (stems), not instrument recognition, so an accompaniment stem is one reduction rather than separate keyboard, guitar, or string parts; MIDI tracks follow the same parts.
- MIDI preserves overlapping unisons on separate melodic channels and includes meter and full-measure duration. More than 15 simultaneous copies of one pitch fail explicitly rather than truncate held notes or use the percussion channel.
- Raw transcription is approximate: the note model works on separated stems that contain bleed and artefacts, so accompaniment notes in particular include extra and missing notes. Without stems, the full mix is split into estimated lines: the melody can hold notes of other instruments (older scores of a full mix are flagged `mix-melody`) and the lowest line can pick up low chord notes. Note accuracy on real recordings has been measured on [a few short ones](docs/what-to-expect.md#real-recordings) only.
- Interpretation drafts are conservative reductions; pitched parts, rhythm grid, and drum structure require musician review.
- Harmonic context provides conservative chord candidates with unresolved accounting, not guaranteed complete chord symbols for every measure.
- Chords heard in the audio are limited to major, minor, diminished, `7`, `maj7`, `m7`, in jazz and fusion also `m7b5`, power chords, or no chord, so a suspended chord is written as the triad nearest to it; about half of the sevenths are named and two in five of the named ones are not in the annotations of the test songs; chords in passages without accompaniment are implied and less certain; a small preference for chords inside the scale of the song, or of each part when it changes key, can misname a borrowed chord. The recogniser was tuned on songs played by sampled instruments and measured on one real recording, so expect less from real recordings. It needs the harmony stage to be re-run on recordings harmonized earlier. A [bass other than the root](docs/audio-chords.md#the-bass-after-a-slash) is named (`C/E`), but more than half of the chords over such a bass are written as another chord, mostly on that bass note.
- Stem separation currently supports only the audited four-stem `htdemucs` profile.
- Separation quality varies by recording and does not guarantee complete instrument isolation.
- Optional runtime installation is separately managed and platform-specific; the base application does not install it automatically.
- The model checkpoint is not bundled and requires explicit first-use authorization for local cache preparation.
- The global analysis key estimate evaluates Ionian/major and Aeolian/minor profiles only; modal candidates come from the score's tonal context, which depends on transcription quality and treats relative modes as ambiguous when tonic evidence is weak. Tuning systems other than 12-tone equal temperament are not modelled.
- Dense pop arrangements cannot yet be represented as reliable instrument parts.
- URL ingestion depends on external platform availability and must only be used where the user is authorized to process the source.
- Recordings are grouped into songs by hand. PopEx says when a new draft sounds like one you have, but a version that changes the tune, the chords or the bars a lot goes unnoticed. The bars of versions are matched only where both drafts count the song at the same speed or one twice as fast; which of two equal passages was left out cannot be told.
- Accuracy on real recordings is not measured in CI. The accuracy scoreboard needs a reference written by hand for each recording, measures agreement with that reference only, and reports note accuracy only when the reference contains notes; no reference for a real recording is shipped.

## Next planned cycle

Work continues in small cycles on canonical step 9, instrument-specific accuracy, and on whatever makes the draft quicker to correct. Known gaps, in no fixed order:

- songs faster than about 180 BPM are often counted at half their speed, and are set right with one press;
- 5/4 and 7/4 [are heard](docs/beat-grid.md#bars-of-five-and-seven) only in songs with drums that clearly repeat so, and otherwise written only when they are chosen; 7/8 and 5/8 are heard the same way and can be chosen too; inside a song in quarter notes, single bars that end in the middle of a beat, such as one of 7/8 beside 4/4, [can be marked](docs/beat-grid.md#a-single-shorter-bar) but are not found without that;
- half-note triplets and thirty-second notes are written only by hand, and other tuplets not at all;
- suspended chords are written as the major or minor chord on the same root ([#423](https://github.com/zsyuyiie/popex/issues/423) says what was tried);
- the accompaniment reduction misses more notes than the melody and the bass do.

Confidence is always reported, and labels stay broad where the audio does not support precision.

A later chord-oriented play-along view and any separately designed public-library features remain out of the current roadmap unless approved.

## License

PopEx is licensed under the [MIT License](LICENSE).

Third-party dependencies, models, datasets, tools, and assets retain their own licenses. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
