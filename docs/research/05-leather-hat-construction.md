# 05: Leather wide-brim hat construction

How leather wide-brim hats are patterned and put together, and the geometry needed to design an **original** one for a given head circumference (the target is 57 cm). Ticket: `.scratch/assembly-3d/issues/02-hat-research.md`.

**Originality rule.** The owner's purchased commercial hat pattern was not opened or used. No geometry here comes from a commercial pattern. Two sources below (the Leather Learn top hat page and a forum thread on Tandy's Maverick hat) discuss commercial patterns. Only their *methods* and *material choices* are cited. Their piece dimensions are deliberately left out.

**Verification legend.** This matches note 01. Every claim carries a source tag [Hn] that points to the Sources list at the end.
- **(V)**: verified on the page that owns the claim (supplier, maker, standard, or the paper itself).
- **(2nd)**: secondhand. This covers forum posts, retailer listings, and search-result summaries of pages that refused the fetch.
- **(UNVERIFIED)**: no source found, or derived by me. Treat it as a Provisional Value until a Mock-up confirms it.

Researched 2026-11-21. Tandy, Outback Trading, Village Hat Shop product pages and Petershams returned HTTP 429. Brent Black returned 403. Instructables pages rendered without body text. Claims from those pages come from search-result summaries and are marked (2nd).

---

## 1. Pieces of a leather wide-brim hat

| Piece | What it is | Src |
|---|---|---|
| **Brim** | A flat ring. Its inner edge is the head-opening oval (a cutout) and its outer edge is the brim's rim. It is often doubled (two layers, flesh to flesh) or lined with pigskin suede underneath. | [H1] (V, maker), [H5] (V, forum), [H6] (V, method only) |
| **Crown side band** (side wall, "bowl") | A strip that wraps into a closed band. Its bottom edge meets the brim's opening and its top edge meets the crown top. It is closed by one back seam, or by two seams if it is cut in two halves. | [H1] (V), [H6] (V), [H4] (2nd, two-piece crown) |
| **Crown top** (tip) | A flat oval that closes the band's top. | [H1] (V), [H6] (V) |
| **Sweatband** | A leather strip sewn inside the crown at head level. Commercial ones have a reed (nylon cord) in a tape along the lower edge that stiffens the edge and helps fit. | [H7] (V), [H8] (2nd) |
| **Hat band** (optional) | A decorative strip around the base of the crown that covers the band-to-brim join. | [H9] (V, forum: band covered machine stitching), [H2] (2nd) |

American Hat Makers' production leather hats use the same three main pieces: brim, crown, and top. They cut the top from the brim's centre offcut [H1] (V).

## 2. How the Pieces join

| Join | Seam type used by makers | Src |
|---|---|---|
| Band back seam (band end to band end) | **Butt / edge-to-edge**, either baseball stitch or cross-over lacing. Ken Clark glues the edges together, glues a 1/2" (12.7 mm) suede strip behind the seam, then laces through holes **1/4" (6.4 mm)** either side of the seam. A class pattern specified a baseball stitch on the back seam. | [H3] (V, maker PDF), [H9] (V, forum) |
| Band back seam (alternative) | **Lapped**: one end overlaps the other and the two are stitched through. This needs a lap allowance and a skived end. Skiving method is in note 01 [S23]. | (UNVERIFIED as hat practice), note 01 [S23] |
| Band top to crown top | **Edge-to-edge, sewn inside out**, then the hat is turned. The top stays dry and stiff, and the band's damp top rim **folds over** onto the top as it is stitched. Makers say soaking before turning matters, otherwise "creases" form that won't come out. | [H1] (V), [H6] (V), [H2] (2nd) |
| Band bottom to brim, method A | **Sandwich**: the band's lower rim is curled outward between the two brim layers and stitched through all three, then the brim layers are glued. | [H6] (V) |
| Band bottom to brim, method B | **Butt + backing strip**: skive the brim's inner edge to half thickness for 1/2" (12.7 mm), glue it edge-to-edge to the band, glue a suede strip behind it, then lace or stitch. Holes are 1/4" (6.4 mm) apart, set out from the front centre. | [H3] (V), [H5] (V) |
| Band bottom to brim, method C | **Band over brim** (band laps outside the brim) keeps water out of the join but makes the hat smaller. **Brim over band** leaves a water gap. | [H2] (2nd, search summary of tutorials) |
| Hat band | Stitched through the same bottom row as the brim join (one maker), or glued and tacked on top. | [H9] (V) |
| Sweatband | Sewn in last, inside the crown at the brim junction. | [H7] (V), [H2] (2nd) |

