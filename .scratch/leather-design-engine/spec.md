# Spec: Leather design engine + first Item (card holder)

Status: ready-for-agent

## Problem Statement

Someone who wants an original leather Item has no agent-usable way to get from a Brief to something a maker can actually build. Leather pattern apps exist, but they are GUI tools for humans; nothing lets an agent author a Design and get back a true-scale Pattern and a Build Sheet that obey leather rules (stitch line offsets, matching hole counts across a Seam, pocket Clearance tied to material thickness). Without that, every agent-produced "pattern" is a drawing nobody can trust to cut from, and there is nothing stable to package as a skill or MCP later.

## Solution

A Python engine with a CLI. The agent writes a Design as a YAML file; the engine validates it, runs the Checks, and renders the Pattern (true-scale SVG in mm plus A4 and Letter tiled PDFs, each sheet carrying a 25.00 mm test square) and a Build Sheet (materials, thread length, tools, ordered steps, every Provisional Value flagged). The first Design is an original minimalist card holder, built from the Brief below; its Design and rendered outputs are committed as the reference that later skill/MCP packaging is validated against.

Brief: *"Minimalist card holder, 4–6 cards, carried in a front trouser pocket, one quick-access slot."*

## User Stories

1. As an agent, I want to describe an Item as a YAML Design, so that I can author it without writing geometry code.
2. As an agent, I want the Design format published as a JSON Schema, so that I can write a valid Design on the first try.
3. As an agent, I want schema errors that name the exact field and the reason, so that I can fix a Design in one step.
4. As an agent, I want comments allowed in the Design, so that I can record design intent next to the values.
5. As an agent, I want to define a Piece from straight lines, arcs and per-corner radii, so that I can express original outlines without free-form curves.
6. As an agent, I want to set material (tannage, weight in oz, temper) per Item with per-Piece overrides, so that a firm outer and thin pocket leather can coexist.
7. As an agent, I want the engine to convert weight in oz to thickness in mm, so that I never do that arithmetic myself.
8. As an agent, I want to declare a Seam as "this edge of Piece A joins this edge of Piece B", so that I never place stitch holes by hand.
9. As an agent, I want to set the Pitch once per Item, so that the whole Item is punched with one stitching iron.
10. As an agent, I want the engine to compute the Stitch Line offset from the edge, so that it lands within the accepted range for the material thickness.
11. As an agent, I want the engine to place holes so both sides of every Seam have the same count, so that the stitching closes cleanly.
12. As an agent, I want to declare what a pocket must hold (e.g. N cards of the standard bank card size), so that the engine can check fit.
13. As an agent, I want pocket Clearance to come from a named rule with a Provisional Value, so that I don't invent numbers.
14. As an agent, I want a `check` command that reports every blocking Check and every warning, so that I can iterate before rendering.
15. As an agent, I want `render` to refuse to produce a Pattern when any blocking Check fails, so that I can't hand over an unbuildable Pattern.
16. As an agent, I want Check results in a machine-readable form as well as human-readable text, so that I can act on them programmatically.
17. As a maker, I want a master SVG in millimetres at true scale, so that I can cut by hand or import into any cutter software.
18. As a maker, I want the SVG's layers named CUT, SCORE, ENGRAVE and GUIDE, so that laser software can map them to operations later.
19. As a maker, I want A4 and Letter PDFs tiled with alignment marks, so that I can print a Pattern on my home printer.
20. As a maker, I want a 25.00 mm test square on every sheet, so that I can confirm the print scale before cutting.
21. As a maker, I want every Piece labelled with its name, quantity and grain direction, so that I cut the right shape the right way.
22. As a maker, I want stitch holes marked on the Pattern, so that I can align my stitching iron.
23. As a maker, I want a Build Sheet listing leather by type, weight and approximate area, so that I can buy materials.
24. As a maker, I want the Build Sheet to give thread length per Seam, so that I cut enough thread without waste.
25. As a maker, I want the Build Sheet to list the minimum tool kit, so that I know what I need before starting.
26. As a maker, I want construction steps in the right order (cut, bevel, glue, mark, punch, stitch, edge finish), so that I don't do something irreversible too early.
27. As a maker, I want every Provisional Value flagged in the Build Sheet, so that I know which numbers to verify on a Mock-up.
28. As a maker, I want to record Mock-up measurements next to the Item, so that Provisional Values can be confirmed or corrected with provenance.
29. As a project member, I want the card holder's Brief, Design and rendered outputs committed together, so that they form a reference for later validation.
30. As a project member, I want rendering the same Design twice to produce byte-identical outputs, so that a replay test can prove the packaged engine is faithful.
31. As a project member, I want the Design to include a short note on what makes it original, so that originality can be judged.
32. As a project member, I want a written quality checklist (fit to Brief, originality, buildability, Build Sheet completeness and order, proportions and weights, Provisional Values flagged), so that a reviewer can score any Item consistently.
33. As a project member, I want one command that runs lint, typecheck and tests, so that every change is verified the same way.
34. As a project member, I want that command wired into a pre-commit hook, so that unverified changes don't land.
35. As a future skill author, I want the CLI surface to be small and stable, so that the skill (and later an MCP) can wrap it thinly.

