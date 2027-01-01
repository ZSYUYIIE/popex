## Decisions
- A short reader of its own (`app/chord_names.py`): the start of the name gives the kind, every further piece must be known, and nothing may be left over. `C(9)` and `C713` are refused, since it is not clear what they mean.
- MusicXML has no kind for a suspended seventh: it is a suspended fourth with an added 7. `alt` is a dominant with a raised fifth and a lowered and a raised ninth.
- Degrees carry `print-object="no"`, since the text of the kind says them already.
- The bundled sheet renderer ignores that text and would print `C7(alt ♯5)`. The notation page writes these names as words before it draws, which looks as it did.

## Measured
Of 99 spellings tried by hand, 56 were not read before. Now four are not: `N.C.`, `NC`, `c` and the German `H7`.
