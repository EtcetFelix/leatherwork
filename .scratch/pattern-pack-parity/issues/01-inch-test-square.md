# 01: Inch test square on every sheet

**What to build:** Every printed sheet carries a 1 in square beside the 25.00 mm one, so a maker printing on Letter can check scale in the unit they think in. Source: docs/research/04-benchmark-commercial-pattern-pack.md (gap 1).

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] A4 and Letter PDFs show a 1 in (25.40 mm) square on every sheet, labelled, not overlapping the 25 mm square or the sheet label
- [ ] Check 7 measures both squares from the PDF geometry and fails if either is off
- [ ] Card holder reference outputs re-rendered; replay test green
