# Song sections

A draft score now marks where the song's sections change and which sections sound alike, so a musician can go straight to "the second time that full-band section comes round" instead of counting bars.

## How sections are found

Sections are measured on the score's own bar grid, so every section starts on a bar line.

For each bar, PopEx measures:

- how loud each separated stem is (vocals, drums, bass, accompaniment), when the recording has stems;
- the harmony of the mix (chroma);
- the timbre of the mix (MFCC).

A novelty curve over the bar-to-bar similarity matrix (a checkerboard kernel four bars wide) marks where the sound changes. A section is at least four bars long. Sections whose average sound is close enough share a letter, assigned in order of first appearance.

Each section also lists the stems clearly playing in it. A stem counts as playing when its level in that section is within 15 dB of its own loud level (90th percentile over the recording) and above -55 dBFS. The UI shows this as "drums only", "full band", "vocals, drums, accompaniment" and so on.

Method version: `bar-sections-v1`, in `app/song_sections.py`.

## What the letters mean

Letters mean "these bars sound alike". They are not verse or chorus names, and PopEx does not claim to know a song's form; the musician can name sections (see below). Two sections with the same chords can get different letters when the arrangement changes (for example the bass comes in), and a verse and chorus over one loop can share a letter when they sound alike.

Letters are per recording. An "A" in a live version and an "A" in the studio version are unrelated.

## Naming sections

Under the strip, **Name and move the sections** lists every section with a box for its name, such as "Intro", "Verse 1", "Chorus" or "Bridge". Names are musician corrections: they are saved in the score's correction log beside the detected letters, can be undone like any other correction, and never change the original prediction. Leave a box empty to clear a name.

When a letter repeats and only one of its sections gets a new name, **Give every section with the same letter the same name** (on by default) copies that name to the others. Turn it off to name repeats separately, for example "Chorus 1" and "Chorus 2".

Named sections show the name first and keep the letter: on the strip ("Chorus, D · 29-44"), on the notation page's section buttons ("Chorus (D)"), and as the rehearsal mark text in the corrected MusicXML. The MIDI file has a marker with the same text at the start of every section, which many DAWs show above the bars. The original-prediction downloads keep the letters. The in-app notation view draws the marks too, including on the first bar of the range you render.

Correction: `{"op": "set_section_name", "target": {"startMeasure": 28}, "name": "Chorus"}` (name 1 to 40 characters on one line, or `null` to clear). It does not apply when no section starts at that bar, for example after the score is drafted again with different sections.

## Moving, adding and joining sections

In the same list, **from bar** says where a section starts. Change it and press **Save sections**: the section before it ends one bar earlier than that. **Join to the one before** takes a start out. **New section from bar** cuts the section that plays there in two; the new one keeps its letter until you name it, because nobody compared the halves. For the same reason the option that gives every section with one letter the same name is off once you have set a start.

Saving several changes is one step, and **Undo** takes it back as one. The sections PopEx found are kept: a start you set is marked, and the original-prediction downloads do not change. The instruments behind a section are those measured for the section that holds at least three quarters of its bars; otherwise none are shown.

The rehearsal marks, the MIDI markers, the section buttons on the notation page and the pages of bars follow the corrected starts. When the song is drafted again, your starts stay with their moment in the recording.

Corrections: `{"op": "start_section", "measureIndex": 28, "name": "Chorus", "label": null}` and `{"op": "join_section", "target": {"startMeasure": 28}}`. An older PopEx cannot read a correction log that has them.

## When there are no sections

The musician can still mark them: **Mark the sections yourself** makes the first cut.

The score carries a note instead of sections when:

- the score has fewer than 16 bars;
- the sound does not change enough between bars;
- the analysis audio cannot be read.

Finding sections never stops a score from being built.

## Where sections appear

- **Score document** (schema 7): `sections` with `version`, `note`, and `sections` (`startMeasure`, `endMeasure` exclusive, `label`, `boundaryStrength`, `heard`). Schema 1 to 6 scores stay readable without sections.
- **Saved-score API**: `sections` adds bar counts, start and end times in seconds, `heardText`, and an explanation of the letters.
- **Recording card**: a proportional strip under the draft; each section opens the notation at its bars.
- **Notation page**: "Go to a section" buttons render that section's bars. The page also accepts `?bars=17-32`.
- **MusicXML**: a boxed rehearsal mark with the section letter at the first bar of each section, in the first part.
- **Library comparison**: each version's section sequence, for example `A B C D E C`.

Scores built before sections are reported as out of date (reason `sections`) when they have at least 16 bars; drafting again adds sections.

## Limits

- Boundaries come from changes in sound. A section that changes only in lyrics, or a gradual build, may not get its own boundary.
- Without stems, sections rely on the mix alone and say nothing about which instruments play.
- Bars before the first tracked beat (a pickup) are measured from the start of the recording.
