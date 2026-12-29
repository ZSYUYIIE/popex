## Decisions

Read the current recording's visible measures. Subtract each measure's nominal start from the stored beat, including after short bars. Match the current voice and exact position on the drum grid. A matching position is only a candidate. The player chooses every additional bar.

Use a native disclosure beside the single-hit controls, individual checkboxes, the existing bar player, a voice menu and an explicit action. Recheck the score snapshot and choices at submission. Reuse the existing revision guard, event and hit index, anchor, correction step, undo, redo and export paths. Only distinct voice edits with one destination voice may form a drum step. Mixing notes and hits or sending a missing target fails before saving.

## Boundaries

No inference change, new dependencies, storage migration or cross-recording search. Same-slot collisions follow existing single-hit notation rules. The previous broad drum estimate stays accessible in the original view.
