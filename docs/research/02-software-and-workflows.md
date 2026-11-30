# 02 — Software, file formats and workflows: design to cut piece

Research date: 2026-11-20. Scope: how leatherworkers go from idea to cut leather today, so that an AI agent's output fits those workflows.

Confidence tags: **[V]** checked against a vendor doc or the seller's own page. **[C]** from community or forum posts, or from search snippets of a primary page I could not open. **[U]** unverified: my inference or common practice with no source found.

---

## TL;DR

- No dominant leather-specific CAD exists. Makers draft in general 2D vector tools: **Illustrator** among paid users, **Inkscape** among hobbyists, and **Fusion 360** for precise geometry [C]. Garment tools such as Seamly2D or Valentina are a fringe choice for bags [C].
- **Paper is still the backbone.** Draft or print a 1:1 template, build a cardstock mock-up, then trace onto leather and cut by hand [V, Tandy].
- Sold patterns are **PDFs in A4 and US Letter** with a scale-check square and pre-marked stitch holes. A **DXF or SVG for lasers** is an increasingly common add-on [V/C].
- **Machine inputs.** Lasers and blade cutters take **SVG and DXF**. LightBurn and Glowforge also take PDF, and LightBurn takes AI. Operations are set by **color per layer** (LightBurn) or by **stroke vs fill** (Glowforge) [V/C].
- **Best AI deliverable:** a layered, true-scale SVG in mm, plus a DXF, plus a tiled printable PDF with test squares, plus a build sheet (see the end of this doc).

---

## 1. Design tools

| Tool | Who uses it | Why it's used | Notes | Tag |
|---|---|---|---|---|
| Adobe Illustrator | Small makers and pros who already pay for Adobe | Offset Path (for stitch lines), custom pattern brushes (for stitch-hole rows), layers | Native `.ai` is imported by LightBurn and xTool Studio | [C] [1][2] |
| Inkscape | Hobbyists; the default free option | Free, SVG-native. Path > Stroke to Path, Path > Offset | Unit and scale pitfalls: set the document to mm and check the scale (see §3) | [C] [1][3][13] |
| Fusion 360 / SolidWorks | Hobbyists with CAD skills; holster and case makers | Parametric, precise geometry; sketch exports to DXF | Free personal-use license at the time of posting (terms change) [U]. DXF exports in mm | [C] [1][4][13] |
| Affinity Designer / CorelDRAW | Some makers | General vector drawing; CorelDRAW is traditional in laser shops | No leather-specific source found | [U] |
| Seamly2D / Valentina | Rare. Bag and backpack makers from a sewing background | Parametric, measurement-driven patterns; GPLv3, cross-platform | One forum reply says they can be used for bags. No leather-specific workflow found | [C] [5] |
| FreeSewing | Garments | Its notation doc is a useful reference for pattern symbols | No evidence of leather use | [C] [6] |
| Paper, grid paper, cardstock | Everyone, especially beginners | Draft to scale, then mock up | Tandy's canonical workflow names no software at all | [V] [7] |

**By segment** (synthesis, mostly [C] or [U]):
- **Hobbyists** buy PDFs, or draw on grid paper and cardstock. If they go digital, they use Inkscape or free Fusion. Cutting is by hand. Some use a Cricut or Glowforge.
- **Small makers** (Etsy) work in Illustrator or Inkscape. They make acrylic templates for repeat cutting, often laser-cut. Some own a laser (Glowforge, xTool, or a LightBurn-driven machine). Several sell their patterns as PDF plus DXF or SVG [8][9].
- **Production shops** send a vector or printed 1:1 pattern to a die maker and cut on a clicker press [10][11]. Fully automated CAM cutting (oscillating-knife tables) is likely used at scale, but no source was checked [U].

---

## 2. Cutting workflows and what each one consumes