**Stitch counts must match exactly.** One maker built an original outback hat and counted "114 stitches in the crown at the top" against "103 on the leather for the top". The reply was: "there is no 'easing' when it comes to leather… Count, count, count!!" [H10] (V, forum). The same maker found that his **1/4" setback from the edge** "lost 1" on circumference". The geometry explains it: a stitch line set in by *e* inside a closed convex curve is shorter than the edge by **2πe**. For e = 1/4" that is 1.57", against the 1" he reported [H10] (V for the report; the 2πe formula is UNVERIFIED as derived, but it is exact for parallel offsets of convex curves).

Ordering. Makers build inside out so the stitching sits inside: band seam, then top, then turn, then brim, then sweatband [H1] (V), [H2] (2nd). Holes are punched while each Piece is still flat [H3] (V), and before dyeing so the hole walls take dye [H6] (V).

## 3. Sizing: head circumference to head opening

### 3.1 Size systems

- US hat size equals head circumference in cm divided by 8, because 2.54 × π ≈ 8. For a **57 cm head that gives size 7 1/8** [H11] (V, Wikipedia).
- Village Hat Shop's chart puts 56–57 cm in Medium (US 7 to 7 1/8, 21 7/8 to 22 1/4 in). Its measuring instruction is "about 1/8" above your ear, across the mid-forehead… firmly, but not too tightly". **Between sizes, choose the next largest** [H12] (V).
- Other places to measure: 1 cm above the ears [H11] (V), or one finger above the eyebrows for fedoras [H13] (V). Agnoulita says measuring "within 0.5 cm or 1/4 inch is sufficient" [H13] (V).

### 3.2 Head shape (oval)

