# The Design states the head; Checks hold the hat to it

Until ticket 11 a hat's size lived only in its arcs. The agent worked a head circumference into a Head Opening by hand, the engine checked the Seams, and the Build Sheet printed the head the opening happened to fit. Two hats for the same 570 mm regular-oval head came out with openings 202.6 x 167.0 mm and 204.3 x 169.3 mm, both 581.9 mm round, and nothing said which was right.

Decision: a Design with a Head Opening (a Wrapped Piece standing in a Cutout) must state `head: {circumference, length?, width?}` in mm, and the engine measures the drawn Pieces against it. It does not generate the arcs (ADR 0001: the agent writes the Design).

- **Perimeter** (`head-opening`, blocking; docs/research/05 R2, R5): the opening is `circumference + 2π (sweatband + half the band's thickness)` round, within 1 mm.
- **Shape** (`head-oval`, blocking; R3, R4): the opening is a four-arc oval, and its length and width are the head's plus twice that same distance, within 1 mm each. With `length` and `width` unset the head is the Regular Oval: the ellipse of that circumference (Ramanujan's formula) that is 35 mm longer than wide. This reproduces the research's worked example to 0.1 mm (198.5 x 163.6 mm for 570 mm; Ramanujan's perimeter for those axes is 570.0 mm), a construction the research used without stating it. Given the perimeter, the length and the width, a four-arc oval's end radius is fixed, so no rule is needed for it.
- **Crown and brim** (`wrap-edges`, `crown-inset`, blocking; `crown-height`, `brim-width`, warnings; R10, R11, R14).

A Head Opening that is not the Regular Oval is therefore never silent: either `check` fails, or the Design states the head's length and width and the Build Sheet's Fit section prints them. There is no free-text reason field: the only reason the research gives for another oval is another head.

## Considered Options

- **Keep deriving the head from the opening** (the Fit section before this): nothing to state, but a mis-sized opening just prints a different hat size.
- **Compare only length minus width with 35 mm** (R3 as written): both hats above pass, though their end arcs differ by 12 mm.
- **A `reason` field for a non-default oval**: lets any shape through on the strength of prose the engine can't check.
- **Scale the research's 570 mm oval by the perimeter ratio** (as the research's example does): simpler, but length minus width then grows with the head and with the leather's thickness; moving the oval out keeps it 35 mm.

## Consequences

Every hat Design gains one line. The ear-shade hat (`items/wide-brim-hat-fresh`) was redrawn to the Regular Oval; the neck-shade hat already lay within 0.4 mm of it. The 1 mm tolerance, the 35 mm difference, the 2π model and the R14 ranges are Provisional Values, flagged on the Build Sheet until a Mock-up is worn. The sweatband is still a fixed 3 oz; a Design that needs another thickness needs a field for it first.
