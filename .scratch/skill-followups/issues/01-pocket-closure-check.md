# 01: Check that a Pocket's Seams actually close it

**What to build:** Pocket fit currently trusts the Seams a Pocket lists; a gap between them (found in the fresh-run card holder, where a 23.6 mm thumb window was intended) passes silently. Add a Check that reports any unstitched run along a Pocket's boundary other than its opening, so a deliberate gap must be declared and an accidental one fails.

**Blocked by:** None (can start immediately)

**Status:** needs-triage

- [ ] A Pocket whose Seams leave a gap besides the opening fails a blocking Check naming the gap's length and position
- [ ] A Design can declare an intentional gap (e.g. a thumb window) so it passes and the Build Sheet mentions it
- [ ] items/card-holder-fresh declares its window; both reference Items stay green
