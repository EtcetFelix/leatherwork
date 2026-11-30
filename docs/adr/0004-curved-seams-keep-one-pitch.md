# Curved Seams keep one Pitch; each side carries the strain within 5%

A Stitch Line set in by *e* round a closed curve is 2πe shorter inside the curve and 2πe longer outside it (docs/research/05 §7.5). On a hat, a Seam's two sides therefore have Stitch Lines of different lengths even when their edges match: a brim's head opening against the band's bottom edge differs by about 5% for a 3.2 mm offset. The research left open whether such a Seam punches its sides at different Pitches (Pitch·(1 + strain)) or accepts the mismatch, against the glossary's "one Pitch per Item".

Decision: one Pitch per Item stands; no second iron. A Seam's hole count is one number, chosen from its sides' mean Stitch Line length; every side spreads that many holes evenly over its own exact Stitch Line (never the edge length), so a longer side spaces them wider. A Seam gains a `kind`:

- **stacked** (the default, every Seam before this): the layers are punched through together, so each side stays within 3% of the Pitch *and* of each other (`HOLE_SPACING_TOLERANCE`, unchanged).
- **butt**: the edges meet edge to edge over a backing strip and each side is punched on its own at the holes the Pattern marks. Each side must stay within 5% of the Pitch (`SEAM_STRAIN_MAX`, Provisional, from the research's R8 strain limit); the sides may differ from each other by up to about twice that.

A Seam whose strain pushes a side beyond its allowance fails Check 2 and the Design changes (smaller offset, another join), not the iron. Fold-over and sandwich (flanged) Seams fall under the same per-side allowance (ADR 0007).

A Seam joining a wrapped Piece's edge to a Closed Edge (a band's bottom to the head opening, its top to the crown) is a ring on both sides once the band is bent, so its holes are placed as a ring's, not end to end: each side spaces them evenly round its whole Stitch Line (the band's untrimmed, as it closes up), half a space either side of BACK, and the holes that would fall within the band's corner trim of its ends are left out on both sides, the gap its back Seam runs up through. The two sides then pair hole for hole where they meet; spread end to end, the band's open row and the closed row drifted up to a Stitch Line offset apart round the back. On a fold-over Seam, whose holes are stitched through together, Check `assembly` blocks any pair more than HOLE_PAIR_TOLERANCE (0.2 mm, Provisional) apart once assembled.

## Consequences

Card holders are unaffected (all their Seams are stacked). The 5% figure is a Provisional Value until a Mock-up of a butt-jointed band confirms the maker can punch and stitch it.
