# 03 — Existing tools, MCP servers, skills (prior-art scan)

Date: 2026-11-20. Star counts / last-push dates pulled from the GitHub API on that date [S1]. "Unverified" = seen only in a search snippet or listing, repo/docs not opened.

## TL;DR

- **No MCP server or agent skill for leathercraft exists** in the official MCP registry, mcp.so, Glama, PulseMCP or GitHub search [S2][S3][S4][S5][S1]. Smithery search could not be checked (its search page and API returned errors) — unverified.
- **Leather-specific pattern apps exist and are all GUI-first** (LeatherCAD, Leather Pattern Studio, Pathstitch, Leathercraft CAD). One, **Tan Lines**, is a text-first YAML format → 1:1 SVG/PDF + 3D preview and explicitly says "point an agent at this file" — closest prior art to our idea, but 0 stars, two months old [L5].
- **Garment side is far ahead**: FreeSewing (JS parametric library) has an unofficial MCP; CLO3D / Marvelous Designer have MCPs; GarmentCode + Design2GarmentCode (CVPR 2025) already do LLM → parametric pattern program [G1–G6].
- **Generic plumbing is solved**: SVG (drawsvg), DXF (ezdxf), geometry (shapely), PDF tiling (pdfposter), Inkscape MCPs, CAD MCPs (build123d/FreeCAD/OpenSCAD), LightBurn and xTool MCPs, and the Blender MCP already on this machine.
- **Gap** = a leather-domain layer: piece model with stitch lines/hole pitch/folds/edge allowances tied to material thickness, assembly-checked (stitch counts match across joined edges), materials + steps generated from the same model, printable 1:1 with calibration. Nobody exposes that to an agent.

## 1. MCP servers

### 1a. Leather / sewing / pattern-making

| Name | URL | What it does | Maturity | License | Fit |
|---|---|---|---|---|---|
| (none for leather) | — | Registry search for `leather`, `sewing` returned 0 relevant [S2]; mcp.so `leather` = 0 results [S4]; PulseMCP `laser` = nothing relevant [S5] | — | — | Confirms gap |
| freesewing-mcp | https://github.com/fabiobarbanera1-del/freesewing-mcp | Unofficial stdio MCP: runs installed FreeSewing v4 designs → SVG + validation; does **not** author new designs (README) | 0★, last push 2026-05-22 | MIT | Reference for tool shape (draft → SVG → validate). Garments only |
| CLO Atelier / clo3d-mcp | https://glama.ai/mcp/servers/benproj/clo-atelier , https://glama.ai/mcp/servers/larpingvibecoder/clo3d-mcp | Drive an open CLO3D session: pattern pieces, sewing, drape sim [S3] | Unverified | Unverified | Needs paid CLO3D; garment-cloth sim, not leather. Skip |
| Marvelous Designer MCP | https://glama.ai/mcp/servers/Laboon2501/MarvelousDesigner-MCP | Pattern/sewing ops + simulation in Marvelous Designer [S3] | Unverified | Unverified | Same as above. Skip |
| aama-dxf-mcp | https://github.com/mrfentmen/awesome-servers (registry `io.github.mrfentmen/aama-dxf-mcp`) | Parse/validate AAMA/ASTM D6673 pattern DXF [S2] | Part of a 338-server mono-repo; quality unverified | Unverified | Only if we target industrial pattern DXF. Low priority |

### 1b. Vector / SVG / Illustrator / DXF

