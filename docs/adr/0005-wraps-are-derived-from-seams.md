# A wrapped Piece is derived from its Seams, not declared

A hat's band must be bent round in 3D (ticket 05). The spec suggested a Piece field `form: wrap` naming its two end edges. The Seams already say it: a Seam joining two edges of one Piece can only be closed by bending that Piece round, and its other butt Seams say what the band stands in and what closes it. So the Design gains no field:

- A Piece is **wrapped** when a Seam joins two of its own edges; those are its ends. Check `wrap-ends` fails when the two ends differ in length or either strays more than MEET_MM off square to the edge the band stands on (the end edges are the first and last rulings). Check `assembly` builds the scene, so every condition the scene refuses a wrap for blocks `check` too (on a stacked Item, whose Pattern needs nothing from the scene, the same Check only warns).
- It **stands in** the one Cutout one of its edges is butt-joined to (the brim's head opening, a Closed Edge); that Piece lies at z = 0 and the band's bottom edge runs round the Cutout's edge at its mid-thickness, grain side out, its ends meeting at the Cutout's start point.
- A flat Piece butt-joined to another of its edges lies on that edge once bent (the crown top).
- The bent shape is the constant-slope surface over the Cutout's edge: the slope comes from the band alone (its bottom edge turns 2π sin a on the flat Piece), and the bend keeps every length.
- Front and back are derived too, not declared: **BACK** is where the band's ends land (the Cutout's start point; on a hat the band's Seam is the back seam, docs/research/05 §2) and **FRONT** is the ruling half-way round. A Design puts the back of the Item where it starts the Cutout's outline. The Pattern's BACK and FRONT ticks, its ringed start holes (the first pair of holes the scene's thread joins on each Seam) and the Build Sheet's "tick on tick" all come from the one assembly the scene lays out (`leatherwork.scene.orientation`), so they cannot disagree with the animation.

## Consequences

Flat Pieces of a wrapped Item keep the shared Design frame, as stacked ones do, so a crown top drawn centred on the brim's opening lands on the band's top. The scene places only butt Seams round a wrap (stacked, lapped or sandwich joins with a wrap, and butt Seams between flat Pieces, are refused with a SceneError), and Pockets only between stacked layers. Fold-over or lapped back seams (ticket 09) will need the same derivation extended, not a new field.
