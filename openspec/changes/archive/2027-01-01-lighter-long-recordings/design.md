# Design

Every step keeps its arithmetic, so no score has to be drafted again. Telling chords from noise now adds up its sound frame by frame, in the same order as librosa, and existing tests compare both bit for bit. The tuning that librosa estimates from the whole spectrum is measured in blocks, as the analysis already does.

Measured on a medley of made-up pieces of 29 minutes with 16,000 notes, four cores: 4.06 GB before and 2.37 GB after. All notes, drum hits and chords are the same. The time went from about 800 to about 630 seconds, each measured once.

What is left is mostly the recording itself, the libraries and the models.