| Name | URL | What it does | Maturity | License | Fit |
|---|---|---|---|---|---|
| aravindev/inkscape_mcp | https://github.com/aravindev/inkscape_mcp | Drive Inkscape alongside GUI or headless CLI | 105★, 2026-11-16 | MIT | Optional: boolean ops / path cleanup / PDF export. Inkscape 1.4.4 installed locally |
| sandraschi/inkscape-mcp | https://github.com/sandraschi/inkscape-mcp | Headless Inkscape, 60+ ops incl. boolean, LPE, export | 104★, 2026-10-24 | MIT | Alternative to above |
| Shriinivas/inkmcp | https://github.com/Shriinivas/inkmcp | Control Inkscape via MCP | 80★, 2026-01-14 | AGPL-3.0 | AGPL; avoid if we ship code |
| ie3jp/illustrator-mcp-server | https://github.com/ie3jp/illustrator-mcp-server | 63 tools for Adobe Illustrator | 237★, 2026-11-17 | MIT | Needs Illustrator (not on Linux). Skip |
| svgmaker-mcp | https://github.com/GenWaveLLC/svgmaker-mcp | AI SVG generation via SVGMaker SaaS | 88★, 2026-11-16 | MIT | Decorative art only, not dimensioned. Skip |
| OmniZenRaj/dxf-mcp | https://github.com/OmniZenRaj/dxf-mcp | Read-only DXF inspection (BOM, layers) | 0★, 2026-09-06 | MIT | Could verify our DXF output; trivial to replace with ezdxf |
| pulsemcp svg-tracer | https://github.com/pulsemcp/mcp-servers | Bitmap → SVG via potrace [S2] | Registry listing | Unverified | Only for tracing a sketch/photo input |

### 1c. CAD

| Name | URL | What it does | Maturity | License | Fit |
|---|---|---|---|---|---|
| build123d-mcp | https://github.com/pzfreo/build123d-mcp | Execute/render/measure/export build123d geometry | 156★, 2026-11-19; in official registry [S2] | Apache-2.0 | Best CAD MCP for a "fold flat panels into a 3D box/wallet" check. Overkill for 2D MVP |
| neka-nat/freecad-mcp | https://github.com/neka-nat/freecad-mcp | FreeCAD control | 3,413★, 2026-11-16 | MIT | FreeCAD not installed; FreeCAD has sheet-metal unfold. Not MVP |
| blwfish/freecad-mcp | https://github.com/blwfish/freecad-mcp | 32 FreeCAD tools, in registry | 69★, 2026-11-16 | LGPL-2.1 | Same |
| OpenSCAD-MCP-Server / openscad-mcp | https://github.com/jhacksman/OpenSCAD-MCP-Server , https://github.com/RobertCoop/openscad-mcp | Render OpenSCAD | 217★ / 174★ | MIT | 3D-print-oriented; OpenSCAD not installed. Skip |
| cadquery-mcp-server | https://github.com/rishigundakaram/cadquery-mcp-server | CadQuery gen + verify | 22★, last push 2025-06-29 | none listed | Stale. Skip |
| fusion360-mcp-server | https://github.com/faust-machines/fusion360-mcp-server | Fusion 360 control | 154★, 2026-10-06 | MIT | No Fusion on Linux. Skip |
| multiCAD-mcp / CAD-MCP | https://github.com/AnCode666/multiCAD-mcp , https://github.com/daobataotie/CAD-MCP | AutoCAD-family control | 197★ / 726★ | Apache-2.0 / MIT | Windows CAD. Skip |

### 1d. Laser / cutter / PDF

