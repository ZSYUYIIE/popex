## ADDED Requirements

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
