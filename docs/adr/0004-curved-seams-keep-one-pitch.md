# Curved Seams keep one Pitch; each side carries the strain within 5%

A Stitch Line set in by *e* round a closed curve is 2πe shorter inside the curve and 2πe longer outside it (docs/research/05 §7.5). On a hat, a Seam's two sides therefore have Stitch Lines of different lengths even when their edges match: a brim's head opening against the band's bottom edge differs by about 5% for a 3.2 mm offset. The research left open whether such a Seam punches its sides at different Pitches (Pitch·(1 + strain)) or accepts the mismatch, against the glossary's "one Pitch per Item".

Decision: one Pitch per Item stands; no second iron. A Seam's hole count is one number, chosen from its sides' mean Stitch Line length; every side spreads that many holes evenly over its own exact Stitch Line (never the edge length), so a longer side spaces them wider. A Seam gains a `kind`:

- **stacked** (the default, every Seam before this): the layers are punched through together, so each side stays within 3% of the Pitch *and* of each other (`HOLE_SPACING_TOLERANCE`, unchanged).
- **butt**: the edges meet edge to edge over a backing strip and each side is punched on its own at the holes the Pattern marks. Each side must stay within 5% of the Pitch (`SEAM_STRAIN_MAX`, Provisional, from the research's R8 strain limit); the sides may differ from each other by up to about twice that.

A Seam whose strain pushes a side beyond its allowance fails Check 2 and the Design changes (smaller offset, another join), not the iron. Fold-over and flanged Seams are not built yet; when they are, they fall under the same per-side allowance.

## Consequences

Card holders are unaffected (all their Seams are stacked). The 5% figure is a Provisional Value until a Mock-up of a butt-jointed band confirms the maker can punch and stitch it.