The head opening is an oval, not a circle. Hatters grade ovals by **length minus width**: round ≈ 5/8" (16 mm), **regular ≈ 1 3/8" (35 mm)**, long ≈ 2 1/8" (54 mm), extra-long ≈ 2 7/8" (73 mm) [H14] (2nd, forum/vendor consensus via search; Brent Black's page returned 403). Block makers vary: one reports 1 3/4" for his long ovals [H14] (2nd). Agnoulita uses a different cut-off, calling a head long oval when length exceeds width by more than 1 cm [H13] (V). These are conventions, not a standard.

**Design default:** regular oval, L − W = 35 mm, unless the Brief gives length and width. (Provisional.)

### 3.3 Ease

- Leather does not ease, so seams must match by count ([H10] above). Fit is controlled through the opening's perimeter.
- The sweatband sits inside the head opening, so the head meets the sweatband's inner face. The shell's opening (measured at the band's mid-thickness) must therefore be larger than the head by the sweatband thickness offset: **C_open = C_head + 2π·(t_sweat + t_band/2)**. (UNVERIFIED: derived from the 2πe offset rule.) A sweatband is about 1.2 mm thick [H8] (2nd), which adds 7.5 mm.
- Beyond that, no fit ease was found in a source. Comfort ease is Provisional: **+0 mm**, and the "choose the larger size" advice [H12] is the fallback. Leather sweatbands are trimmed and fitted to size at installation [H7] (V), so they are the place to adjust fit.

## 4. Typical dimensions

| Dimension | Range seen | Src |
|---|---|---|
| Crown height | 3 3/4"–5" (95–127 mm). Leather outback hats are commonly 4" (102 mm). | [H15] (2nd, retailer listings via search) |
| Brim width | 2 1/2"–3" (64–76 mm) on retail leather outback hats. One hat lists a 3" wired, shapeable brim. "Wide" brims start at about 3" (UNVERIFIED cut-off). | [H15] (2nd) |
| Crown taper | Crown top smaller than its base. One original design was 4" at the back tapering to 3.5" at the front. | [H10] (V) |
| Sweatband width | 1.75" (44 mm). | [H8] (2nd) |

**Design defaults for a wide brim:** crown height 110 mm, brim width 90 mm, crown inset 10 mm (the top oval is 10 mm inside the base oval all round). All Provisional and original. None is taken from a pattern.

## 5. Leather

| Use | Weight / tannage | Src |
|---|---|---|
| Whole hat | "2/3 is plenty". The same maker has used 2/3 up to 5/6 oz. | [H9] (V, forum moderator) |
| Whole hat | 6 oz Seidel Crazy Horse was "way too heavy". | [H9] (V, forum) |
| Whole hat | A Maverick-style builder used 4/5 oz and found the hat too heavy, recommending 2/3 oz. Another used 2–3 oz veg-tan throughout, with a double brim glued flesh to flesh. | [H4] (2nd, search summary of thread) |
| Crown and edges (Tandy cowboy-hat pattern) | Semi-soft, 4–5 oz, with 3 oz for the top centre and edges. | [H16] (2nd, page 429; search summary) |
| Brim (single layer, wet-formed) | 7/8 oz veg-tan [H3] (V), or 5 oz veg-tan [H5] (V). Both are curled after soaking. | [H3], [H5] |
| Sweatband | 2–3 oz [H4] (2nd), or 1.2 mm [H8] (2nd). | |
| Production hats | "Heavyweight top grain leather", cut with dies. | [H1] (V) |

Weight to thickness: 1 oz ≈ 1/64" ≈ 0.4 mm [H17] (V, Tandy). Thicker leather has to be skived where Pieces join [H2] (2nd). Veg-tan is needed for wet forming and burnishing (note 01 §1.1).

**Design default:** veg-tan, 3–4 oz (1.2–1.6 mm) for the band and top. The brim is two 3–4 oz layers glued flesh to flesh, or one 5 oz layer (2.0 mm) wet-formed. The sweatband is 2 oz (0.8–1.2 mm). (Provisional synthesis of the rows above.)

## 6. Stitching, edges, shaping

- **Hole spacing.** Lacing uses holes **1/4" (6.4 mm)** apart and 1/4" off the seam. Lace spacing is 3/8" (9.5 mm), and "a wider distance is not recommended" [H3] (V). For saddle stitching, note 01 §2.2 gives 3.38–3.85 mm irons for medium/large goods. **Design default:** keep the Item's one Pitch (3.85 mm suits 3–5 oz). (Provisional.)
- **Stitch-line offset:** note 01 §2.1, clamp(stack thickness, 3, 5) mm.
- **Edges.** Burnish veg-tan edges on the brim rim and band top (note 01 [S8]). Edges can also be bevelled, painted and heat-set [H9] (V).
- **Shaping.** Soak the brim in hot water, curl it, tie it loosely (no marks), and let it dry naturally. Don't use a microwave. The curve holds "for many years" [H3] (V). A suede liner stretched as it is glued adds spring that keeps the curl [H5] (V). Shape finished hats by lightly dampening only the area being reshaped, because soaking can stain. Dry on a form away from heat for a few days. Flatten a brim under weight [H18] (V). Dampen pieces while building so they take the shape; don't oil until the hat is assembled [H6] (V). Hat blocks are the traditional form [H19] (2nd, forum).
- **Brim wire.** Retail leather hats advertise "wired shapeable" or "polywire" brims [H15] (2nd). Millinery wire gauges: 23 (fine), **19 (all-purpose)**, 16 (structural). Spring steel and polypropylene "brim reed" give memory. Ferrules join the ends, or the ends are wrapped with thread [H20] (V). Wire is sewn on the brim edge with a stitch only as wide as the wire [H21] (2nd). For leather, the wire would sit between the two brim layers near the rim. (UNVERIFIED: no leather-specific source.)

## 7. Geometry: developing the Pieces from a head circumference

Notation: C = target opening perimeter, H = crown height (vertical), d = crown inset (horizontal, base to top), w = brim width.

### 7.1 Oval head opening from arcs (quadrarc)

The engine draws arcs, so the opening is a **four-arc oval** (quadrarc). It has end arcs of radius r₁ centred at (±h, 0) and side arcs of radius r₂ centred at (0, ∓k). The arcs pass through (±a, 0) and (0, ±b), where a and b are the half-length and half-width.

- r₁ = a − h, r₂ = b + k [H22] (V, Rosin)
- Tangent continuity: the centres lie on the common normal, so √(h² + k²) = r₂ − r₁ [H22] (V)
- Choose r₁ (0 < r₁ < b). Then h = a − r₁, and solving the tangency equation for k gives **k = (h² − (b − r₁)²) / (2(b − r₁))**. (Derived; the arithmetic checks below.)
- End-arc half-angle: θ = atan(k / h). Each end arc sweeps 2θ and each side arc sweeps π − 2θ.
- **Perimeter (exact for the quadrarc): P = 4[r₁θ + r₂(π/2 − θ)].**
- P scales linearly with every length. To hit a target C, build the shape for chosen a, b, r₁, then scale everything by C / P.
- For comparison, the true-ellipse perimeter (Ramanujan) is π[3(a+b) − √((3a+b)(a+3b))], with error of order h³ where h = ((a−b)/(a+b))² [H23] (V, Wikipedia).
- Rosin shows that each fixed ratio k / (a − b) fits best at one aspect ratio. The construction breaks down when the side circles cross the x-axis inside the ellipse [H22] (V). The engine should Check r₁ < b < a and k > 0.

**Worked example (57 cm, regular oval).** The figures were computed, then checked: the tangency residual is 0 and P = 570.0 mm.
- L − W = 34.9 mm, so a = 99.24, b = 81.78 (L 198.5 × W 163.6 mm).
- Choosing r₁ = 71.38 gives h = 27.86, k = 32.12, r₂ = 113.90, θ = 49.06°, P = 570.0 mm.
- With a 1.2 mm sweatband and a 1.4 mm band, C_open = 570 + 2π(1.2 + 0.7) ≈ 581.9 mm. Scale every length by 1.0209.

### 7.2 Crown side band: frustum to annular sector

For a **circular** crown with base radius r_b and top radius r_t = r_b − d [H24] (V, PlanetCalc; [H25] (V, OpenTextBC, page 403'd, 2nd via search)):
- Slant height: **s = √(H² + d²)**
- Outer (bottom-edge) radius of the flat sector: **R_b = s·r_b / d**. Inner (top-edge) radius: **R_t = R_b − s = s·r_t / d**
- Sector angle: **φ = 360°·r_b / R_b = 360°·d / s**
- Arc lengths: bottom 2πr_b, top 2πr_t. The flat strip is the annular sector between R_t and R_b, cut at angle φ.
- When d = 0 (straight wall) it becomes a rectangle, C × H.

For the **oval** crown (UNVERIFIED derivation that applies the frustum formulas arc by arc): make the top oval a parallel offset of the base quadrarc by d (same centres, radii ρᵢ − d). Each plan arc of radius ρᵢ and sweep Δᵢ is then a piece of a circular frustum with the same slant s. Its flat development is an annular sector with:
- radii **Rᵢ,b = s·ρᵢ / d** and **Rᵢ,t = s·(ρᵢ − d) / d**, and angle **Δᵢ·d / s**.

Neighbouring sectors share their end rulings, so they join tangent. The flat band is a chain of four concentric-pair arcs (eight arcs counting both edges, plus two straight end edges of length s). Its total turning is 2π·d/s. The top-edge length equals the top-oval perimeter P − 2πd. This is a developable constant-slope surface, so no stretch is needed. A Mock-up should confirm it.

Example (H 110, d 10): s = 110.45 mm. End arcs have R_b = 788.4 and R_t = 677.9 mm. Side arcs have R_b = 1258.1 and R_t = 1147.6 mm. Total turning is 32.6°. Top perimeter = 570 − 20π = 507.2 mm. The band is about 570 mm long, which is long for some hides, so a two-seam band (front and back halves) is an option [H4] (2nd).

### 7.3 Brim

The brim is flat. Its inner edge is the opening quadrarc. Its outer edge is the parallel offset by w: same centres, radii r₁ + w and r₂ + w. Perimeter = P + 2πw. Example with w = 90: outer oval 378.5 × 343.6 mm, perimeter 1135.5 mm. That fits a 400 mm square, so a printed Pattern needs tiling across sheets.

### 7.4 Crown top

The crown top is the parallel offset of the opening by −d (radii r₁ − d and r₂ − d, needing r₁ > d). If it is sewn edge-to-edge with the band's folded rim, its outline is the stitch target plus the edge offset.

### 7.5 Seam length matching on curved, closed seams

- An offset by e changes a closed convex curve's length by ±2πe (inward −, outward +). So a seam's hole count must be computed on the **assembled** stitch line, not on each flat Piece's edge. (Derived; [H10] reports the effect.)
- On a band edge folded over onto the top, the fold allowance is strained by about 2πe / P. For e = 4 mm and P ≈ 507 mm that is ~5% compression. Damp veg-tan takes it [H6] (V, method); the limit is UNVERIFIED.
- In a sandwich join, the band's outward-flared flange stretches by 2πe / P, about 4.4% for e = 4 mm. Notching the flange is the usual fix in fabric millinery (UNVERIFIED for leather).

## 8. Open questions

1. Tandy's cowboy-hat and Outback Trading/Village product pages were rate-limited. Re-fetch them to confirm the weights and crown/brim figures marked (2nd).
2. Brent Black's oval table (403) is the best hatter source for the L − W grades. Verify it, or measure the owner's head length and width directly.
3. Does the fold-over top seam need the same Pitch on both sides? On a folded band the holes compress about 5%, so the flat Pitch differs from the iron's Pitch. A Mock-up should decide whether the engine punches the band rim at Pitch·(1 + strain) or accepts the mismatch.
4. Brim-wire placement in a leather double brim has no source. Mock it up.

## Engine vocabulary needed

- **Cutout**: a closed inner outline of a Piece (the brim's head opening), with its own named edges, excluded from area and cut as a second knife path.
- **Multi-segment edge**: one edge name shared by consecutive segments (lines and arcs). The opening and the brim rim are each one edge made of four arcs. The band's bottom edge is one edge made of four arcs.
- **Closed edge**: an edge with no ends (a cutout loop or a full outer oval). Stitch holes are spaced around it with no start or end hole, so the count is perimeter / Pitch.
- **Wrapped Piece** (`form: wrap`): a Piece whose two named end edges meet in 3D to close a band (the crown side band). The 3D pose is the developed band rolled back onto its frustum or oval cone.
- **Seam joins:**
  - **butt** (edge-to-edge, laced/baseball, optional backing strip): the band's back seam, method B brim join
  - **lap** (overlap with allowance): the band's back seam alternative, band over brim
  - **fold-over** (one edge's allowance turned onto the other Piece, sewn inside out): band top to crown top
  - **sandwich** (a flange between two layers of a doubled Piece): band bottom between brim layers
- **Doubled Piece / Layer pair**: two copies of the brim glued flesh to flesh, where one Seam goes through both (an existing Layer Order idea extended to a wrapped Item).
- **Allowance**: extra material beyond a stitch line that is folded, lapped or flanged (band rim fold, flange, lap), with its strain reported.
- **Parallel offset of a quadrarc**: same centres, radii ± offset. Used for the brim rim, crown top, stitch lines and the oval band development.
- **Head circumference** in the Brief, plus optional head length/width. The oval (a, b) follows from these.

## Rules to encode

| # | Rule | Source |
|---|---|---|
| R1 | US hat size = head circumference (cm) / 8. Report it on the Build Sheet. | [H11] (V) |
| R2 | Opening perimeter C_open = C_head + 2π(t_sweat + t_band/2) + ease. Ease = 0 mm. | Provisional (derived) |
| R3 | Default head oval: L − W = 35 mm (regular oval) unless the Brief gives L and W. | [H14] (2nd) → Provisional |
| R4 | Quadrarc validity: 0 < r₁ < b < a, k > 0, and tangency √(h²+k²) = r₂ − r₁ within 0.01 mm. Blocking. | [H22] (V) |
| R5 | Opening perimeter equals C_open within 1 mm. Blocking. | Provisional |
| R6 | Seams on closed curves: hole counts on both sides are **equal** and computed on the assembled stitch line. Blocking. | [H10] (V) |
| R7 | Stitch-line offset on a closed curve changes length by 2πe. The engine uses the exact offset length, never the edge length. | derived (exact geometry) |
| R8 | Fold-over and flange allowance strain (2πe/P) must be ≤ 5%. Warning above that. | Provisional |
| R9 | Wrapped band: developed by the per-arc frustum formulas (s = √(H²+d²), Rᵢ = sρᵢ/d, angle Δᵢd/s). The end edges must meet in 3D within 0.1 mm. Blocking. | [H24] (V) + derived |
| R10 | Crown top perimeter = band top-edge length (C − 2πd) within one Pitch. Blocking. | derived, [H10] (V) |
| R11 | Crown inset d < r₁ (the top oval exists). Blocking. | derived |
| R12 | Leather: veg-tan for band, top and brim (wet forming and burnishing). Band and top 3–4 oz. Brim doubled 3–4 oz or single 5–8 oz. Warn above 5 oz on band or top. | [H9] (V), [H3] (V), [H5] (V) → Provisional ranges |
| R13 | Skive the brim's inner edge to half thickness for 12.7 mm when it is butt-joined to the band. | [H3] (V) |
| R14 | Crown height 95–127 mm and brim width 64–100 mm. Warn outside these. | [H15] (2nd) → Provisional |
| R15 | Sweatband is 44 mm wide, cut to C_head plus overlap, sewn in last. | [H8] (2nd), [H7] (V) → Provisional |
| R16 | Build order on the Build Sheet: punch flat → band seam → top (inside out) → turn → brim → hat band → sweatband. | [H1] (V), [H3] (V), [H6] (V) |
| R17 | Pieces larger than the print sheet are tiled with alignment marks (the brim is about 380 mm). | Provisional |
| R18 | Lacing holes, if used, are spaced ≤ 3/8" (9.5 mm). | [H3] (V) |

---

## Sources

- [H1] American Hat Makers, "How to Make a Leather Hat": https://americanhatmakers.com/blogs/how-to/make-a-leather-hat
- [H2] Search-result summaries of Instructables leather-hat tutorials (body text not retrievable): https://www.instructables.com/How-to-Make-a-Leather-Hat ; https://www.instructables.com/How-To-Make-A-Leather-Bushcraft-Hat ; https://www.instructables.com/Hand-Crafted-Leather-Cowboy-Hat ; https://americanhatmakers.com/blogs/how-to/sew-hat
- [H3] Ken Clark (Beaverslayer Custom Leather), "Beaverslayer's Hat Tutorial" (PDF): https://www.leatherworker.net/BeaverslayerHat.pdf
- [H4] leatherworker.net, "Has anyone done a Tandy Maverick style hat" (methods and weights only): https://leatherworker.net/forum/topic/47603-has-anyone-done-a-tandy-mavrick-style-hat
- [H5] leatherworker.net, "Hats and visors" (Beaverslayer posts, 2007): https://leatherworker.net/forum/topic/7713-hats-and-visors
- [H6] Leather Learn, "Top hat" (methods only; derived from an old Tandy pattern, so no dimensions are used): https://sites.google.com/site/leatherlearn/Home/tophat
- [H7] HATalk, "Preparing a leather sweatband": https://hatalk.com/project/preparing-a-leather-sweatband
- [H8] Ultrafino, "Premium leather sweatband" (via search summary; page 429): https://ultrafino.com/products/premium-leather-sweatband
- [H9] leatherworker.net, "Cowboy hat, can it be sewn on my Cobra Class 26", p.2: https://leatherworker.net/forum/topic/122463-cowboy-hat-can-it-be-sewn-on-my-cobra-class-26/page/2
- [H10] leatherworker.net, "Outback hat" (an original design, 2012): https://leatherworker.net/forum/topic/40958-outback-hat
- [H11] Wikipedia, "Hat size": https://en.wikipedia.org/wiki/Hat_size
- [H12] Village Hat Shop, "How to determine your hat size": https://villagehatshop.com/content/38/how-to-determine-your-hat-size.html
- [H13] Agnoulita Hats, "Head shape calculator: long or regular oval": https://www.agnoulitahats.com/blogs/hat-styles-making-care/head-shape-calculator-long-or-regular-oval
- [H14] Oval grades (search summaries; Brent Black 403): https://brentblack.com/what-does-long-oval-mean.html ; https://www.thefedoralounge.com/threads/regular-oval-vs-long-oval.63104/page-2 ; https://indygear.net/cow/viewtopic.php?p=631588
- [H15] Retail leather hat specs (via search summary; pages 429): https://www.outbacktrading.com/products/13006-cheyenne-leather-hat ; https://www.overland.com/products/traveler-crushable-leather-outback-hat-83712 ; https://www.overland.com/products/ridgeway-crushable-american-bison-leather-outback-hat-70664 ; https://www.villagehatshop.com/products/crusher-leather-outback-hat ; https://www.villagehatshop.com/products/walker-raging-bull-leather-western-hat
- [H16] Tandy Leather, "Creative Awl Cowboy Hat" (via search summary; page 429): https://tandyleather.com/products/creative-awl-cowboy-hat
- [H17] Tandy Leather, "Leather weight thickness chart": https://tandyleather.com/blogs/tandy-blog/leather-weight-thickness-chart
- [H18] American Hat Makers, "How to shape your felt, straw, and leather hats": https://americanhatmakers.com/pages/hat-shaping
- [H19] leatherworker.net, "Leather bowler" p.2 (via search summary): https://leatherworker.net/forum/topic/47790-leather-bowler/page/2
- [H20] HATalk, "Millinery wire FAQs": https://hatalk.com/millinery-wire
- [H21] Wiring a brim edge (via search summary): https://hatalk.com/project/windowpane-sinamay-brim ; https://hatalk.com/hand-sewing-hats/
- [H22] Paul L. Rosin, "A family of constructions of approximate ellipses", *Int. J. Shape Modeling* (postprint): https://rosinpl.github.io/resources/papers/ovals-IJSM-postprint.pdf
- [H23] Wikipedia, "Ellipse", circumference section: https://en.wikipedia.org/wiki/Ellipse
- [H24] PlanetCalc, "Cone development" (truncated cone): https://planetcalc.com/3831/
- [H25] OpenTextBC, *Pattern Development*, "Frustum of a cone" (403; via search summary): https://opentextbc.ca/patterndevelopment/chapter/frustum-of-a-cone/
