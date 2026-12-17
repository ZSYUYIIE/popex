# Design

## Context

Corrections are an ordered operation log replayed onto a detached copy of the saved score. Every corrected document must pass the same validation as a saved score before a correction is accepted. See proposal.md for the gap.

## Goals / Non-Goals

**Goals:** added notes and hits that behave like predicted ones in every view, export, count and later correction.

**Non-Goals:** adding notes to a line the score does not have (no rhythm grid exists for it), adding new parts or instruments, or adding hits to a score without a drum part (its voice source would be undefined).

## Decisions

- **Identity from the operation.** An added note is `added-<operation id>`; an added hit is event `added-<operation id>` with hit index 0. These identities are stable across replays and rebuilds, and they never collide with raw event IDs, which start with a letter and digits (`p000029`, `r000009`).
- **Honest provenance fields.**
  - Notes: `confidence` 1.0, `added: true`, no raw pitch shift, and `sourceWarnings` empty.
  - Hits: `rawKind` `added`, `sourceKind` `musician`, `interpretationPlacement` none, `strength` and `confidence` 1.0.
  - Times in seconds come from the bar's saved start and end. Nothing claims audio evidence it does not have.
- **Same constraints as timing corrections.** Notes use quarter-beat steps and hits half-beat steps, so every added event sits on its line's grid and passes saved-score validation. On a tablature line the existing re-fingering picks a free string, and an impossible same-string overlap is refused, as for timing corrections.
- **Part label.** An added note takes the part label its line's notes already share, when they all share one; otherwise it has none. Lines map to MusicXML parts by source line, so it is always written in the right part.

## Risks / Trade-offs

- [Correction logs with the new kinds read by older code] → older code reports them as unsupported operations, never silently drops them. This holds within schema 1 because operation kinds are validated by name.
