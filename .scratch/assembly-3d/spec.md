# Spec: 3D assembly demonstration + an original wide-brim hat

Status: ready-for-agent

## Problem Statement

The goal is one call to the design skill that returns a full leather Pattern **and** a 3D demonstration of that Pattern being assembled from its 2D Pieces. Today the skill stops at the 2D Pattern and Build Sheet; the only 3D animation was a one-off script for the first card holder. And the engine can only express flat, stacked goods, so the next Item (an original wide-brim hat, prompted by a commercial hat pattern used only as a reference) can't be designed at all.

## Solution

1. The engine derives a **scene** from any Design: where each Piece lies on the hide, how it is cut and punched, how it moves and bends into its assembled 3D position, the thread path of each stitching run, and any contents (cards). `leatherwork scene` writes it as JSON.
2. `leatherwork animate` renders the scene with Blender headless into an MP4 plus a strip of key frames the agent can look at.
3. The design skill gains an animate-and-look step, so one call yields Pattern, Build Sheet and 3D demonstration.
4. The engine grows the vocabulary a hat needs: Pieces with cutouts (the brim's head opening), edges that span several segments (an oval made of arcs), Pieces that wrap into a band, and Seams joining wrapped and flat Pieces.
5. The skill designs an original wide-brim hat end to end (step 9), then both Items are re-validated (step 8).

## User Stories

1. As a maker, I want to watch my Item go from flat Pattern to finished object, so that I understand how the Pieces go together before I cut leather.
2. As a maker, I want the animation to match the Pattern exactly, so that what I see is what I'll build.
3. As an agent, I want `leatherwork scene` to give me the assembly as data, so that I can check it without rendering.
4. As an agent, I want `leatherwork animate` to write an MP4 and key frames, so that I can look at the result and fix the Design.
5. As a maker of a hat, I want a brim with a head opening, a band that wraps into the crown's side, and a crown top, so that hats can be patterned.
6. As a maker, I want the hat sized from my head circumference, so that it fits.
7. As a skill user, I want one request to produce Pattern, Build Sheet and 3D demonstration, so that I don't run anything by hand.

## Implementation Decisions

- ADR 0003: the scene is computed by the engine from the Design; Blender only renders it. The MP4 lives at `items/<slug>/assembly.mp4`, outside the replay-tested `out/`.
- Scene contents: per Piece its outline (and cutouts), holes, thickness, colour by tannage/weight, its 2D position on the hide (matching the Pattern layout), and its assembled 3D pose (flat at its Layer Order height, or wrapped). Stitch runs as 3D thread polylines through the holes in run order. Contents (ID-1 cards) with their final pose in their Pocket.
- Animation phases (as the first card holder's): Pattern drawn on a hide → knife traces each outline → Pieces lift, hide drops → holes punched → Pieces move/bend into assembly → thread runs → contents slide in → camera settles on the finished Item. Captions name each phase.
- Blender runs headless (`blender -b --python`), EEVEE, from a script shipped with the package; it reads the scene JSON only.
- New Design vocabulary is decided with the hat research (ticket 02) and recorded in GLOSSARY.md; examples: a Piece `cutouts` list with named edges; an `edge` name shared by consecutive segments forms one edge; a Piece `form: wrap` naming the two end edges that meet.
- The hat's head size comes from the Brief as a circumference; the skill computes dimensions; any rule without a source is a Provisional Value.

## Testing Decisions

- Scene: property tests through the CLI (`scene` JSON): Layer Order heights never overlap; every hole lies on its Piece's surface in 3D; a wrapped Piece's end edges meet within tolerance; 2D hide positions match the Pattern SVG.
- Animate: one smoke test renders a tiny frame range and checks the MP4 exists with the expected duration and size, and the key-frame strip exists. Blender is a required tool, like Inkscape was assumed earlier; the test fails with an install hint if it's missing.
- Cutouts / multi-segment edges / wrapped forms: pass/fail Design examples for every new Check, property tests for hole matching along curved multi-segment edges.
- Re-validation: replay tests stay byte-identical for both card holders; the hat gets its own reference outputs.

## Out of Scope

- Physics or cloth simulation; bends are geometric.
- Graded multi-size patterns (one head size per Design).
- An MCP server (after the CLI is stable).
- The marketing site (paused).

## Further Notes

- The commercial hat pattern in the owner's Downloads is licensed to them alone: never copy its geometry, never commit it.
- Reference for the first animation: shared notes `reference-animate.py` and `reference-export.py`.
