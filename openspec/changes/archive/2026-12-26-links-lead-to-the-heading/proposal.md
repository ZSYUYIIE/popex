# Links lead to the heading

## Why

*Recordings* and *Library* on the notation page, and every other link to a section of the start page, lead to the wrong place. The browser scrolls there before the typeface and the recordings are in, and these move everything. Measured in Chromium, the heading ends up 100 to 200 pixels above the edge of the window, or several hundred below its place. Within the page a jump to a section that fades in stops 18 pixels too far, with the heading against the header, because the section slides while it fades in.

## What changes

- A page opened by a link to a section keeps that section in place until it is complete or somebody scrolls.
- The section a link leads to fades in without sliding.
- Reloading and going back stay with the browser, which returns to where the musician was.
