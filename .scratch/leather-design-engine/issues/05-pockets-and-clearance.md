# 05: Pockets and Clearance

**What to build:** An agent declares what a pocket must hold (N standard bank cards, ID-1 85.60 × 53.98 mm). The engine checks that the space inside the pocket's Stitch Lines fits the contents plus Clearance, where Clearance comes from a named rule with a Provisional Value (+3 mm width, +2 mm depth).

**Blocked by:** 04 (Seams and stitch holes)

**Status:** ready-for-agent

- [ ] Designs can declare pocket contents by type and count
- [ ] Pocket fit is measured inside the Stitch Lines, not the cut outline
- [ ] Clearance values come from rules and are flagged as Provisional Values in the Build Sheet
- [ ] Check 5 fails with a message naming the pocket and the shortfall in mm
- [ ] One passing and one failing example Design
