# Printing from Safari

## Why

PopEx was only ever tried in Chromium. Checked now in Firefox 162 and in WebKitGTK 2.52, which has the engine of Safari, the whole workflow works in both, except for printing from WebKit:

- Every page is followed by an empty one: a full score of 2 pages printed on 4, four parts of a page each on 8. WebKit scales a sheet to the width between the margins. Where it does not take the margins from the page (Safari before 18.2, WebKitGTK), the sheet then is about 8 mm too high.
- From the second part on, the title of the song lies on top of the name of the part.

On the notation page, "Correct bar 1" also read "Correct b" until the page was scrolled.

## What changes

- In WebKit the printed pages are 10 mm lower (9 mm on Letter). Other browsers print as before.
- The title is where it belongs on every sheet, and the link is painted whole.
- The docs say which browsers were checked, and how.
