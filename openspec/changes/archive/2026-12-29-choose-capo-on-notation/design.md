## Context

MusicXML puts shapes on the guitar TAB when there is one. Otherwise they accompany chord symbols, including changes inside a bar. A part written for a chosen instrument omits guitar settings.

## Decisions

Use the existing chord parser to report whether the displayed score has any named chord that can take a shape. The notation page already knows which parts have TAB and which instrument is selected. Keep requesting the small score summary.

Read the displayed fret from the saved score. Read the other choices afresh from the recording before saving, then use the tuning control’s rebuild, polling and redraw. The two requests are separate. If rebuilding fails after saving, show the previous score and its fret while the recording keeps the pending choice for a retry.
