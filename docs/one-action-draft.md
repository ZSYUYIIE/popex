# Draft the score in one action

A recording's score is built by several stages: separating instruments, detecting notes and drum hits, organising parts and rhythm, listening for chords, and writing the score. Each stage can still be started on its own, but a musician should not have to know the order. **Draft the score** runs them all.

## What happens

Adding a recording (a file or a link) starts drafting straight away. Drafting waits for source preparation and audio analysis, then runs:

| Step | Required | If it cannot run |
| --- | --- | --- |
| Separating vocals, bass, drums and accompaniment | no | The full mix is transcribed instead. Skipped when separation is not set up, or when its model has not been downloaded and you did not tick the box to allow it. |
| Detecting notes and drum hits | yes | Drafting stops; earlier results stay saved. |
| Organising parts and rhythm | no | Notes carry no part labels. |
| Listening for chords | no | The score has no chord symbols. |
| Writing the score | yes | Drafting stops; earlier results stay saved. |

The recording shows each step as it runs, with a mark for done, already done, skipped, or did not finish, and a short reason for anything skipped or unfinished.

## What each recording shows

A recording leads with its draft. Before the first score, and while a draft runs or after it failed, that is the button and the step list. Once a score is saved, the score comes first: its key (with how sure PopEx is), tempo, time signature and number of bars, then **Open notation**, **Download MusicXML** and **Download MIDI**. The finished steps and **Draft again** sit under **Draft it again**. Where [stem separation](../README.md#configuration) is not set up, **Set up stem separation** stands above it, closed, with the command for this computer and a button to copy it. When the score is out of date, **Draft again** becomes the first button. Preparation and analysis progress only shows while those are running or when they failed.

Everything a musician uses to check and correct the draft sits under one disclosure, **Review and correct**: the review notes, how the song is counted (tempo, time signature, bar lines, shorter bars), the corrections, the bars, tablature and the instrument stems. The bars are a piano roll and a table under one control, which shows a section of the song at a time, or sixteen bars when the sections do not cover the song. "Earlier" and "Later" go through all of them, and the notation opens at the same bars. Notes that say what you can do come first; the others are one click away. What is true of every draft (chord symbols and tablature are suggestions, how drums and accompaniment are written) stands apart under **True of every draft**. When a choice makes the score out of date, **Draft again** stands beside it. Below, closed until you open it, **How this draft was made** holds the analysis, raw notes, parts, chords and files. Its summary line gives the bar, note and chord symbol counts and how many steps need attention. It opens on its own while a stage started by hand is running, and it stays open or closed across page updates. With four drafted songs this keeps the recordings page about a tenth of its former length.

## Reuse

A step that already finished is reused. When a step runs again, every step after it runs again too, because its results would otherwise describe old evidence. A saved score is also rebuilt when it was made from older results or by an older version of PopEx. Harmony saved before chords were heard in the audio is run again so the score gets those chords.

So pressing **Draft again** on a finished recording is cheap: it only redoes what is out of date.

After an update of PopEx, *PopEx has learned since this draft* stands beside **Draft it again** on every recording whose notes or score an earlier version wrote (Cycle 336). It is a hint and not a warning. In 40 songs with real drummers that were drafted by the versions of Cycles 328 and 332, five had clearly more right bar lines the second time, one had fewer, and most changed little. A draft that lacks something this version would write is still marked as out of date. The notation page says that above the music too, and **Draft it again** there brings the score up to date without leaving the page. The old score can be read and played until the new one is there, however long that takes, and a draft that runs already is followed when the page opens.

## Model download

Stem separation uses a verified model that is downloaded once to a local cache. Drafting never downloads it unless you tick **Separate instruments first** next to the button. Your audio never leaves the computer.

## API

`POST /api/jobs/{job_id}/draft` with optional strict JSON `{"allowModelDownload": true | false}` returns 202 and the job. It returns 409 while the recording is already being drafted, while one of its stages is running, or when preparation failed. A failed analysis is run again first; without its audio the answer is 409.

Every job includes `draft`:

| Field | Meaning |
| --- | --- |
| `startUrl` | where to post |
| `canStart` | whether drafting can start now |
| `running` | whether a draft is waiting or running |
| `progress` | `null`, or `state` (`waiting`, `running`, `completed`, `failed`), `step`, `message`, `startedAt`, `finishedAt`, and `steps` with `key`, `label`, `outcome` (`ran`, `reused`, `skipped`, `failed` or `null`) and `note` |

## Limits

- The progress of the steps is kept in memory. When PopEx was stopped in the middle of a step, the recording says **Draft interrupted**, and **Go on drafting** picks up from the last finished step. It does not go on by itself.
- Steps run one after another in the background of the local server.
- Recordings take turns: one is drafted at a time, and one uploaded file is made ready beside it. The first in the line whose audio is ready goes next; a recording that already has a score goes before those that have none, because somebody is waiting to see it again. A recording that waits says how many come before it, and can be deleted. On four cores, four songs of four minutes took 149 seconds and 1.2 GB of memory this way, with the first score after 46 seconds; drafted at the same time they took 216 seconds and 2.8 GB, with the first score after 202.
- After a restart, the line goes on by itself: files that were not ready yet are made ready, and drafts that only waited wait again (`draft_waiting` in the database). The draft that was at work does not, because it may be what made PopEx stop.
