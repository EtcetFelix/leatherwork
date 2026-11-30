# 11: Size a hat from a head circumference

**What to build:** The research's sizing rules as Design fields and Checks: head circumference (and optional length/width) in the Design, the opening perimeter C_open = C_head + 2π(t_sweat + t_band/2) (R2, R5), the default regular oval (R3), quadrarc validity (R4), crown top perimeter against the band's top (R10), crown inset < r1 (R11), crown height / brim width ranges (R14), and the US hat size on the Build Sheet (R1). Today the agent computes the arcs and the engine only checks the Seams.

**Blocked by:** 04 (Engine vocabulary for hats)

**Status:** resolved

## Answer

A Design with a Head Opening states `head: {circumference, length?, width?}` (mm); ADR 0006. `src/leatherwork/sizing.py` measures the drawn Pieces against it for the Checks and the Build Sheet's Fit section:

- `head-opening` (blocking; R2, R5): the opening's perimeter against `circumference + 2 pi (sweatband + half band)`, within 1 mm. Also fails when a Head Opening has no `head`, or a `head` has no Head Opening.
- `head-oval` (blocking; R3, R4): a four-arc oval, as long and wide as the Regular Oval (or the stated head) moved out to the band, within 1 mm.
- `wrap-edges` (blocking; R10): each band edge against the Closed Edge it joins, within one Pitch (the opening as well as the crown top).
- `crown-inset` (blocking; R11), `crown-height` and `brim-width` (warnings; R14).
- Fit prints the stated head, US hat size (R1) and every figure above; seven new Provisional Values are flagged under "Rules used".

This also closes the last bullet of ticket 15 (an unexplained oval): `items/wide-brim-hat-fresh` was redrawn to the Regular Oval (opening 202.3 x 167.3 mm, end arcs 73.2 mm); `items/wide-brim-hat` was already within 0.4 mm of it and only gained its `head` line.
