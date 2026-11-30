# A Tee Seam is a butt Seam whose meeting is derived; a hole carries one stitch

A blind review of both hats found the Build Sheet calling the band-to-brim join "butt" while describing a band that stands in the brim's head opening: the brim's cut edge meets the band's grain face, a T, not two edges meeting end to end. The same review found the sweatband sewn through the brim Seam's holes, so each of those holes carried two baseball stitches, four thread passes, in a hole cut for one stitch.

Decision: the Design's Seam `kind` says how the sides are punched and stitched. A butt Seam's sides are punched on their own and stitched across where they meet, and that is as true of the T as of the band's back seam. Where the meeting lies already follows from the Seams (ADR 0005: a wrapped Piece stands in the Cutout it is butt-joined to), so the engine derives it: a butt Seam joining a Wrapped Piece to a Cutout's Closed Edge is a **Tee Seam**, and the Build Sheet says so, with what touches what, where the cement goes and how each stitch circles the corner.

A hole is cut for one stitch: HOLE_PER_THREAD sizes it for one thread, and a stitch passes two needles through it (THREAD_PASSES_PER_HOLE, research 01 [S5]). Check `thread-passes` blocks a hole that two stitching runs share. So:

- The sweatband is sewn by a row of its own on the Wrapped Piece, one Stitch Line offset above the backing strip's upright half (research 05 R15, R16 say only that it is sewn in last at the brim junction; the row's height is derived from the strip and the offset). The row is drawn on the Pattern, punched flat with the rest and counted, and has its own thread run.
- Where a Seam sewn as a run of its own would end on another run's corner hole on every side (the band's back seam at the crown and brim Seams), it stops a stitch short there. A Seam round a Closed Edge keeps its holes, since the loop fixes its count.

## Considered Options

- **A `tee` Seam kind**: names the geometry in the Design, but it is a second statement of what ADR 0005 already derives, free to disagree with where the Pieces lie; and the scene would need it taught before any hat could animate.
- **Size the shared holes for what they carry**: keeps the Pattern's holes but needs a second, larger punch at holes 3.2 mm from an edge, where research 01 §3 step 7 warns the last hole must not be too close to the edge.

## Consequences

A hat's Pattern gains the sweatband's row and its back seam loses its four corner holes; the scene draws the row's holes (they are the band's holes) but not yet the sweatband's thread through them.
