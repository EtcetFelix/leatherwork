# A doubled Piece is two Pieces; a sandwich Seam names its flange first

A double brim is one shape cut twice and glued flesh to flesh, and a sandwich join stitches a third Piece's flange between the two layers (docs/research/05 §2, method A). The research's vocabulary list suggested a **Doubled Piece** (a Piece with `layers: 2`) for it. Ticket 10 asked whether that is new vocabulary or just two Pieces with a Stacked Seam on the rim.

Decision: it is two Pieces. A Design that doubles a brim lists `brim` and `brim-under` with the same outline, a stacked Seam on their rims, and one **sandwich** Seam whose first edge is the flange (the band's bottom) and whose other edges are the layers it lies between. Every existing rule already holds the pair: each layer is cut, counted and drawn as a Piece; the stacked rim Seam's Check 2 holds their rims alike; the sandwich Seam's Stitch Lines give each layer its holes. Nothing in the engine has to know the two are copies.

The Seam kinds that turn or lap an edge (ADR 0004 left them for later) each name their sides in the same order, so no new field marks which side does what:

- **lap**: two edges; the first laps over the second, the two Stitch Lines lying on each other. Punched through together, so the sides keep the stacked 3% spacing. Each side carries an Allowance as wide as the offset beyond the Stitch Line, so the overlap is twice the offset.
- **fold-over**: two edges; the first edge's Allowance is turned at its Stitch Line onto the second Piece (sewn inside out). Each side is punched flat on its own, so each keeps within SEAM_STRAIN_MAX of the Pitch.
- **sandwich**: three or more edges; the first is the flange, turned where it leaves the layers' edges (twice the offset in from its own edge) and stitched between the rest. Punched on its own per side, like fold-over.

Every side's **Allowance strain** is how much shorter or longer its edge is than the inset line at its Stitch Line, over the edge's length: exactly 2πe/P on a Closed Edge of perimeter P, 0 on a straight one. A Seam of these kinds reports its largest side's strain in Check `seam-allowance`, blocking past SEAM_STRAIN_MAX (5%, Provisional): the turned or lapped leather has to take that up.

## Considered Options

- **A `layers` field on the Piece**: one Piece cut twice. Saves a line of YAML but every Check, the Pattern, the holes and the scene would need to learn that one Piece is two stacked layers, and the sandwich Seam would need a way to name each layer.
- **A `flange` field on the Seam**: names the turned side explicitly; edge order says the same with nothing to keep in step.

## Consequences

The scene does not lay lap, fold-over or sandwich Seams yet; it refuses them with a SceneError naming the kind, so the Check that builds the scene blocks such an Item before `scene` or `animate` is run. Neither hat item uses the new kinds.