| Name | URL | What it does | Maturity | License | Fit |
|---|---|---|---|---|---|
| LightBurn MCP | https://github.com/DerChris2011/Lightburn_MCP | Wraps LightBurn 2.2 local REST API: read project, change cut settings, drop SVGs onto workspace | 0★, 2026-11-09, npm `lightburn-mcp` | MIT | Post-MVP "send to laser" step for users with LightBurn |
| xtool-mcp | https://github.com/iamcoyr/xtool-mcp | Unofficial xTool machine specs, material settings, SVG → `.xcs`, hosted remote endpoint | 4★, 2026-08-27 | MIT | Post-MVP export for xTool owners; settings data is "guidance, not a guarantee" (README) |
| Glowforge / Cricut | — | No MCP found [S1]. Cricut has only unofficial firmware/CLI hacks (e.g. https://github.com/XtremeCoder007/slicebug, 66★, last push 2023) | — | — | Export plain SVG; let user import |
| PDF MCPs (registry) | e.g. `com.bestremotetools/pdf-merge-split-stamp-extract-text` [S2] | Generic merge/split/stamp | — | — | No 1:1 tiling with registration marks. Do it in a library |

### 1e. Blender / GIMP (already configured on this machine)

| Name | URL | What it does | Maturity | License | Fit |
|---|---|---|---|---|---|
| mcp-for-blender (configured as `blender`, `uvx mcp-for-blender`) | https://github.com/ahujasid/mcp-for-blender | Runs arbitrary `bpy` in live Blender (`execute_blender_code`), viewport capture (`look`), asset import (Poly Haven/Sketchfab/Poly Pizza), text/image → 3D generation (`generate_3d`, may cost credits) | 35,176★, 2026-11-18 | MIT | **3D mockup**: import our SVG outline (`bpy.ops.import_curve.svg`), extrude by leather thickness (e.g. 2 mm), add bevel + leather material, fold panels along fold lines via hinge empties, render. Blender 5.2.2 installed locally |
| gimp-mcp (configured as `gimp`, local clone at `~/code/gimp-mcp`) | https://github.com/gimp-mcp/gimp-mcp | 70-ish GIMP ops (layers, filters, text, export) | 300★, 2026-11-20 | GPL-3.0 | **Render post-process / listing image**: vignette, colour balance, add text labels, export web sizes. Not for geometry. GIMP 3.2.6 installed |

Caution: several "Blender AI MCP" repos with ~500★ each (e.g. `credoksopho1984/blender-ai-copilot-studio`, `racdeufindurch198812/Blender-AI-MCP-Studio`) have random-looking owner names and near-identical star counts [S1]. Pattern resembles star-farmed bait repos — unverified; do not install.

## 2. Agent skills

| Name | URL | What it does | Maturity | License | Fit |
|---|---|---|---|---|---|
| anthropics/skills | https://github.com/anthropics/skills | Official skills: `algorithmic-art`, `canvas-design`, `pdf`, `mcp-builder`, `skill-creator`, `frontend-design`, `webapp-testing`, docx/pptx/xlsx, etc. No CAD/SVG-pattern/craft skill | 198,114★, 2026-11-16 | per-skill | `skill-creator` + `mcp-builder` for packaging; `pdf` for PDF assembly patterns |
| ModelRift/openscad-skill | https://github.com/ModelRift/openscad-skill | Design/render/inspect/export OpenSCAD parts | 33★, 2026-09-02 | none listed | Structure reference (design → render → inspect loop) |
| swh/openscad-skill | https://github.com/swh/openscad-skill | Claude skill for OpenSCAD 3D-print models | 22★, 2026-09-16 | none listed | Same |
| lightsong-agents/cad-design-skill | https://github.com/lightsong-agents/cad-design-skill | Text-to-CAD loop on build123d-mcp: build/measure/render/export | 0★, 2026-10-17 | MIT | Closest pattern for "skill that drives an MCP and self-verifies by measuring" |
| Leather / sewing / pattern skills | — | None found (GitHub search "leather claude", "agent skills sewing", "claude skill sewing" = 0 hits) [S1] | — | — | Gap |

## 3. Open-source pattern generators & libraries

### 3a. Leather-specific

| Name | URL | What it does | Maturity | License | Fit |
|---|---|---|---|---|---|
| **Tan Lines** | https://github.com/vdsabev/tanlines | YAML `.tan` format (mm): pieces, outline, holes, stitch (inset/spacing/style), folds, leathers (thickness, colour), layout on A3/A4/A5; 1:1 SVG/PDF export with 50 mm check bar; 3D preview offsetting folds by thickness. FORMAT.md: "Point an agent at this file" | 0★, created 2026-09-08, TypeScript/Vue/Bun | GPL-3.0 | **Closest prior art.** Study its schema; possibly emit `.tan` as an interchange. GPL — don't copy code into a permissive project |
| **LeatherCAD** | https://github.com/crnlsp/leathercad | Desktop app (Linux/Win/macOS): mm-exact drawing, stitch line follows outline, holes at iron pitch, folds, pockets; vector PDF A5–Legal with 100×5 mm gauge; SVG/DXF export "a layer to each role"; CI measures exported PDF | 7★, created 2026-09-24, push 2026-11-20 | Apache-2.0 | Good model for print-calibration and layer conventions; permissive, could borrow ideas/code. GUI, no agent API |
| **Leather Pattern Studio** | https://github.com/wieli99/Leather-Pattern-Studio (app: https://leather.wieli.at) | Browser editor (Vue/TS/Rust-WASM): stitching (French/Japanese/round/flat marks), skiving/glue areas, tiled print layouts with assembly marks, PDF/SVG/PNG/DXF export, SVG import, `.leather.json` project file | 11★, created 2026-11-02, push 2026-11-20 | GPL-3.0 | Target to **export into** (we emit SVG it imports) rather than compete with |
| **Pathstitch** | https://github.com/Mason363/Pathstitch | Native macOS (SwiftUI + Python/ezdxf/shapely/OpenCASCADE) leather CAD; saddle-stitch holes, glue tabs; DXF/SVG/PDF; **unfolds 3D STEP into flat panels** | 9★, push 2026-07-09 | GPL-3.0 | Confirms ezdxf+shapely stack choice; STEP-unfold idea for later |
| hailstorm75/LeatherPatterns | https://github.com/hailstorm75/LeatherPatterns | FreeCAD project files of leather patterns | 7★, push 2026-02-07 | GPL-3.0 | Example data only |
| Leathercraft CAD (coffee-craft) | https://coffee-craft.net/ , https://github.com/LuthierLeather/leathercraft-cad-releases | Free/donation-ware Win/macOS leather CAD, browser beta; closed source, EULA | Installers only | Proprietary | Popular among hobbyists (unverified); not integrable |

### 3b. Sewing / garment

| Name | URL | What it does | Maturity | License | Fit |
|---|---|---|---|---|---|
| FreeSewing | https://codeberg.org/freesewing/freesewing (GitHub mirror archived: https://github.com/freesewing/freesewing) | JS core library for parametric patterns: points/paths/snippets, plugins (cut-on-fold, dimensions, title), SVG render | Moved to Codeberg [G1]; GitHub 490★ archived | MIT | **Best-documented parametric-pattern API design to imitate** (parts, measurements, options, macros). Garment-centric (seam allowance, not stitch holes). Could be used as engine if we go JS |
| Seamly2D | https://github.com/FashionFreedom/Seamly2D | Qt/C++ parametric pattern CAD (Valentina fork), measurement files | 1,053★, push 2026-11-20 | GPL-3.0 | GUI; not agent-friendly. Skip |
| GarmentCode | https://github.com/maria-korosteleva/GarmentCode | Python modular framework for parametric sewing patterns | 508★, push 2025-06-29 | MIT | Python DSL design reference |
| Design2GarmentCode (CVPR 2025) | https://arxiv.org/abs/2412.08603 | Multimodal LLM writes GarmentCode programs, validation loop compares result to design and corrects [G5] | Paper; code release unverified | — | **Evidence the "LLM writes parametric pattern program + verify loop" approach works** |
| sewingpatternai | https://github.com/daxtynh/sewingpatternai | Next.js app: Claude + FreeSewing → SVG/PDF garment patterns | 1★ | none listed | Shows Claude+FreeSewing pairing; toy |

### 3c. Box / enclosure / laser generators

| Name | URL | What it does | Maturity | License | Fit |
|---|---|---|---|---|---|
| boxes.py | https://github.com/florianfesti/boxes | ~200 parametric laser generators; SVG out, DXF/PLT/gcode via pstoedit | 1,296★, push 2026-11-13 | GPL-3.0 | **No leather generators.** Closest: `folder.py` ("Book cover with flex for the spine"), `flexbook.py`, `shoe.py` (shoe-shaped box) — all wood/living-hinge [B1]. Useful as architecture reference (generator class + arg schema + web UI) |

### 3d. Libraries for our own generator

| Name | URL | Role | Maturity | License |
|---|---|---|---|---|
| drawsvg | https://github.com/cduck/drawsvg | Write SVG (paths, groups, text) | 698★, push 2026-11-19 | MIT |
| svgwrite | https://github.com/mozman/svgwrite | SVG writer — **archived, README says UNMAINTAINED** | 577★, archived | MIT-style | Avoid |
| ezdxf | https://github.com/mozman/ezdxf | Write DXF (layers per role: cut/stitch/score/engrave) | 1,543★, push 2026-11-20 | MIT |
| shapely | https://github.com/shapely/shapely | Offsets (stitch line = `buffer(-inset)`), path length, interpolate hole positions, boolean ops | 4,548★, push 2026-11-06 | BSD-3 |
| build123d | https://github.com/gumyr/build123d | Python B-rep CAD; 2D sketch + SVG/DXF export, 3D fold check | 3,797★ | Apache-2.0 |
| CadQuery | https://github.com/CadQuery/cadquery | Same niche as build123d | 6,147★ | Apache-2.0 |
| pdfposter | https://pypi.org/project/pdfposter/ | Tile one large PDF page across A4/Letter sheets (v0.9.1, pypdf-based) [P1] | Maintained per PyPI | GPL-3.0 (unverified) |
| PDFStitcher | https://github.com/cfcurtis/pdfstitcher | **Opposite direction**: stitch tiled sewing-pattern PDFs into one page, toggle layers/line styles | 191★, push 2026-07-22 | MPL-2.0 | Useful for users with copyshop A0 printing, not for tiling |
| SVGnest / Deepnest | https://github.com/Jack000/SVGnest , https://github.com/functionalprototype/Deepnest | Irregular-shape nesting on a sheet/hide [N1] | not checked | not checked | Post-MVP hide-layout optimisation |
| Inkscape CLI | https://inkscape.org | `inkscape --export-type=pdf` SVG→PDF at true size | 1.4.4 installed locally | GPL | Fallback renderer; or use cairosvg |

## 4. Commercial / AI tools for leatherwork

| Name | URL | What | AI? | Fit |
|---|---|---|---|---|
| Glowforge Magic Canvas / Magic SVG | https://glowforge.com/latest-improvements/a-better-magic-canvas-image-model , https://support.glowforge.com/hc/en-us/articles/27879041101979-Magic-SVG-by-Glowforge | Text → engraving art / SVG for laser | Yes, decorative images only | Not dimensioned patterns |
| xTool AImake / Artimind | https://all3dp.com/4/xtool-aimake-the-worlds-first-crafting-ai-agent/ | "Crafting AI agent" in xTool Studio, ideas → laser-ready files (Nov 2025) | Yes | Closest commercial "AI makes a craft file" — scope for leather goods unverified; locked to xTool ecosystem |
| Leather Craft: AI Scanner (iPad) | https://apps.apple.com/us/app/-/id6740748576 | Identify leather type/quality | Yes, identification | Not design |
| Fiverr/Etsy pattern designers | e.g. https://fiverr.com/leatherpattern/design-custom-leather-wallet-patterns-in-pdf-svg-dxf-for-laser-cut-and-crafting | Human-made PDF/SVG/DXF patterns | No | Shows the deliverable format the market expects: PDF + SVG + DXF |
| CLO3D / Marvelous Designer / Gerber AccuMark / Optitex | via [S3], [C1] | Industrial garment CAD | Some | Garment, expensive. Skip |

No AI tool was found that generates a dimensioned, stitch-aware leather pattern plus materials and steps [C1][S2][S4].

## 5. How the already-configured MCPs fit

**Blender (`mcp__blender__*`)** — tools available here: `execute_blender_code`, `look`, `get_scene_info`, `search_assets`/`import_asset`, `generate_3d`.
- MVP mockup recipe: import cut-outline SVG → convert curve to mesh → solidify by thickness → split along fold lines and rotate around hinge axes (closed bifold) → Principled BSDF leather material (procedural noise bump), stitch holes as boolean or a thread curve following the stitch path → `look` to self-check, then render PNG.
- `generate_3d` is not useful for exact geometry (one approximate object, arbitrary scale, may cost credits) — only for a scene prop.
- Risk: folding thick leather is approximate (no bend allowance unless we model it); fine for a visual, not for validation.

**GIMP (`mcp__gimp__*`)** — post-process Blender render (levels, vignette, text labels, `export_web_optimized`) or compose a one-page "spec sheet" image. Optional; Pillow could do the same without a live GIMP.

## 6. Novelty assessment

**What exists**
- Human GUI tools that do 1:1 leather patterns with stitch-hole logic (4 open-source, all 2026, all <15★) and one text format aimed at agents (Tan Lines).
- Agent-driven parametric patterns for **garments** (Design2GarmentCode, FreeSewing MCP) and agent-driven CAD for **3D-printed parts** (build123d-mcp + skills).
- Machine-side MCPs (LightBurn, xTool) that accept an SVG.

**What does not exist (the gap)**
1. An agent-callable leather pattern engine (skill or MCP) — none in any registry checked.
2. Leather-specific design rules as checks: hole count parity on joined edges, pitch vs iron size, stitch inset vs thickness, gusset/fold allowance from thickness, card-slot clearances.
3. One model → pattern + materials list (leather area incl. waste, thread length ≈ stitch length × factor, hardware) + construction steps + 3D mockup.
4. Calibrated print output from a headless pipeline (LeatherCAD has this, but GUI-only).

Verdict: **novel as an end-to-end agent pipeline and as a skill/MCP**; not novel as "a leather pattern editor". Small, fast-moving field (three leather CAD repos created Sept–Nov 2026), so re-check before publishing.

**Reuse vs build**

| Reuse | Build |
|---|---|
| shapely (offset/length/interpolate), drawsvg, ezdxf, pdfposter or own tiler, Inkscape/cairosvg for PDF | Python leather piece model + generators (cardholder, bifold, …) with stitch/fold/thickness rules |
| Blender MCP for mockup; GIMP MCP optional | Validator (hole-count parity, min margins, fits-on-hide) as unit/property tests |
| anthropics `skill-creator`, `mcp-builder` for packaging | Materials + steps generator from the model |
| Tan Lines schema and LeatherCAD print-gauge idea as design references | Thin MCP (or skill + CLI) wrapping generate/validate/export |
| LightBurn/xTool MCPs later for "send to laser" | — |

**Recommended minimal MVP toolchain**
1. Python 3 + `shapely` + `drawsvg` + `ezdxf` (all MIT/BSD, all maintained) — generator emits SVG (layers: cut / stitch / fold / label) and DXF.
2. PDF: SVG → PDF at 1:1 via Inkscape CLI (installed) or cairosvg; tile to A4/Letter with `pdfposter`, plus our own 100 mm calibration square on every sheet.
3. Tests: pytest + hypothesis (stitch counts, dimensions survive round-trip).
4. Mockup: existing `blender` MCP via `execute_blender_code` + `look`.
5. Packaging: start as a **Claude skill** (SKILL.md + Python CLI). Promote to an MCP server only once the CLI surface is stable (use `mcp-builder` skill). Skip CAD MCPs, Illustrator, CLO3D for MVP.

## Sources

- [S1] GitHub search/API, queried 2026-11-20 via `gh search repos` / `gh api repos/...`; repo URLs inline.
- [S2] Official MCP registry API: https://registry.modelcontextprotocol.io/v0/servers?search=leather (also `sewing`, `pattern`, `svg`, `inkscape`, `freecad`, `openscad`, `build123d`, `laser`, `dxf`, `cricut`, `blender`, `pdf`). Reference servers (everything, fetch, filesystem, git, memory, sequentialthinking, time): https://github.com/modelcontextprotocol/servers/tree/main/src
- [S3] Glama search "sewing": https://glama.ai/mcp/servers?query=sewing
- [S4] mcp.so search "leather" (0 results): https://mcp.so/search?q=leather
- [S5] PulseMCP search "laser": https://www.pulsemcp.com/servers?q=laser
- Smithery: https://smithery.ai/search?q=sewing returned 404 and `registry.smithery.ai` API errored — not checked.
- [B1] boxes.py generators dir: https://github.com/florianfesti/boxes/tree/master/boxes/generators ; README (SVG + pstoedit formats): https://github.com/florianfesti/boxes/blob/master/README.rst
- [L5] Tan Lines format spec: https://github.com/vdsabev/tanlines/blob/main/docs/FORMAT.md
- LeatherCAD README: https://github.com/crnlsp/leathercad#readme
- Leather Pattern Studio README: https://github.com/wieli99/Leather-Pattern-Studio#readme
- Pathstitch README: https://github.com/Mason363/Pathstitch#readme
- Leathercraft CAD: https://coffee-craft.net/ ; installers repo https://github.com/LuthierLeather/leathercraft-cad-releases
- [G1] FreeSewing move to Codeberg: https://freesewing.org/blog/us-and-eu , https://libraries.io/npm/freesewing
- [G2] freesewing-mcp README: https://github.com/fabiobarbanera1-del/freesewing-mcp#readme
- [G3] Seamly2D: https://github.com/FashionFreedom/Seamly2D
- [G4] GarmentCode: https://github.com/maria-korosteleva/GarmentCode
- [G5] Design2GarmentCode: https://arxiv.org/abs/2412.08603 , project page https://style3d.github.io/design2garmentcode
- [G6] sewingpatternai: https://github.com/daxtynh/sewingpatternai
- Blender MCP (package rename to `mcp-for-blender`): https://github.com/ahujasid/mcp-for-blender ; https://pypi.org/project/mcp-for-blender/
- GIMP MCP: https://github.com/gimp-mcp/gimp-mcp
- LightBurn MCP: https://github.com/DerChris2011/Lightburn_MCP ; LightBurn REST: https://github.com/LightBurnSoftware/LightBurn-REST
- xtool-mcp: https://github.com/iamcoyr/xtool-mcp
- Anthropic skills: https://github.com/anthropics/skills/tree/main/skills
- build123d-mcp: https://github.com/pzfreo/build123d-mcp
- [P1] pdfposter: https://pypi.org/project/pdfposter/ , docs https://pdfposter.readthedocs.io
- PDFStitcher: https://github.com/cfcurtis/pdfstitcher
- [N1] Deepnest fork: https://github.com/functionalprototype/Deepnest (SVGnest URL from memory — unverified)
- [C1] Leather software listing (SEO, low trust): https://omidsaffari.com/blog/best-software-for-leather-patterns
- Glowforge: https://glowforge.com/latest-improvements/a-better-magic-canvas-image-model ; xTool AImake: https://all3dp.com/4/xtool-aimake-the-worlds-first-crafting-ai-agent/
- Local tool versions (Inkscape 1.4.4, Blender 5.2.2, GIMP 3.2.6; OpenSCAD/FreeCAD absent; shapely/drawsvg/ezdxf not yet installed) checked on this machine 2026-11-20.
