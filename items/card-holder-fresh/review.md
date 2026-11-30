# Self-review: push-out card holder

Scored against `docs/item-quality-checklist.md` by the Design's author (not independent).
Result: **pass** (every criterion 4 or more).

Assumptions made without the requester (no one was available to answer): the 4-6 cards split as
4 in the main pocket and 2 in the quick slot; the holder is used one-handed from a jeans-style
front pocket; either hand, so the feature is centred rather than handed.

| # | Criterion | Score | Evidence |
|---|---|---|---|
| 1 | Fit to Brief | 5 | Main pocket 4 cards + quick slot 2 = 6 (Brief: 4-6); exactly one quick-access slot; 100 x 64 mm with 5 mm bottom corners and nothing proud to snag for front-pocket carry; three Pieces, no hardware. |
| 2 | Originality | 4 | Back-face quick slot that encloses its card (about 1 mm proud) and is emptied by a thumb pushing up through a bottom window (header note in `design.yaml`), decoupling retention from access. One non-standard feature; the main pocket is a conventional stepped pocket. |
| 3 | Buildability | 5 | All 24 blocking Checks pass; Tools list is the research minimum kit; one 3 mm iron; the seven Seams form one continuous run of 65 holes; the window is a knife-and-punch cut (two straight cuts and a round end). |
| 4 | Build Sheet completeness and order | 4 | All sections present in canonical order. Step 3 finishes only the two mouths; the thumb window's edges fall to step 8, after assembly, where their inside bevel faces the quick card. Finishing them in step 3 is better, but the Build Sheet cannot say so (engine limit, below). |
| 5 | Proportions and weights | 4 | 100 mm wide sits in the 95-105 mm commercial range; 64 mm tall is 2 mm over a typical 62 mm holder, justified by covering more of the main cards; 3 oz spine / 2 oz faces in the 2-4 oz / 1.5-2.5 oz defaults, which are UNVERIFIED in the research. |
| 6 | Provisional Values flagged | 5 | Build Sheet flags all eleven Provisional Values and both provisional steps; `mockup.md` lists each with a blank Measured column, plus the UNVERIFIED design assumptions and the window's push-out test. |
| 7 | 3D demonstration | 4 | `assembly.mp4` is rendered from the current Design. `assembly-frames.png` shows all eight phases: rear, spine, front in Layer Order, one 65-hole run, 4 + 2 cards. The turned-over key frame shows the thumb window baring the quick card; the original feature sits on the rear face. The thread is drawn on the top face only, and the back view is framed slightly high. |

## Engine limits noticed (not scored)

- No way to mark a non-opening edge (the thumb window) as "finish before gluing", so the Build
  Sheet leaves it to the final edge-finishing step.
- Pocket-fit does not check that a Pocket's listed Seams and opening actually close it: the quick
  slot has a 23.6 mm unstitched gap (the window) and the engine does not see it. Here the gap is
  intended and narrower than the card, but a real gap would pass unnoticed too.

Both limits are since lifted (skill-followups 01 and 02): the window is the quick slot's declared
Gap, an undeclared one fails the pocket-closed Check, and the Build Sheet now finishes
`rear:window` in step 3, before gluing.

## Blind review, 2026-11-30 (third round)

An independent reviewer, shown only the files on disk and not this file, scored criteria 1-7: 4, 4, 4, 4, 5, 5, 4. Total 30/35, pass (every criterion 4 or more). Two earlier strict rounds the same day failed this Item or its sibling; the fixes they prompted are in the branch history.

Still left for the maker to guess, per the reviewer: the same Build Sheet gaps as the shouldered holder, plus where the bottom grooves stop either side of the window; the quick-slot loading frame showed no cards. These went into a final fix round before the PR.
