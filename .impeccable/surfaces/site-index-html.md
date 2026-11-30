---
version: 1
slug: "site-index-html"
primary_target: "site/index.html"
related_targets: ["site/src/pages/index.astro","site/src/pages/guide.astro"]
---

# Surface: Leatherwork marketing site and guide

Scope: `site/` (Astro). Landing page `/` is Persuade; `/guide` is Read. Audience: hobby leatherworkers, many new to Claude Code. Primary action: follow the guide to a printed Pattern. Proof: one Brief, two original card holders (View A shouldered, View B push-out), their real Pattern sheets and Build Sheet figures, every Check's measured result in a ruled chart, and the original wide-brim hat with its Pattern and assembly animation. Figures, Check results, command lists, line art and Pattern copies are generated from the engine and the Items by `site/scripts/site_facts.py` (guarded by `tests/test_site_facts.py`); never hand-copy them. Avoid terminal/dev-tool looks, AI hype, generic SaaS.

## Direction contract

THESIS: The site is the pattern envelope the card holders came in: one Brief on the front, View A and View B drawn from the engine's real geometry, the requirements chart on the back. It refuses the dark-leather-and-serif craft site and the feature-card SaaS page.

OWN-WORLD: White envelope stock, a committed magenta print band (30-60% of the front), saffron second colour, navy line art and type, near-black chart rules. Heavy condensed grotesque for the brand and view letters, plain grotesque body, tabular figures in every chart. Line drawings, not photos; pattern-piece silhouettes with notches.

STORY: A maker sees two different card holders from one sentence, believes the pattern will fit because every number is measured and checked, then follows the guide to print one tonight.

FIRST VIEWPORT: Magenta band across the top half carrying LEATHERWORK and the one-line offer; below it View A and View B line drawings side by side at large scale with their one-line descriptions; the Brief quoted between them; "Follow the guide" as the primary button inside the band.

FORM: Pattern Envelope, list position 1 (Impeccable's pick, chosen by the user over the assigned roll). seed:8af9e837cebfc4c7

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
