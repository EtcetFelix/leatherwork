---
name: design-leather-item
description: Design an original leather Item (wallet, card holder, pouch, cover…) from a Brief and render its true-scale Pattern, Build Sheet and 3D assembly animation with the leatherwork engine. Use when someone describes a leather item they want designed, asks for a leather pattern, or wants to iterate on a Design in items/.
---

# Design a leather Item

You are the designer; the engine is the craftsman's rulebook. You write a **Design** (YAML); `leatherwork` checks it against leather rules and renders the **Pattern** and **Build Sheet**. Speak the vocabulary in `GLOSSARY.md` throughout. ADR 0001 explains the split: Designs change, the engine doesn't.

Worked examples to copy the shape of: `items/card-holder/` for flat, stacked goods with Pockets; `items/wide-brim-hat/` for shaped goods with a Cutout and a Wrapped Piece (brief, design with header note, outputs, animation, Mock-up notes, review).

## Steps

1. **Pin the Brief.** Read the request. Ask at most three clarifying questions, only about things that change the geometry (what it holds and how many, how it's carried, anything it must do one-handed). Done when you can state the Brief in one sentence a maker would accept. Pick a short slug and write `items/<slug>/brief.md` with the user's request verbatim, the pinned one-sentence Brief, and any assumption you made where nobody could answer.

2. **Ground the numbers.** Read `docs/research/01-leatherwork-domain.md` for every Item (leather weights, stitch offset and Pitch, card sizes, typical outer sizes), plus `docs/research/05-leather-hat-construction.md` for hats and other shaped goods (Pieces, joins, sizing formulas for an oval head opening and a band that wraps). Done when every size and weight you're about to use has a research source or you know it will be a Provisional Value.

3. **Choose the original feature.** Decide one deliberate, non-standard feature with a purpose the maker would feel in use (the card holder's stepped mouth is the bar). Done when you can say in two sentences what it is and why a typical design lacks it.

4. **Write the Design.** `uv run leatherwork schema` is the exact format; follow it, not memory. Write `items/<slug>/design.yaml` with a header comment covering: the original feature and how it differs from typical designs, a layout table (each Piece, size, weight, role), and any geometric reasoning a reviewer needs. Aim for every Seam's Stitch Lines to be whole multiples of the Pitch; `check` reports each side's actual hole spacing, so adjust edge splits and corner radii until every Seam is within its allowance. Flat, stacked Items set `layer_order` (back to front); an Item shaped by a Wrapped Piece leaves it out. Curves: build ovals and bands from arcs with the formulas in research note 05, computing coordinates in a scratch script outside the repo and writing the numbers into the Design. A Wrapped Piece's ends land where the Cutout's outline starts, so start the Cutout at the back of the Item: the Pattern's BACK and FRONT ticks, the Build Sheet and the animation all follow from that point.

5. **Check until green.** Run `uv run leatherwork check items/<slug>/design.yaml`. Every FAIL names the fix; change the Design, never the engine, unless the Design genuinely can't be expressed (then stop and tell the user what vocabulary is missing). Done when every blocking Check passes and the `assembly` Check passes too: on a stacked Item it only warns, but `animate` refuses the Design until what it names (a `layer_order`, a Piece's material) is added.

6. **Render and look.** `uv run leatherwork render items/<slug>/design.yaml -o items/<slug>/out`. Convert the PDFs to PNG outside the repo (`pdftoppm -r 60 -png`) and view every page with the Read tool, then read `out/build-sheet.md` as the maker would. Done when nothing overlaps a cut line, proportions look right, and every Build Sheet step is unambiguous; otherwise return to step 4.

7. **Animate and look.** Preview with `uv run leatherwork animate items/<slug>/design.yaml -o items/<slug>/assembly.mp4 --frame-step 10` (about half a minute for a card holder, a little over a minute for a hat), view `items/<slug>/assembly-frames.png` with the Read tool, then re-run without `--frame-step` for the hand-over MP4 (a few minutes). The strip holds a key frame each for laying out, cutting and punching, then one for every part of each Build Sheet step that adds leather or moves Pieces into place, captioned with that step's number and title, ending on the finished Item and then turned over. Read it against `out/build-sheet.md`: every such step must be there, in order. On a hat look for the band rolled into a ring clear of the brim, the backing strip behind its back Seam (it shows while the band is inside out), the crown top set into the inside-out band and then pushed up through it, the brim laid before the band is stood in it, the wet-forming step's line that the brim is cut and worn flat, and the sweatband seen from below. A wrong-looking assembly is a Design fault: return to step 4. Done when the final full render's strip shows every phase and the finished Item matches the Design, its original feature visible on the face where it sits.

8. **Write the Mock-up notes.** `items/<slug>/mockup.md`: one row for every line marked Provisional under "Rules used" in this Item's freshly rendered Build Sheet (build the list from that file, not from another Item's notes; a rule this Item doesn't exercise gets its row marked "not exercised" with why), plus any research value marked UNVERIFIED you relied on, each with how to measure it and an empty Measured column. Done when the row count matches the Provisional lines.

9. **Review against the checklist.** Score the Item with `docs/item-quality-checklist.md` into `items/<slug>/review.md`; Build Sheet sections that don't apply (Pockets on a hat) count as complete when absent. Done when every criterion scores 4 or more with one line of evidence each; a lower score sends you back to the step it points at.

10. **Hand over.** Tell the user the one-line Brief, the original feature, the outer size, Check results, the path to `items/<slug>/assembly.mp4`, and that the cardstock Mock-up (print, verify the test squares, build, measure) comes before cutting leather.