## Implementation Decisions

- **Architecture (ADR 0001):** the agent writes Designs; one shared engine renders and checks them. A new Item type needs a new Design, not new engine code. If a Design can't be expressed, the engine's vocabulary grows deliberately.
- **Test seam: the CLI / its public entry points.** One seam: given a Design file, `check` returns a Check report and `render` writes the output directory. All behaviour is tested through this seam, asserting on the outputs (parsed SVG geometry, PDF page count/size, Build Sheet content, Check report). Internal modules are not tested directly.
- **Modules:**
  - *Design model*: Pydantic models for Item, material, Piece, Seam, pocket contents; loads YAML; emits the JSON Schema.
  - *Geometry*: builds Piece outlines from lines, arcs and corner radii (shapely); computes Stitch Lines and hole positions along Seam edges.
  - *Rules*: named leather rules with their values and provenance (verified vs Provisional Value), e.g. oz→mm, Stitch Line offset range, pocket Clearance, thread length factor.
  - *Checks*: the seven blocking Checks plus warnings, each producing a structured result.
  - *Renderers*: SVG (drawsvg, mm units, CUT/SCORE/ENGRAVE/GUIDE layers), PDF (SVG→PDF at 1:1 via Inkscape CLI, tiled to A4 and Letter, test square and alignment marks on every sheet), Build Sheet (Markdown).
  - *CLI*: `leatherwork check <design.yaml>`, `leatherwork render <design.yaml> -o <dir>`, `leatherwork schema`.
- **Design format:** YAML validated by the Pydantic-derived JSON Schema. Units are millimetres, except leather weight which is given in oz and converted.
- **Geometry vocabulary:** straight lines, arcs, per-corner radii. No free Bézier curves.
- **Stitch holes are always derived** from Seam definitions and the Item's single Pitch; a Design never lists hole coordinates.
- **Blocking Checks:**
  1. Every cut outline is closed.
  2. Hole counts match on every edge of a Seam.
  3. Stitch Line offset is within 3.2–4.8 mm of the edge, or justified by thickness.
  4. One Pitch per Item (enforced by the Design schema: the Pitch is set once, under `stitching`, and Seams cannot override it).
  5. Each pocket fits its declared contents plus Clearance.
  6. Every Piece fits on one cardstock Mock-up sheet, or the Pattern is tiled with alignment marks.
  7. The printed test square is exactly 25.00 mm.
  Anything else (e.g. nesting efficiency on a hide) is a warning.
- **Provisional Values** (starting points): pocket Clearance +3 mm width / +2 mm depth; fold allowance and leather weights for wallet-class goods per the research's UNVERIFIED notes. Each is flagged in the Build Sheet until a Mock-up confirms it.
- **Reference data:** bank card ID-1 size 85.60 × 53.98 mm; 1 oz ≈ 0.4 mm (nominal); Stitch Line offset range from Weaver; thread length factor 4× Seam length (Weaver). Sources in the research docs.
- **Determinism:** rendering is deterministic (stable element order, fixed float formatting, no timestamps or random IDs), so outputs are byte-identical across runs.
- **Item folder:** each Item lives in its own folder holding the Brief, the Design, the committed rendered outputs, and Mock-up notes.
- **Toolchain:** Python managed by uv; ruff; pyright strict; pytest + hypothesis; one `make check`; pre-commit hook runs it.

## Testing Decisions

- Good tests exercise the CLI seam with a Design and assert on observable outputs; they never reach into internal modules or assert on intermediate structures.
- Property-based tests (hypothesis) over generated valid Designs: holes on both sides of every Seam match; every hole lies on its Stitch Line within the offset range; outlines stay closed; render is deterministic.
- Example tests for each blocking Check: one Design that passes and one minimal Design that trips exactly that Check, asserting the Check report names it.
- Schema tests: invalid Designs produce errors that name the field.
- Golden-file (replay) test: the card holder Design renders byte-identical to its committed outputs.
- Output tests: SVG parsed back yields the expected Piece dimensions in mm; each PDF sheet is A4/Letter and contains the 25.00 mm test square; Build Sheet contains each required section and flags every Provisional Value used.
- Prior art: none in the repo (greenfield).
- The fresh-run quality evaluation (packaged skill vs this reference, scored by a reviewer subagent against the checklist) belongs to the packaging step, not this spec.

## Out of Scope

- Packaging as a Claude skill or MCP server (next step, after this reference exists).
- Laser-specific output tuning and DXF export (SVG layer names are kept laser-friendly so this is cheap later).
- Blender 3D mockup (stretch goal).
- Free Bézier curves, gussets, and Item types beyond what the card holder needs, unless the Design needs them.
- Nesting Pieces on a hide.
- The second Item (step 9's bifold).

## Further Notes

- Research inputs: `docs/research/01-leatherwork-domain.md`, `02-software-and-workflows.md`, `03-existing-tools-mcps-skills.md`.
- Tan Lines (GPL) is a format reference only; no code is copied.
- The Brief is a placeholder until/unless the collaborator agrees a shared Brief for the branch comparison.
- Physical validation: digital Checks plus a cardstock Mock-up now; a real leather build later if someone has the tools.
