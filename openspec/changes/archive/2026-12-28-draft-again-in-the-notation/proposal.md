## Why

The notation page shows a score that is out of date without saying so where one reads. The only word about it is one of the notes below the music, and it sends the musician to another page to draft again.

Song 346 of the local test set after its bar lines were moved in the review but the song was not drafted again: the notation page opens with the old bars. Nothing above the music tells that they are old; the sentence "This draft is out of date" stands under 92 bars of score.

## What Changes

- A line above the music says that the score is out of date: something it is made from has changed, or an older PopEx wrote it.
- **Draft it again** drafts the song on this page and shows the new score. The button is left out while the song cannot be drafted.
- The sentence below the music goes, because the line above says it.

## Capabilities

### Modified Capabilities

- `score-review`: an old score is brought up to date where it is read.

## Impact

The notation page's script, style and template, tests and docs. The existing endpoints are used. No stored data changes.
