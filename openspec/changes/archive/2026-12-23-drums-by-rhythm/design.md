## Context

`drum-voices-v2` judges each onset by itself. Every true kick and hi-hat of the test songs has an onset, but a third of the kicks get a chance between 0.02 and 0.22. Nine wide bands cannot tell a kick from a bass note: both fill the lowest two.

## Decisions

- **A second set of trees, not a lower limit.** At a limit of 0.1, one written kick in seven would be wrong. Trees that also see the hits around an onset find more kicks and keep the written ones right.
- **Repeats by time, not by the beat grid.** The beat grid is made later and leans on the drums, so the second look finds the three most regular distances itself, in blocks of 24 seconds.
- **The recording is its own reference.** A drummer keeps the same drums through a song. A small ridge regression learns from the clear hits what they sound like, and judges each onset by the others only. It needs NumPy alone and nothing is stored.
- **Tested on real grooves.** The pop test songs all had a kick on 1 and 3 and a snare on 2 and 4, which flatters a search for repeats. The same songs now also have syncopated grooves with fills, ghost notes and bars that vary, and those decide.
- **Chances from trees that never saw the clip.** The second trees learn from five-fold chances. Otherwise they would trust the first look more than it deserves in a user's song.
- **Raw evidence stays raw.** An event is written only where an onset was heard. The second look never adds a hit at a silent place.

- **Two clear voices make a drum part.** The low chords of a piano sonata pass for kicks, and a second look that trusts repeats makes them surer. Over 146 drum-free pieces the fifth-clearest hit of the second voice in any 24 seconds never passes 0.33; in all but 11 of 339 with drums it is at least 0.4. So only hits with a confidence of 0.5 count towards a part.
- **The old rule for covered hi-hats goes.** It counted hi-hats around a hit by hand, which the second look now does better.

## Risks

- A drummer who leaves out one kick of a pattern could get it written where another sound starts at that moment. Training clips with varied bars keep this rare: with half of every bar left to chance, the results are as good as before.