| Method | Software | Files accepted | How the operation is chosen | Leather constraints | Tag |
|---|---|---|---|---|---|
| **Hand cut from a printed template** | PDF viewer (Acrobat Poster/Tile) | PDF | n/a. Trace with a scratch awl or silver pen, cut with a knife or rotary cutter | Print at 100% / Actual Size; verify the test square | [V] [7][12] |
| **CO2/diode laser via LightBurn** | LightBurn | Import: AI, SVG, DXF, PDF (plus PLT/HPGL and raster). Export: AI, SVG, DXF | **Color = layer = one set of settings.** Each layer has a mode: Line (cut or score), Fill, or Offset Fill (engrave). Layers run top to bottom. T1/T2 tool layers never output | Kerf Offset (+ outward, − inward) applies to closed shapes only. Text in AI/PDF must be outlined | [V] [14][15][16] |
| **Glowforge** | Glowforge web app | SVG and PDF (cut/score/engrave). JPG and PNG (engrave only). DXF for Premium members | **Stroke → cut, fill → engrave** [C]. Score is chosen per step in the app. Steps are grouped by color [C] | Thick or stylized strokes must be outlined (Stroke to Path / Outline Stroke). The cut follows the stroke centerline [C]. No official settings for non-Proofgrade leather | [V] [17][18][19] / [C] [20] |
| **xTool (XCS → xTool Studio)** | xTool Creative Space / Studio | XCS: SVG, DXF, and raster. Studio adds PDF and, from V1.9, AI | Processing type set per element in the app [C] | — | [V] [21][22] / [C] |
| **Cricut Maker** | Design Space | SVG and DXF upload (no DXF on iOS/Android) | Cut lines only for leather (Knife Blade) | Knife Blade on Maker. Garment leather 2–3 oz; tooling leather 2–3, 4–5, 6–7 oz per Cricut help [C, page 403'd]. Slow, multi-pass, may leave fibers. Mirror the design if cutting face-down | [C] [23][24] |
| **Silhouette Cameo** | Silhouette Studio (Designer Edition for SVG) | SVG (Designer Ed.). DXF unconfirmed | Cut lines | 3 mm Kraft Blade (0.1–3 mm) on the Cameo 4, or the rotary blade for soft leather. Strong-grip mat | [V] [25] / [C] [26] |
| **Clicker die + press** | Die maker's CAD | Weaver: PDF by email, or a printed **actual-size** pattern by mail. Other makers ask for DXF/DWG/vector PDF/STEP/AI | Every closed contour becomes steel rule. **"All slots, tubes, notches and stabs should be included on your pattern."** | Weaver steel dies 3 or 4 mm, 3/4" or 1-1/4" tall. Polycarb dies cut ≤ 8–9 oz. Units vary by vendor (inches vs mm), so ask | [V] [10] / [C] [11][27] |

**Cross-cutting file constraints** (apply to all vector outputs):
- **Units and scale.** Author in mm with 1 user unit = 1 mm (or a known scale). Inkscape/SVG px are 96 dpi, so a wrong document scale causes ~0.3% errors or mm/inch mismatches on DXF import [C] [13].
- **Text** must be converted to paths: LightBurn does not import text from AI or PDF [V] [16], and Glowforge forum advice says the same [C].
- **Closed paths** for anything that is cut or kerf-compensated [V] [14].
- **Stroke width carries no meaning** for lasers and cutters. Use a hairline, and encode the operation by color or layer [C] [20].
- **Stitch holes are not standardized.** One seller uses 4 mm spacing and another 3.85 mm, so match the spacing to the maker's pricking iron [C] [9]. On a laser, holes are either cut as small circles/slots or scored as marks for a chisel [U].

---

## 3. Printing 1:1 templates

- Sellers ship **A4 and US Letter** variants, sometimes Legal, B3 or ledger [V/C] [8][9].
- The printer must be set to **100% / Actual Size with "fit to page" off**. A **test square** confirms scale; sellers commonly include a 1 in and/or 25 mm square, or a 50×50 mm one [C] [9].
- **Tiling large pieces:** Acrobat's Poster mode tiles at Tile Scale 100% and adds Overlap and Cut marks; the marks line up when the overlapping edges are superimposed. Overlap must exceed the printer's non-printing margin [V] [12]. Pre-tiled PDFs with alignment marks are the more robust choice, because the user cannot get Acrobat wrong [U].
- **Inkscape scale gotcha:** the document scale is the ratio of width/height to viewBox. Pre-0.91 Inkscape assumed 90 dpi and later versions use 96, and a mis-set scale gave a 100 mm square that imported at 99.7 mm [C] [13].

---

## 4. How digital patterns are sold and what is in the pack

Observed contents (from seller pages):

| Item | Typical form | Evidence |
|---|---|---|
| Printable template | PDF in A4 + US Letter (Legal OK) | Creative Awl [V] [8]. Other shops list A4/B3/Letter/ledger [C] [9] |
| Cut lines and stitch holes | Pre-marked holes; spacing stated in the listing (3.85 mm, 4 mm, etc.) | [V] [8] / [C] [9] |
| Machine file | DXF (sometimes SVG) as an add-on | Creative Awl DXF add-on [V] [8]. Make Supply sells SVG as a paid upgrade [V] [28] |
| Instructions | Step-by-step video and/or an illustrated PDF build guide | [V] [8] / [C] [9] |
| Materials list | Leather type and thickness (e.g. veg-tan 1.8–2.2 mm / 4–5 oz), area (0.35 m² / 3.7 sq ft) | [V] [8] |
| Tools list | Knife, 1.2–1.5 mm punch or pricking irons, hammer, 2 needles, paper tape | [V] [8] |
| Scale check | Test square(s) | [C] [9] |
| Physical template upgrade | Acrylic templates for repeat production | [V] [28] |
| License | Personal vs commercial use (varies; sometimes contradictory) | [V] [8][28] |

**Marking conventions.** I found no leather-specific standard. What is used:
- **Stitch line:** a dotted or dashed line inset from the edge. The gap is the "seam allowance" in sewing terms [C] [29]. On leather it is marked with wing dividers or a stitch groover at a set distance from the edge [V/C] [7][30].
- **Holes, slots, folds:** marked on the paper draft and traced onto the leather [V] [7].
- **Grain direction:** sewing patterns use a double-ended arrow, bent for "place on fold" [C] [29]. For leather the convention is looser, since pieces are nested in many directions to use the hide well [C] [31]. A stretch-direction or backbone arrow is advisable on bag and strap pieces [U].
- **Piece labels:** name, quantity ("cut 2"), and thickness are common on seller PDFs [U, not directly verified].

---

## 5. A typical small-maker workflow, end to end

1. **Concept and function:** sketch, decide pockets, closures, straps, hardware [V] [7].
2. **Measure:** overall dimensions, folds and seams, hardware placement, stitch and edge allowances [V] [7].
3. **Draft:** on grid paper or cardstock, or digitally in Illustrator, Inkscape or Fusion. Mark holes, stitch lines and folds [V] [7] / [C] [1].
4. **Account for thickness:** fold and gusset allowances grow with leather thickness. Sellers state the thickness the pattern assumes [V] [8]. A thickness formula is a separate topic [U].
5. **Mock up:** in paper or thin card with tape or clips. Check folds, size and alignment, then iterate [V] [7].
6. **Finalize the template:** print 1:1 (A4/Letter, test square) [C] [9], **or** laser-cut an acrylic/card template for repeat work [V] [28], **or** send the file to the laser or cutter directly [V] [14][17].
7. **Transfer and cut:** trace with a scratch awl or silver pen and cut by hand or rotary cutter [V] [7]. Or laser, Cricut or Silhouette cut. Or click with a die in production [V] [10].
8. **Mark and punch stitch lines:** wing divider or groover, then pricking irons or chisels [V/C] [7][30].
9. **Archive:** labeled patterns for reuse [V] [7].

---

## 6. Implications for an AI-generated deliverable

The goal is one design, exported to every path in §2, with no manual cleanup. Recommendation [U, synthesized from the sections above]:

| Deliverable | Why | Spec |
|---|---|---|
| **`pattern.svg`: master, layered, true scale** | SVG is the only format every target ingests (LightBurn, Glowforge, xTool, Cricut, Silhouette DE, Inkscape, Illustrator) | `width="…mm" height="…mm"` with viewBox in mm (1 unit = 1 mm). Hairline strokes. **One layer (`<g inkscape:groupmode="layer">`) and one distinct color per operation:** `CUT` (outer contours, closed), `CUT_INNER` (slots, holes; cut first), `SCORE` (stitch lines, fold lines), `ENGRAVE` (filled shapes, logos), `GUIDE` (labels, grain arrows, dimensions; non-output). Text converted to paths. No transforms on the root. |
| **`pattern.dxf`** | Glowforge Premium, die makers, CAD users, Cricut desktop | Same geometry in mm, one DXF layer per operation, closed polylines. Units stated in the header and the build sheet |
| **`pattern-a4.pdf`, `pattern-letter.pdf`: tiled print** | The hand-cut majority; matches the existing seller convention | Pre-tiled pages with overlap and alignment marks plus a page map. 25 mm **and** 1 in test squares on page 1. "Print at 100%" banner. Each piece labeled with name, cut qty, leather type/thickness and grain/stretch arrow. Stitch holes drawn at the stated spacing |
| **`build-sheet.pdf` or `.md`** | Mirrors the seller packs (instructions, materials, tools) | Leather type and thickness assumed, area needed, hardware list, thread, stitch spacing (match to the iron, e.g. 3.85 / 4 mm), step-by-step assembly with diagrams, per-machine notes (e.g. "LightBurn: set CUT layer to Line; mirror for face-down Cricut cuts") |
| *(optional)* `pattern-nohole.svg` | Hand stitchers who punch with irons want a stitch *line*, not laser holes | Same as master, with holes collapsed to a scored line |

**Validation hooks an agent/MCP should run** [U]:
- Re-measure the rendered test square in the PDF: 25.00 mm ± 0.1.
- Every path on a CUT layer is closed. No path on two output layers.
- No `<text>` elements remain. Root units are mm.
- Stitch-hole count and spacing are consistent along paired edges, so that mating seams match.
- Optional kerf: leave it at 0 in the file. LightBurn applies kerf offset at cut time [V] [14], so baking it in would double-count.

**Open questions for later research:** thickness-dependent fold and gusset allowances; whether makers prefer laser-cut holes or scored lines; per-machine leather settings (vendors decline to publish these for non-proprietary leather [V] [19]).

---

## Sources

1. leatherworker.net, "design software for pattern making" and related threads (synthesized via search). https://leatherworker.net/forum/topic/104972-design-software-for-pattern-making ; https://leatherworker.net/forum/topic/93900-design-software ; https://leatherworker.net/forum/topic/33780-computer-drawing-software-for-making-leather-patterns/?page=2
2. LightBurn docs, File Management (import AI/SVG/DXF/PDF). https://docs.lightburnsoftware.com/2.0/Reference/FileManagement/
3. leatherworker.net, Inkscape holster tutorial. https://leatherworker.net/forum/topic/82352-inkscape-and-pattern-making-1911-holster-tutorial
4. Glowforge community, "Leather Patches in Fusion 360". https://community.glowforge.com/t/leather-patches-in-fusion-360/23382
5. Seamly forum, "Leather bag pattern". https://forum.seamly.io/t/leather-bag-pattern/2338 ; Valentina (Wikipedia) https://en.wikipedia.org/wiki/Valentina_(software)
6. FreeSewing, notation. https://freesewing.eu/docs/about/notation/
7. Tandy Leather, "Pattern making for leather projects: from concept to cut". https://tandyleather.com/blogs/tandy-blog/pattern-making-for-leather-projects-from-concept-to-cut
8. Creative Awl, "PDF & DXF Electric Pet" listing (seller's own page). https://creativeawl.patternbyetsy.com/listing/1400243098/pdf-dxf-electric-pet-pdf-pattern
9. Assorted pattern listings (search snippets; not individually opened): https://www.etsy.com/listing/1725349222 ; https://www.etsy.com/shop/PlaneLeatherPatterns ; https://www.rmleathersupply.com/products/ds-065-the-wing-wallet-digital-pattern ; https://www.getly.store/product/leather-travel-set-5-printable-sewing-patterns-passport-cover-card-holder-key-fo
10. Weaver Leather Supply, Custom Clicker Dies. https://www.weaverleathersupply.com/pages/custom-clicker-dies
11. Weaver Leather Supply, Polycarb Custom Leather Cutting Dies. https://www.weaverleathersupply.com/products/polycarb-custom-leather-cutting-dies
12. Adobe Acrobat Help, printing large documents / posters. https://helpx.adobe.com/acrobat/desktop/print-documents/set-up-and-print-pdfs/large-documents.html
13. Inkscape wiki, Units in Inkscape. https://wiki.inkscape.org/wiki/Units_In_Inkscape ; Launchpad bug 1672066 https://bugs.launchpad.net/inkscape/+bug/1672066
14. LightBurn docs, Line Mode (Kerf Offset). https://docs.lightburnsoftware.com/2.1/Reference/CutSettingsEditor/LineMode/
15. LightBurn docs, Colors and Layers / Cuts-Layers window. https://docs.lightburnsoftware.com/2.1/GetStarted/ColorsAndLayers/ ; https://docs.lightburnsoftware.com/2.1/Reference/CutsLayersWindow/ ; Layer Modes https://docs.lightburnsoftware.com/2.1/Explainers/LayerModes/
16. LightBurn forum / docs on import formats and text in AI/PDF. https://forum.lightburnsoftware.com/t/input-file-formats-supported-by-lightburn/24646 ; https://docs.lightburnsoftware.com/2.1/GetStarted/CreatingAndImportingArtwork/
17. Glowforge Support, Upload Your Own Design File. https://support.glowforge.com/hc/en-us/articles/360034142453-Upload-Your-Own-Design-File
18. Glowforge Support, Print thick or stylized strokes. https://support.glowforge.com/hc/en-us/articles/20546310841499-print-thick-or-stylized-strokes
19. Glowforge Support, Print settings FAQ. https://support.glowforge.com/hc/en-us/articles/4605501879963-print-settings-faq
20. Glowforge community / FGCU guide on stroke = cut, fill = engrave. https://library.fgcu.edu/glowforge/formatting ; https://community.glowforge.com/t/glowforge-interface-vector-files-made-easy/14351
21. xTool Support, FAQs on Importing Images. https://support.xtool.com/article/544
22. xTool Support, Studio file import / release notes. https://support.xtool.com/article/2805 ; https://support.xtool.com/article/1773
23. Cricut Help, Knife Blade leather (403 on fetch; via search snippet). https://help.cricut.com/hc/articles/360009557093
24. Cricut Help, Uploading SVG/DXF. https://help.cricut.com/hc/articles/4408544848407
25. Silhouette America, 3 mm Kraft Blade. https://www.silhouetteamerica.com/SILH-BLADE-KRAFT-2
26. Silhouette School blog, cut settings guesswork (leather test). https://www.silhouetteschoolblog.com/2019/12/how-to-guestimate-best-silhouette-cut.html
27. Die maker quote form (DXF/DWG/PDF/STEP/AI, inches). https://app.smartsheet.com/b/form/60a49bb7b81247df8e41f7facd2df52f ; leatherworker.net steel rule die thread https://leatherworker.net/forum/topic/66877-using-a-steel-rule-die-for-cutting-leather/
28. Make Supply, Free Leather Templates. https://projects.makesupply.co/?p=1593
29. Univ. of Arkansas, Intro Apparel Production, Pattern Symbols. https://uark.pressbooks.pub/introapparelproductionworkbook/chapter/c-pattern-symbols/
30. Sailrite, How to Mark Leather. https://www.sailrite.com/how-to-mark-leather
31. EOS Fabrics, Layout, Cutting and Marking Leather. https://eosfabrics.com/pages/layout-cutting-and-marking-luxurious-leather
