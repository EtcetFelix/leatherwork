# 02: Piece outlines and labels

**What to build:** An agent can shape Pieces from straight lines, arcs and per-corner radii, so original outlines are expressible. Every Piece in the rendered Pattern carries a label with its name, cut quantity and grain direction on the GUIDE layer.

**Blocked by:** 01 (Skeleton and first end-to-end render)

**Status:** ready-for-agent

- [ ] Designs can define Piece outlines from lines and arcs, and set a radius per corner
- [ ] No free Bézier curves are accepted; the schema error says so
- [ ] Rendered outlines stay closed and match the Design's dimensions when parsed back (property test over generated outlines)
- [ ] Each Piece shows name, quantity and grain arrow on the GUIDE layer, not on CUT
- [ ] Output remains deterministic
