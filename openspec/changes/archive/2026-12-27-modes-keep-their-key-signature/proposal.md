# Songs in a mode show their key signature

## Why

A song in F Dorian has three flats. The notation page and its printed sheets show none, while the notes are written as if they stood there: A and E where A flat and E flat are meant. A musician who plays from the sheet plays wrong notes.

The MusicXML file is right. The renderer of the page draws a key signature for major, minor and unnamed keys only, and nothing for a mode. PopEx names Dorian, Phrygian, Lydian, Mixolydian and Locrian where it hears them, so every such song is affected.

## What Changes

- The page gives the renderer the sharps or flats without the name of the mode. The key is still named above the music.
- Downloads stay as they are: MusicXML has names for the modes, and notation programs read them.

## Impact

- Specs: `score-export`
- Code: `app/static/score-notation.js`
