# 03: leatherwork animate (Blender headless)

**What to build:** `leatherwork animate <design.yaml> -o items/<slug>/assembly.mp4` renders the scene (ticket 01) with Blender headless into an MP4 showing Pattern on a hide → cut → punch → assemble → stitch → contents → finished Item, with phase captions, plus a key-frame strip PNG beside it for the agent to look at. Generalised from the shared-notes reference-animate.py; nothing Item-specific in the script.

**Blocked by:** 01 (Scene export for flat Items)

**Status:** ready-for-agent

- [ ] Blender script ships with the package and reads only the scene JSON
- [ ] Both card holders render; key frames show every phase; the finished frame matches the Design (Layer Order, cards in Pockets, thread on the run)
- [ ] Smoke test renders a few frames and checks the MP4 and strip exist with expected size/duration; clear error if Blender is missing
- [ ] Runs in under ~3 minutes for a card holder at 1280x720
