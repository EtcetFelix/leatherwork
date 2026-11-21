# 04 — Benchmark: our card holder pack vs a commercial pattern pack

Date: 2026-11-21. Reference: a paid commercial wide-brim hat pattern (Tony See Patterns, 2026, A4, 58 pages), licensed to the repo owner only. It is **not** in this repo and nothing was traced from it; this note records only what a commercial pack *contains*, to compare against `items/card-holder/out/`.

## What the commercial pack contains

| Feature | Commercial pack | Our card holder pack |
|---|---|---|
| Scale check | One dedicated test page: 5 cm and 2 in squares, plus full-width rulers in cm and inches | 25.00 mm square on every sheet, verified by Check 7 from the PDF geometry |
| Overview | Per-size assembly diagram: every piece at reduced scale, showing how tiles join | None |
| Large pieces | Split across sheets with piece IDs (A1–A4…), dashed paste lines and scissor marks | Pieces placed whole on a sheet; tiling with blue alignment crosses only when a Piece can't fit |
| Sizes | Five graded sizes, each its own set of pages | One size; the Design has no grading |
| Stitch holes | Pre-marked on the pattern | Pre-marked, exact count per Seam, at the iron's Pitch |
| Materials | Leather type, weight and area (square feet); thread diameter; hole-punch diameter; extras (brim wire) | Leather by tannage, weight and temper, area in cm² with waste; thread and needle sized by stack |
| Tools | Short list | Derived from the steps actually needed |
| Instructions | Assembly diagram plus video links; difficulty level and completion time on the cover | Ordered steps derived from the Design, each citing a source or flagged Provisional |
| Support / licence | Video, community group, licence terms (sell up to 10 items) | None |
| Branding | Watermark on every pattern page | None |
| Machine use | PDF only | Master SVG in mm with CUT/SCORE/ENGRAVE/GUIDE layers, A4 and Letter PDFs |

## Where we're ahead

- **Checks a buyer can't get from a PDF:** hole counts match across Seams, stitch offset vs thickness, pocket fit, scale verified from geometry.
- **Provenance:** every number cites a source or says it's Provisional.
- **Laser/cutter-ready SVG** alongside the print PDFs; both A4 and Letter.

## Gaps worth closing (candidates, not decided)

1. **Imperial scale check** — add a 1 in square next to the 25 mm one; Letter users think in inches.
2. **Assembly diagram** — a reduced-scale overview of all Pieces and how they stack, as page 1 of each PDF.
3. **Punch/hole diameter** in the Build Sheet tools (the pack names it; we name the iron but not hole size).
4. **Leather area in ft²** as well as cm² — leather is sold by the square foot in the US.
5. **Difficulty and time estimate** on the Build Sheet.
6. **Sizing/grading** — irrelevant for a card holder, essential for hats, belts and anything worn.

The tiled-piece IDs and paste lines matter only once Pieces exceed a sheet; our Check 6 already prefers whole Pieces.
