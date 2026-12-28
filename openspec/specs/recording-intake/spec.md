# recording-intake Specification

## Purpose

Lets a musician bring one specific recording version into PopEx, kept privately on their own machine, as analysis-quality audio for every later step.

## Requirements

### Requirement: Local file upload
The system SHALL accept an uploaded audio or video file (MP3, WAV, FLAC, AIFF, M4A, AAC, CAF, OGG, Opus, WMA, AMR, 3GP, MP4, MOV, WebM, MKV, AVI and their variants) as a new recording, keep the original file, and prepare a 44.1 kHz PCM `analysis.wav` from it.

#### Scenario: Upload a supported file
- **WHEN** the musician uploads a supported file through the page or `POST /api/uploads`
- **THEN** a recording is created, the source is retained under the job directory, and `analysis.wav` is prepared without any network access

#### Scenario: Unsupported or unreadable file
- **WHEN** the uploaded file is not a supported, decodable format
- **THEN** the recording reports a failed preparation with a musician-safe message and keeps no partial analysis audio

#### Scenario: A voice note from a phone
- **WHEN** a rehearsal comes as an `.opus`, `.amr` or `.3gp` file, or a mix as an `.aif` file
- **THEN** it is added as any other recording, on the page and through `POST /api/uploads`

### Requirement: Supported link intake
The system SHALL accept a supported YouTube link for user-authorized use and prepare the same analysis audio from it.

#### Scenario: Add a supported link
- **WHEN** the musician submits a supported link with `POST /api/jobs`
- **THEN** the source is downloaded, retained and normalized as for an upload

#### Scenario: Unsupported link
- **WHEN** the link is not a supported platform URL
- **THEN** the request is rejected before anything is downloaded

### Requirement: Private, safe storage
The system SHALL keep every recording, artifact and correction in the local data directory and never expose local filesystem paths through the API.

#### Scenario: Artifact reads stay inside the job
- **WHEN** any file or artifact of a recording is requested
- **THEN** only validated, job-relative artifacts are served, and requests naming arbitrary paths, symlinks or other jobs' files are refused

### Requirement: Durable recording history
The system SHALL keep each recording's state in a local database, so that the steps it has completed survive restarts and later failures.

#### Scenario: Restart during processing
- **WHEN** the application restarts while a recording is being processed
- **THEN** the interrupted step is marked failed and can be retried, and the earlier completed steps and their artifacts remain available

### Requirement: A recording can be deleted
The musician SHALL be able to delete a recording with its files, analysis, scores and corrections. The page SHALL say beforehand what is deleted and that it cannot be undone, and SHALL need a second press. Deleting SHALL be all or nothing, SHALL NOT touch another recording, the song it was filed under or files outside PopEx's own folder, and SHALL be refused while a step works on the recording.

#### Scenario: Deleting
- **WHEN** the musician opens "Delete this recording" and presses the button that names it
- **THEN** its files and corrections are gone from the computer's PopEx folder, it is gone from the list and the library, and the song it was filed under is still there

#### Scenario: Changing one's mind
- **WHEN** the musician presses "Keep it"
- **THEN** nothing was changed

#### Scenario: A step is running
- **WHEN** a recording is being drafted or separated
- **THEN** the page does not offer to delete it, and a request is refused with 409

#### Scenario: A file is in use
- **WHEN** another program holds a file of the recording open and the system does not allow it to be moved
- **THEN** nothing is deleted, and the page says so in plain words

#### Scenario: The program stops halfway
- **WHEN** PopEx is stopped while it deletes
- **THEN** at the next start the recording is either whole or gone

### Requirement: Every recording can be reached
The page SHALL list every saved recording, the newest first, however many there are. The newest recordings and those a step works on SHALL stand in full. Older ones, and those without a score that only wait for their turn, SHALL take one line that opens in place. When there are many, the musician SHALL be able to find one by words of its name without regard to accents and capitals.

#### Scenario: The fifty-first recording
- **WHEN** 60 recordings are saved
- **THEN** the oldest can be opened from the page

#### Scenario: Opening an older one
- **WHEN** the musician presses the name of an older recording
- **THEN** it stands in full at the same place, and can be made one line again

