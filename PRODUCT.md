# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Marketing site: Astro, in `site/`, hosted on Vercel. The product itself is a Python CLI (`leatherwork`) plus a Claude Code skill (`design-leather-item`).

## Users

Hobby leatherworkers who own a basic hand-tool kit and want original, buildable designs instead of buying or tracing someone else's pattern. Many are new to Claude Code and the terminal; the site has to get them from zero to a printed pattern.

## Product Purpose

Leatherwork lets someone describe a leather item in plain words and get back an original design as a true-scale Pattern (SVG, plus A4 and Letter PDFs) and a Build Sheet they can make it from. Success is a maker printing the Pattern at 100%, confirming the test squares, building a cardstock Mock-up, and then cutting leather with confidence.

## Positioning

Claude does the designing; an engine checks the design against leather rules before anything is drawn. Every stitch hole lands on the stitching iron's Pitch and matches across layers, every Pocket is measured inside its Stitch Lines, and the print scale is measured from the PDF itself. Every number either cites a source or is flagged as a Provisional Value. Commercial pattern packs are PDFs of someone else's design with no checks.

## Operating Context

- Maker's workflow: describe the Item to Claude in the repo → answer at most three questions → open `items/<slug>/` → print at 100% and measure the 25 mm and 1 in squares → cardstock Mock-up, recording measurements in `mockup.md` → cut, punch and stitch from the Build Sheet.
- Without Claude: `uv run leatherwork check | render | animate | schema` (`--help` lists every command).
- Tools assumed: knife, stitching iron, needles and thread, edge tools; laser and drag-knife cutters can use the layered SVG.

## Capabilities and Constraints

- Outputs per Item: `pattern.svg` (CUT/SCORE/ENGRAVE/GUIDE layers, mm), `pattern-a4.pdf` and `pattern-letter.pdf` (assembly diagram page, then 1:1 sheets with 25 mm and 1 in test squares), `build-sheet.md` (materials in cm² and ft², thread per stitching run, hole size, tools, ordered steps, difficulty and time), `mockup-checklist.md` (every Provisional Value and unsourced step, with how to measure it), `mockup.md`, and `assembly.mp4`, a 3D animation of the assembly rendered from the Design (needs Blender and ffmpeg).
- Blocking Checks: closed outlines, matching holes across a Seam, stitch line offset 3.2–4.8 mm, one Pitch within 3% (5% on a butt Seam), Pocket fit, a Pocket's Seams close it apart from declared Gaps, a Wrapped Piece's ends meet and it assembles in 3D, Pieces whole or tiled on a sheet, test squares. The site's chart of them is generated (`site/scripts/site_facts.py`); never hand-count them.
- Shapes are lines, arcs and rounded corners, with Cutouts; an Item is flat and layered, or shaped by a Wrapped Piece (a hat's band). No graded sizes.
- Leather weights, clearances, cutting waste, thread tails and all time rates are Provisional Values until a Mock-up or real build confirms them.
- Use the GLOSSARY.md vocabulary: Item, Design, Pattern, Piece, Seam, Stitch Line, Pitch, Pocket, Clearance, Check, Provisional Value, Mock-up, Mock-up Checklist, Build Sheet, Layer Order, Reveal, Gap.

## Brand Commitments

Name: **Leatherwork**. Code lives at https://github.com/EtcetFelix/leatherwork.

## Evidence on Hand

- Two Items from the same Brief ("Minimalist card holder, 4–6 cards, carried in a front trouser pocket, one quick-access slot."): `items/card-holder/` (shouldered card holder, stepped mouth) and `items/card-holder-fresh/` (push-out card holder, rear thumb window). A blind review scored them 28/30 and 27/30.
- Two original wide-brim hats from one Brief ("An original wide-brim leather hat for my 57 cm head. Something I'd actually wear outdoors."): `items/wide-brim-hat/` (neck-shade) and `items/wide-brim-hat-fresh/`, each with its `review.md`.
- Real outputs for all four in `items/*/out/`, and an assembly animation `items/*/assembly.mp4` for each.
- Nothing has been built in cardstock or leather yet. No users, testimonials, reviews, pricing or download counts exist; never invent them.
- A commercial hat pattern was used only as a private benchmark (licensed to the owner alone); never show or reproduce it.

## Product Principles

- Original or nothing: every Design is new, never traced.
- The engine is the rulebook; Designs change, the engine's rules don't bend for one Item.
- Show the measurement, not the promise: real files, real numbers, flagged when provisional.
- Paper before leather: the Mock-up always comes before the first cut.
