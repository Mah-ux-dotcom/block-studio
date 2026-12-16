# Next steps

Updated: 2026-12-16. Order matters: each step unblocks the next.

## A. On your Windows machine (only you can do these)

1. **Pull and run the checks**
   ```powershell
   git pull
   npm install
   npm run typecheck
   npm run test:unit      # expect 15 pass
   npm run test:python    # expect 2 pass (needs Python on PATH)
   npm run dev            # http://127.0.0.1:3000
   ```
2. **Install Blender 4.2+**, then MPFB2 (Edit → Preferences → Get Extensions → search “MPFB”), enable it,
   and install the MakeHuman system assets pack from MPFB's own panel.
3. **Set the Blender path** on the Production Desk integrations panel and press *Test connection*.
4. **Run the probe**: open `/characters` → *Queue MPFB2 probe* → approve it on the Production Desk.
5. **Send back the report**: `data/characters/probes/<job-id>/character-stage-report.json`.
   This file is the single most important input for the next development step. It lists the real
   MPFB2 operator names/parameters and the real asset names on your machine.
6. If the catalog shows zero assets, set `MPFB_USER_DATA` to the folder that contains `hair/`, `eyebrows/`
   etc., and probe again.

## B. Development, once a real probe report exists

1. **Map MPFB2 signatures** from the report into a `build` mode in `blender/character_engine.py`:
   create human → macro sliders → rig → eyes/brows/lashes/teeth → hair → clothes → skin → pose →
   subdivision → lights → renders → exports. Each stage is guarded and reported, and nothing is guessed.
2. **Character build job kind**: a “Build character” button (enabled only when the catalog check has no
   `missing` items, or the user approves the substitutions), driver mode `build`, outputs under
   `data/characters/builds/<id>/`.
3. **Commit the local engine**: if you have a fuller `character_engine.py` (stage-by-stage build,
   detail-target filtering) in a zip or another chat, commit it on a branch so it can be merged
   with the probe/catalog code here. It is **not** in this repository today.

## C. Remaining product work (no real app needed to start)

1. Integrations page (dedicated): per-studio path, enable switch, test, setup instructions.
2. Audio page: Piper voice-model path + a test that synthesises one line to WAV (real output check).
3. FFmpeg adapter: smallest real job, e.g. concatenating WAV lines with timing and producing a test MP4.
4. Manga/Manhwa page: canvas specs (page vs vertical strip), panel layout, handoff folder for Clip
   Studio Paint (prepared files + import guide; no fake “send to Clip Studio” button).
5. Krita companion plugin (Python): open document, import layers, export. Needs Krita to verify.
6. Roblox Studio MCP adapter: stdio client → `list_roblox_studios`, `execute_luau`. Needs a live Studio.
7. Facial expressions, action poses, facial-hair assets: after the base build works.