#### Scenario: Finding
- **WHEN** the musician types "cafe live"
- **THEN** the recordings whose name, file or channel has both words are listed, among them "Café del Mar (Live)", also those beyond the lines shown before

#### Scenario: From the library
- **WHEN** the musician follows a link of the library to an older recording
- **THEN** that recording opens, also when a search was hiding it

#### Scenario: Ten songs in line
- **WHEN** ten files were added and the first is drafted
- **THEN** that one stands in full, and each of those that wait takes one line that says so

### Requirement: A recording can be renamed
The musician SHALL be able to give a recording another name in its place on the page. The new name SHALL be used wherever the recording is named, its notation, printed pages and downloads among them. Renaming SHALL change nothing else and SHALL NOT make the score out of date. The name of the uploaded file SHALL still be shown.

#### Scenario: A better name
- **WHEN** the musician presses "Rename", types "Midnight Train" and presses Enter
- **THEN** the card, the notation page and the next download carry that name, and the score is unchanged

#### Scenario: Progress updates while typing
- **WHEN** the list is refreshed while a name is being typed
- **THEN** what was typed is still there

#### Scenario: No name
- **WHEN** the field is empty and "Save" is pressed
- **THEN** the page asks for a name and the old one stays

### Requirement: Sides that cancel each other are heard
When one side of a stereo recording is upside down, PopEx SHALL turn it around in its working copy before listening. The low registers tell: they SHALL cancel, and no register that is heard SHALL stand clearly in the middle. The uploaded file SHALL NOT change, and any other recording SHALL be used as it is.

#### Scenario: One side upside down
- **WHEN** a song is uploaded whose right side is its left side upside down
- **THEN** it gets the same score as the ordinary recording of that song

#### Scenario: Music on one side only
- **WHEN** one side of the recording is silent
- **THEN** the working copy stays as it was

#### Scenario: A synthesizer that cancels by itself
- **WHEN** the loudest instrument of a song cancels between the sides, and bass and drums stand in the middle
- **THEN** the working copy stays as it was

### Requirement: A damaged file is named as such
A file that cannot be read as a recording SHALL be answered in plain words that say so and what to try, without the words of the tools behind it. Those SHALL go to the log, without local paths.

#### Scenario: Half a download
- **WHEN** the musician adds a video file that was only partly copied
- **THEN** the message says that it may be damaged or only partly copied, and to try another copy

### Requirement: One PopEx per data folder
A server SHALL hold its data folder for as long as it runs. Another one that is started on the same folder SHALL stop before it changes anything there, and SHALL say that PopEx is running already and how to run a second one. However a server ends, the folder SHALL be free afterwards. On a drive that knows no locks, PopEx SHALL start as before.

#### Scenario: Started twice by accident
- **WHEN** PopEx is started again while it analyses a recording
- **THEN** the second one stops with that sentence, and the analysis goes on and is completed

#### Scenario: After a crash
- **WHEN** a server was killed while it worked
- **THEN** the next one starts and marks the unfinished work as interrupted

### Requirement: Compiled code is never shared between processes
The compiled code that librosa keeps SHALL be written and read by one process at a time. A folder chosen with `NUMBA_CACHE_DIR` SHALL be respected.

#### Scenario: Damaged files in the installation
- **WHEN** the compiled files beside librosa were damaged by two processes that wrote them at once
- **THEN** PopEx does not read them and drafts scores

### Requirement: The page outlives a stop of PopEx
When PopEx does not answer, the page SHALL say in its header that it has stopped, that nothing saved is lost, and that the page goes on once it is started again. The recordings on the page SHALL stay. The page SHALL look for PopEx by itself and SHALL load the recordings again when it answers. A single request that fails while PopEx runs SHALL NOT count as a stop.

#### Scenario: The terminal is closed
- **WHEN** PopEx is stopped and the musician presses "Refresh"
- **THEN** the recordings stay on the page and the header says that PopEx has stopped

#### Scenario: Started again
- **WHEN** PopEx is started again
- **THEN** the page finds it within seconds, says so, and shows the recordings as they are now

#### Scenario: A cut-off upload
- **WHEN** PopEx stops during an upload
- **THEN** the page says that the upload was cut off and keeps the chosen file

### Requirement: The file picker shows one state
The page SHALL say in one place which file is chosen, or that none is, whether the file was picked or dropped. The control SHALL show the keyboard focus clearly.

