# 05: Wrapped Pieces in the scene and animation

**What to build:** A Piece can be declared to wrap (e.g. a crown side band whose two end edges meet), and Pieces can be placed relative to each other in 3D as the research's joins require (band standing on the brim's opening, crown top closing the band). The scene computes the bent 3D shape from the flat outline (cylinder or cone frustum from the band's arcs), and the animation bends it from flat to formed.

**Blocked by:** 03 (leatherwork animate), 04 (Engine vocabulary for hats)

**Status:** ready-for-agent

- [ ] Scene property test: a wrapped Piece's end edges meet within tolerance; its edge lengths are preserved by the bend
- [ ] Animation shows flat → bent → joined
- [ ] A Check fails a wrap whose end edges can't meet (different lengths)
