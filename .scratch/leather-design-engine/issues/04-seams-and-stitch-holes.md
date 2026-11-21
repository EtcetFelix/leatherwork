# 04: Seams and stitch holes

**What to build:** An agent declares Seams as "this edge of Piece A joins this edge of Piece B" and sets one Pitch for the Item. The engine computes each Stitch Line's offset from the material thickness, places holes so every side of a Seam has the same count, draws them on the Pattern, and reports thread length per Seam in the Build Sheet. A Design never lists hole coordinates.

**Blocked by:** 02 (Piece outlines and labels), 03 (Material, Rules and Build Sheet v1)

**Status:** ready-for-agent

- [ ] Seams reference Piece edges by name; unknown Pieces or edges fail with a clear error
- [ ] One Pitch per Item; a Design that mixes Pitches fails Check 4
- [ ] Holes on every side of a Seam match in count (Check 2), verified by property test over generated Designs
- [ ] Every hole lies on its Stitch Line, 3.2–4.8 mm from the edge or justified by thickness (Check 3)
- [ ] Holes appear on the Pattern on the correct layer
- [ ] Build Sheet gives thread length per Seam using the 4× factor rule, with its source
- [ ] One passing and one failing example Design per Check