#### Scenario: A dropped file
- **WHEN** the musician drops "Midnight Train.mp3" on the page
- **THEN** its name and size are shown, and nothing says that no file is chosen

#### Scenario: With the keyboard
- **WHEN** the button that chooses a file has the focus
- **THEN** an outline in the accent colour surrounds it

### Requirement: A new recording is shown in full view
After a file or a link is added, the page SHALL scroll to the recordings so that their heading, the line that says what is happening and the start of the new recording are all visible and not covered by the page header.

#### Scenario: The first upload
- **WHEN** a user uploads a file on a wide screen or a phone
- **THEN** the message about the new recording stands fully below the page header, with the recording under it

### Requirement: A dead address leads back
A browser that opens an address with nothing behind it SHALL get a readable page that says so, names the likely reason and links to the recordings. The page SHALL NOT repeat the address. The status SHALL stay 404, and the API SHALL keep answering in JSON.

#### Scenario: A bookmarked score of a deleted recording
- **WHEN** a musician opens the notation of a recording that was deleted
- **THEN** a page says that the recording is no longer in PopEx and links to the recordings

#### Scenario: A program asks
- **WHEN** a program asks the API for a recording that does not exist
- **THEN** it gets status 404 with JSON

### Requirement: A recording without sound is named as such
When a recording holds no sound, or hardly any, its card SHALL say so and what to check, also after PopEx was started again. It SHALL NOT offer to draft the score again or list steps that wait. A recording whose analysis failed for another reason SHALL keep its second try.

#### Scenario: A muted input
- **WHEN** a musician adds a recording that is silent throughout
- **THEN** the card says that PopEx hears no sound in it and to check the file and the input, without a button to draft

#### Scenario: An analysis that was interrupted
- **WHEN** the analysis of a recording with sound was interrupted
- **THEN** the score can be drafted, which repeats the analysis first

### Requirement: A link to a section leads to its heading
A link to a section of the start page, from the page itself or from another one, SHALL end with the heading of that section in full view below the header, also when recordings arrive later. The page SHALL NOT move once the musician scrolls, and reloading or going back SHALL return to where they were.

#### Scenario: From the notation to the library
- **WHEN** the musician chooses "Library" on the notation page
- **THEN** the start page opens with the heading of the library below the header

#### Scenario: Recordings arrive late
- **WHEN** the start page is opened at a section and the list of recordings loads a second later
- **THEN** the heading of the section stays where it is

#### Scenario: Scrolled meanwhile
- **WHEN** the musician scrolls while the page still loads
- **THEN** the page does not jump back to the section

### Requirement: The message under the form ends with the work
The message that a new recording is being prepared or drafted SHALL go once that recording is neither prepared nor drafted any more. A newer message under the form SHALL stay.

#### Scenario: The draft is done
- **WHEN** the draft of an uploaded recording finishes
- **THEN** the form no longer says that it is being drafted, and the list of recordings says that the score is ready

### Requirement: A link that fails says why
When a link gives no sound, the recording SHALL say the reason in plain words and what can be done, without options of a command line. The words and the version of the program that read the link SHALL be kept as technical details, without local paths. PopEx SHALL NOT sign in or get around what a site refuses.

#### Scenario: Too long
- **WHEN** a link leads to a recording over the length limit
- **THEN** the message names its length and the limit

#### Scenario: Live stream
- **WHEN** a link leads to a stream that is still running
- **THEN** the message says that a finished recording is needed

#### Scenario: The site has changed
- **WHEN** the site answers in a way that the installed yt-dlp cannot read
- **THEN** the message says that a newer yt-dlp often helps and where to read how

### Requirement: Links use the runtime that is there
Reading a link SHALL use Node.js or Deno, whichever is installed in a version that yt-dlp supports. When neither is found and the link fails for it, the message SHALL name both.

#### Scenario: Only Node.js is installed
- **WHEN** a musician with Node.js 22 and without Deno adds a link
- **THEN** yt-dlp runs the scripts of the site with Node.js

### Requirement: A full disk is told of before the work starts
Before a recording is taken in, prepared or drafted, the system SHALL check that what the step saves fits on the disk with room to spare for the database. If it does not fit, the step SHALL NOT start, and the message SHALL say how much room is needed and how much is free. A recording SHALL NOT stay in progress because its failure could not be saved.

