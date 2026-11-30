# Self-review: ear-shade wide-brim hat

Scored against `docs/item-quality-checklist.md` by the Design's author (not independent).
Result: **pass** (every criterion 4 or more), with Build Sheet gaps that are engine limits, listed
below.

Assumptions made without the requester (see `brief.md`): regular oval head; opening sized for a
1.2 mm sweatband with no further ease; "outdoors" read as hiking with a pack in side-on sun.

| # | Criterion | Score | Evidence |
|---|---|---|---|
| 1 | Fit to Brief | 4 | Opening 581.9 mm = 570 mm head + sweatband allowance (US 7 1/8); brim 72-100 mm, wide at the sides; firm 5 oz brim and pack-clearing back for outdoor use. Head length/width assumed, and front/back 72 mm sits just under the UNVERIFIED 76 mm "wide" cut-off. |
| 2 | Originality | 5 | Rim oval laid crosswise (367 x 346 mm) round a lengthwise head oval: 100 mm over the ears, 72 mm front and back, purpose stated in the header; generated from research 05 §7 formulas, no pattern opened. It also self-orients: the brim can only go on one way round. |
| 3 | Buildability | 4 | All 16 blocking Checks pass; one 3.85 mm iron; three butt Seams reachable flat or from inside. Skiving the brim edge (R13) needs a skiver, which is in the minimum kit (research 01 §5) but beyond a first-timer. |
| 4 | Build Sheet completeness and order | 4 | Materials, Stitching, Tools, Steps, Rules used present (no Pockets: none). Hat steps (skive, sew inside out and turn, wet-form, sweatband) are missing and glue-before-punch contradicts R16; covered in header and mock-up notes. |
| 5 | Proportions and weights | 5 | Crown 110 mm (95-127), brim 72-100 mm (64-100), band and crown 3.5 oz (3-4 oz), brim single 5 oz wet-formed ([H5]); all research 05 §4-§5 values. |
| 6 | Provisional Values flagged | 5 | Build Sheet flags 12 Provisional Values plus the provisional print step; `mockup.md` has 13 matching rows plus 9 UNVERIFIED/secondhand assumptions, each with a measurement. |
| 7 | 3D demonstration | 4 | `assembly.mp4` rendered full from this Design; `assembly-frames.png` shows all 7 phases (lay out, cut, punch, bend band, baseball stitch, finished, turned over). Oblique camera makes the 28 mm side/front difference read only moderately; clearest in the turned-over frame. |

## Engine limits noticed (not scored)

- Animate crashed (`WrapError: a ruling from its bottom edge never reaches its far edge`) on a
  correct band whose coordinates were rounded to 3 decimals: the end ruling runs exactly along
  the end edge and hits the top corner by floating-point luck. Writing 6 decimals happened to
  pass. `check` and `render` don't catch it.
- Build Sheet has no hat steps (skive, inside out and turn, wet-form, sweatband); glues all butt
  Seams before punching; reports one 311-hole run where the animation shows three runs.
- No Design field for head size or sweatband allowance, so the 581.9 mm opening is checked by hand.
- Tiled Pieces print blank sheets when a Piece's bounding box is mostly empty (the unrotated band
  used 8 sheets, 2 blank); drawing the band chord-level cut it to 4.

## Blind review, 2026-11-22

An independent reviewer, shown only the files on disk and not this self-review, scored criteria 1-7: 5, 5, 4, 4, 4, 4, 4. Total 30/35, pass (every criterion 4 or more). Both hats from the same request tied at 30.

Still left for the maker to guess, per the reviewer: how the punched holes are transferred from the paper Pattern, the backing strip's thickness and how a straight strip follows the oval brim join, and three techniques (soaking only the brim once stitched, tying off baseball-stitch runs, holding the unglued crown join while stitching).

## Blind review, 2026-11-30 (third round)

An independent reviewer, shown only the files on disk and not this file, scored criteria 1-7: 4, 5, 4, 4, 5, 5, 4. Total 31/35, pass (every criterion 4 or more). Two earlier strict rounds the same day failed this Item or its sibling; the fixes they prompted are in the branch history.

Still left for the maker to guess, per the reviewer: the same as the neck-shade hat; the top view labelled only the 72 mm front and back, not the 100 mm sides. These went into a final fix round before the PR.
