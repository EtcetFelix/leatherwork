# 04: Engine vocabulary for hats (2D)

**What to build:** What the hat research (02) says a flat-pattern hat needs, in the 2D engine: Pieces with cutouts that have named edges; one edge spanning several consecutive segments (an oval from arcs); Seams along curved multi-segment edges with matching holes; any new Seam join the research calls for (e.g. a band's bottom edge to a brim's cutout edge). Renders (SVG/PDF), area, Checks and Build Sheet all handle them; tiling handles a brim larger than a sheet.

**Blocked by:** 02 (Research leather hat construction)

**Status:** resolved

- [x] Pass/fail example Designs for every new or changed Check
- [x] Property test: hole counts match along curved multi-segment edges of equal length
- [x] GLOSSARY.md gains each new term (definition only)
- [x] Card holders unchanged (replay tests green)

## Comments

Resolved: MVP construction = single-layer brim with a quadrarc head-opening cutout, crown side band developed flat (its two ends butt-joined), crown top, all three Seams `kind: butt`. Pitch vs strain: ADR 0004 (one Pitch; butt sides each within 5%, Provisional). Out of scope, filed as needs-triage: 09-13. Test hat generator: tests/hat.py.