#### Scenario: A long recording on a small disk
- **WHEN** a recording of 29 minutes is added and 200 MB are free
- **THEN** it is not prepared, and the message says about how much room it needs

#### Scenario: The size of the disk is not known
- **WHEN** the data folder is on a drive that does not say how much is free
- **THEN** the step starts as usual

### Requirement: Deleting works on a full disk
A recording SHALL be deletable when the disk is full. Its files SHALL make the room that the database needs.

#### Scenario: No byte is free
- **WHEN** the disk is full and the musician deletes a recording with its files
- **THEN** the recording is gone, and its room is free

### Requirement: Other websites are kept out
PopEx SHALL do nothing for a page of another website, and SHALL NOT answer under a name that another website could have in the public DNS, unless that name is set by the person who runs it. Its own pages, and programs on the computer that are no browser, SHALL work without any setting.

#### Scenario: A page sends a recording
- **WHEN** a page of another website sends an upload to PopEx through the browser
- **THEN** it is refused, and no recording is added

#### Scenario: A foreign name points at this computer
- **WHEN** PopEx is asked under a public name that is not set
- **THEN** it answers with nothing but how to open it

### Requirement: Open to one computer unless chosen otherwise
Every documented way to start PopEx SHALL open it only to the computer it runs on. How to open it to a network SHALL be documented together with what others can then do. While others can open it, the page SHALL say so, with the address to open and with what others can do.

#### Scenario: Docker
- **WHEN** PopEx is started with the Docker Compose file of the repository
- **THEN** its port cannot be reached from another computer

#### Scenario: Reading from a tablet
- **WHEN** PopEx was started for the network
- **THEN** its page says that it is open to the network, names the address to open on a tablet or phone in the same network, and says that everyone in it can listen to, change and delete the recordings

#### Scenario: Only this computer
- **WHEN** PopEx was started as documented
- **THEN** no address is named, and the page says how to open it to a network and what that means

#### Scenario: In a container
- **WHEN** PopEx runs in Docker, where it cannot know the address of the computer
- **THEN** it names no address, and says which setting opens it

### Requirement: Works without the internet
Once PopEx is installed, starting it, adding a file, drafting, correcting, showing the sheet and exporting it SHALL need no internet connection. The start script SHALL install only the first time and when an update needs other packages. Only adding a recording from a link, and getting optional programs or models, need the internet.

#### Scenario: On a train
- **WHEN** PopEx was started before on this computer, and there is no internet
- **THEN** the documented command starts it, and a file becomes a score

#### Scenario: An installation broke off
- **WHEN** the connection ended while packages were being installed
- **THEN** the next start installs again

### Requirement: Recordings that lie beside zero are heard like others
When the samples of a recording lie beside zero by more than a tenth of what sounds in it, PopEx SHALL centre each side in its working copy before listening. The uploaded file SHALL NOT change, and any other recording SHALL be used as it is.

#### Scenario: A sound card with an offset
- **WHEN** a song is uploaded that was recorded with a constant offset larger than the music
- **THEN** its score has the drums and notes of the same song without the offset

#### Scenario: Nothing but an offset
- **WHEN** a recording holds a constant offset and no sound
- **THEN** its card says that PopEx hears no sound in it, and no score is drafted

### Requirement: A malformed request gets a reason
A request that does not have the expected form SHALL be refused with a client error that names the field and the reason, whatever it holds, and never with a server error. The answer SHALL NOT repeat what was sent.

#### Scenario: A file where JSON belongs
- **WHEN** a program sends a file to an address that expects JSON
- **THEN** the answer has status 422 and says what is wrong

#### Scenario: A name with half an emoji
- **WHEN** a recording is renamed to a text that holds only the first half of an emoji
- **THEN** the name is refused with a sentence and the old one stays

### Requirement: The library can be saved in one file
The musician SHALL be able to save every recording with its scores, corrections and songs as one ZIP file from the page, also when PopEx runs in Docker. The file SHALL hold corrections up to the last one, and SHALL say inside how to bring it back. Unpacked into an empty data folder, on this computer or another one, it SHALL open as the same library.

