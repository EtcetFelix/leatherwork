# Leatherwork

An agent designs original leather goods and turns each design into a true-scale pattern and build instructions a maker can follow.

## Language

**Item**:
The finished leather object a maker ends up holding, such as a card holder.
_Avoid_: Product, project, piece (when meaning the whole object)

**Design**:
The agent-authored description of one Item: its Pieces, Seams, material and intent. Every Design is original, not traced from an existing pattern.
_Avoid_: Spec, template, pattern

**Pattern**:
The set of Pieces drawn at true scale, ready to print or cut. Never the Design itself.
_Avoid_: Template, layout, design

**Piece**:
One shape cut from leather.
_Avoid_: Panel, part, component

**Cutout**:
A closed hole cut out of a Piece, such as a brim's head opening. Its edges are named like the outline's.
_Avoid_: Hole (reserved for stitch holes), window, aperture

**Edge**:
A named run of a Piece's outline or Cutout: one segment, or consecutive segments that meet smoothly (an oval of arcs).
_Avoid_: Side (the side of a Seam is the edge it stitches), segment (an edge may span several)

**Closed Edge**:
An Edge that runs all the way round its outline or Cutout, so it has no ends.
_Avoid_: Loop, ring

**Wrapped Piece**:
A Piece bent round until a Seam joins two of its own edges, its ends, closing it into a band (a hat's crown side band). It stands in the Cutout one of its other edges is butt-joined to, and a Piece joined to its far edge closes it.
_Avoid_: Wrap form, rolled piece, tube

**Head Opening**:
The Cutout a Wrapped Piece stands in on an Item worn on the head, sized for the head the Design states: its perimeter is the head's circumference plus 2π times the distance from the head out to the middle of the Wrapped Piece's thickness.
_Avoid_: Head hole (a Hole is a stitch hole), crown opening, head size (the head's, not the opening's)

**Regular Oval**:
The head shape a Design gets when it states no head length and width: the ellipse of the head's circumference that is 35 mm longer than wide. A Head Opening is drawn as four arcs as long, wide and round as that oval moved out to the Wrapped Piece.
_Avoid_: Default oval, standard head

**Seam**:
Two or more Piece edges joined by stitching.
_Avoid_: Join, stitch line (a Seam has a stitch line; it is not one)

**Stacked Seam**:
A Seam whose edges lie on top of each other and are punched through together.
_Avoid_: Lap seam (a Lap Seam overlaps its edges rather than lining them up)

**Lap Seam**:
A Seam whose first edge laps over its second, the two Stitch Lines lying on each other and punched through together; each side's Allowance runs on past the other's Stitch Line.
_Avoid_: Overlap seam

**Fold-over Seam**:
A Seam whose first edge's Allowance is turned at its Stitch Line onto the second Piece, the second Piece's Stitch Line on the fold (a crown top laid on a band's folded-in rim, its edge standing the offset outside the band). Each side is punched flat on its own.
_Avoid_: Turned seam, rolled seam

**Sandwich Seam**:
A Seam whose first edge is a flange turned out between the layers its other edges name (a band between two brim layers). Two layers cut alike and glued flesh to flesh are two Pieces with a Stacked Seam on their rims, not one doubled Piece.
_Avoid_: Doubled Piece, layer pair, flanged seam

**Allowance**:
The leather between a side's Stitch Line and its edge on a lap, fold-over or sandwich Seam, which is lapped or turned. Its strain is how much longer or shorter the edge is than the Stitch Line's inset, over the edge (2πe/P round a Closed Edge).
_Avoid_: Seam allowance (a fabric term for any margin), margin

**Butt Seam**:
A Seam whose sides are each punched on their own, the stitches crossing where they meet: edge to edge (a band's back seam, over a backing strip), or a Tee Seam.
_Avoid_: Edge-to-edge seam, baseball seam (baseball is the stitch, not the Seam)

**Tee Seam**:
A Butt Seam by which a Wrapped Piece stands in a Cutout (a band in a brim's head opening): the Cutout's cut edge meets the Wrapped Piece's grain face at a right angle, not its edge, and each stitch circles the corner between them. Derived from where the Pieces lie, not declared: the Design writes it `kind: butt` (ADR 0008).
_Avoid_: T-join, butt join (when meaning this one)

**Strain**:
How far one side of a Seam spaces its holes off the Pitch because its Stitch Line is longer or shorter than the other side's, as on curves (2πe round a closed curve).
_Avoid_: Ease (leather has none), stretch

**Brief**:
The free-text request an Item is designed from, such as "minimalist card holder for 4–6 cards".
_Avoid_: Prompt, requirements

**Stitch Line**:
The path a Seam's stitches follow, set in from the edge of each Piece.
_Avoid_: Seam (the Seam is the join; the Stitch Line is where the stitches go)

**Pitch**:
The distance between neighbouring stitch holes, fixed by the stitching iron. One Pitch per Item.
_Avoid_: Stitch length, spacing, SPI (SPI is a derived unit, not the term)

**Pocket**:
Space between Pieces, closed by Seams and entered through one open edge, sized for what it holds.
_Avoid_: Slot, sleeve (a quick-access slot is a Pocket)

**Gap**:
An unstitched edge between a Pocket's Seams, left open on purpose besides its opening, such as a thumb window. A Design declares it; any other unstitched stretch fails a Check.
_Avoid_: Window, notch (shapes a Gap may take), Cutout (a closed hole inside a Piece)

**Layer Order**:
The order an Item's Pieces lie in, from the back layer to the front one.

**Reveal**:
How far a Pocket's contents stand out of its opening, left bare so they can be gripped.
_Avoid_: Proud, overhang

**Clearance**:
The extra room a pocket has beyond what it holds, so contents slide in and out.
_Avoid_: Tolerance, slack, ease

**Check**:
A rule a Pattern is tested against. A blocking Check stops the Pattern from being produced; a warning only reports.
_Avoid_: Validation, lint

**Provisional Value**:
A rule number not yet confirmed by a physical mock-up, flagged as such wherever it is used.
_Avoid_: Default, assumption

**Mock-up**:
A paper or cardstock build of a Pattern, used to confirm fit before cutting leather.
_Avoid_: Prototype (reserved for throwaway code), test build

**Mock-up Checklist**:
The list, rendered with the Build Sheet, of every Provisional Value and unsourced step or method a Design relies on, each with how to confirm it on a Mock-up or first build.
_Avoid_: Mock-up notes (the maker's own record of what a Mock-up found)

**Backing Strip**:
A strip of suede glued behind a Butt Seam's join and stitched through with it; behind a curved join it goes on in short lengths laid end to end.
_Avoid_: Liner, tape, reinforcement

**Sweatband**:
The leather strip sewn inside a hat's Wrapped Piece at the head opening, the face the head meets. It is a supply, not a Piece, and its leather is the Design's to state. It is sewn by a row of holes of its own on the Wrapped Piece, above the backing strip, so no hole carries two stitching runs.
_Avoid_: Liner, headband, hat band (the decorative band outside the crown)

**Finish**:
What goes on an Item's leather once it is assembled (oil, a topcoat), as the Design states it; a Design stating none leaves the leather natural, and the Build Sheet says so.
_Avoid_: Edge finish (burnishing or painting an edge), coating

**Build Sheet**:
The materials, tools and ordered steps for making an Item from its Pattern.
_Avoid_: Instructions, recipe, BOM
