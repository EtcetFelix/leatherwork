# 06: Printable tiled PDFs

**What to build:** `render` also produces A4 and Letter PDFs of the Pattern at 1:1, tiled across sheets with alignment marks, with a 25.00 mm test square on every sheet, so a maker can print at home and check scale before cutting.

**Blocked by:** 01 (Skeleton and first end-to-end render)

**Status:** ready-for-agent

- [ ] SVG converts to PDF at exactly 1:1
- [ ] Pattern tiles onto A4 and onto Letter; sheets carry alignment marks where a Piece spans sheets
- [ ] Every sheet has a 25.00 mm test square (Check 7 verifies its size in the output)
- [ ] Check 6: every Piece fits on one Mock-up sheet, or the Pattern is tiled with alignment marks
- [ ] Page sizes and counts are asserted in tests
- [ ] Output remains deterministic