#### Scenario: Another computer
- **WHEN** a backup is unpacked into the empty data folder of another PopEx, and that PopEx is started
- **THEN** its recordings, scores, corrections and songs are those of the backup, and the last correction can be undone

#### Scenario: A step is working
- **WHEN** a recording is being drafted and the musician presses "Save a backup"
- **THEN** no file is saved, and the page says to do it when the work has finished

#### Scenario: Only what belongs to the library
- **WHEN** the data folder also holds a model, compiled code or a link to a file elsewhere
- **THEN** the backup holds none of them

### Requirement: Several files can be added in one go
The musician SHALL be able to choose or drop several files at once, and each SHALL become a recording of its own. Files that PopEx does not read SHALL be left out and said so. A file that cannot be added SHALL keep none of the others back and SHALL stay chosen, with the reason. If PopEx is gone, all files that were not added SHALL stay chosen.

#### Scenario: Songs for a set
- **WHEN** the musician drops ten songs and a picture on the page and presses "Upload and prepare"
- **THEN** ten recordings are made and drafted one after another, and the page says that the picture was left out

#### Scenario: One of them fails
- **WHEN** the second of three files cannot be saved
- **THEN** the first and the third are added, and the second stays chosen with the reason

### Requirement: The same file is not added twice by accident
A file with the same content as that of a saved recording SHALL NOT become a second recording unless the musician asks for it once more. The page SHALL say which recording it is. A recording that could not be prepared SHALL NOT count.

#### Scenario: The folder is chosen again
- **WHEN** three files are added and two of them are here already
- **THEN** one recording is made, and the page names the two and offers to add them a second time with one more press

#### Scenario: A copy with another name
- **WHEN** a renamed copy of a saved file is added
- **THEN** the page names the recording that was made of it

#### Scenario: On purpose
- **WHEN** the musician presses "Upload and prepare" once more
- **THEN** the file becomes a recording of its own

### Requirement: The same video is not fetched twice by accident
A link to a video that a saved recording was, or is being, fetched from SHALL NOT be fetched again unless the musician asks for it once more. Links of one video in different forms SHALL count as the same. The page SHALL say which recording it is. A link that failed SHALL NOT count.

#### Scenario: Shared from the phone
- **WHEN** a video was added from the address bar and its "youtu.be" link is added later
- **THEN** nothing is fetched, and the page names the recording and offers to add it a second time with one more press

#### Scenario: A link that failed
- **WHEN** a link could not be fetched and is added again
- **THEN** it is fetched

### Requirement: Leaving the page while files are sent
While chosen files are being sent, the browser SHALL ask before the page is left. Once all of them were sent or have failed, it SHALL NOT ask.

#### Scenario: Opening a score too early
- **WHEN** the second of three files is being sent and the musician opens another page
- **THEN** the browser asks first, and all three are added when the musician stays

#### Scenario: Leaving while scores are drafted
- **WHEN** all files were sent and the scores are being drafted
- **THEN** the page can be left without a question, and drafting goes on

### Requirement: A file names its recording
An uploaded recording SHALL be named by the title in its file, and its artist SHALL be shown with it. Without a title, or with a placeholder or unreadable text there, the file name SHALL be used. When only the file name tells which version of the song it is, the name SHALL say that too. The name of the file SHALL still be shown, and nothing SHALL be looked up online.

#### Scenario: A numbered track
- **WHEN** `03 Track 3.mp3` is added, whose title is "Quiet Harbour" and whose artist is "The Test Band"
- **THEN** the recording is called "Quiet Harbour", with the artist and the file name beside it

#### Scenario: A placeholder
- **WHEN** the title in the file is "Track 03" and the artist "Unknown Artist"
- **THEN** the recording is called after its file, and no artist is shown

#### Scenario: The file name tells the version
- **WHEN** `Yellow (Live in Osaka).mp3` is added, whose title is only "Yellow"
- **THEN** the recording is called "Yellow (Live in Osaka)"

### Requirement: The musician's name for a recording stays
A name the musician gave to a recording SHALL NOT be replaced by a later step.

#### Scenario: Renamed while the file is prepared
- **WHEN** a file was just added, and it is renamed "Midnight Train" before its audio is ready
- **THEN** it is still called "Midnight Train" when the score is drafted
