# Item quality checklist

Score each finished Item against these seven criteria, 1 (poor) to 5 (excellent), with one line of
evidence each. An Item passes only if **every** criterion scores 4 or more. Record the scores in
the Item's folder (`items/<slug>/review.md`).

| # | Criterion | What a 5 looks like | What a 3 or less looks like |
|---|---|---|---|
| 1 | Fit to Brief | Every clause of the Brief is met and traceable to the Design (counts, carry, features). | A clause is missed or only loosely met. |
| 2 | Originality | At least one deliberate non-standard feature with a stated purpose, explained in the Design, and the Design is not a traced pattern. | A stock layout with cosmetic changes, or a feature with no reason. |
| 3 | Buildability | Uses only the minimum tool kit (docs/research/01 §5); every Seam can be reached and stitched; all blocking Checks pass. | Needs special tools, has an unreachable Seam, or relies on a Check warning being ignored. |
| 4 | Build Sheet completeness and order | Materials, Stitching, Tools, Steps and Rules used are present, plus Pockets when the Item has any; steps follow the canonical order; a maker could build from it without the Design. | A missing section, out-of-order step, or a step the maker has to guess. |
| 5 | Proportions and weights | Outer size, pocket room and leather weights sit inside the research ranges for the Item type, with any departure justified. | Sizes or weights outside the research ranges without a reason. |
| 6 | Provisional Values flagged | Every Provisional Value the Design uses is flagged in the Build Sheet and listed in the rendered `out/mockup-checklist.md`; the Item's Mock-up notes point at it and add every UNVERIFIED research value relied on. | A Provisional Value used silently, a stale or missing Mock-up Checklist, or an UNVERIFIED value missing from the Mock-up notes. |
| 7 | 3D demonstration | `assembly.mp4` is rendered from the current Design; its key-frame strip shows every phase, and the finished Item matches the Pattern (Pieces, Layer Order, stitching, Pocket contents) with the original feature visible. | The MP4 is missing or stale, a phase is missing, or the finished Item differs from the Pattern or hides its original feature. |

Reviewers: read `brief.md`, `design.yaml` (including its header note), `out/build-sheet.md` and
view `out/pattern.svg` and `assembly-frames.png` before scoring. Score against the Item, not against the engine's limits;
note engine limits separately.
