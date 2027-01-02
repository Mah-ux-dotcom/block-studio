# Change manifest — 2026-12-16

Baseline: `main` at 349a217. Paths are relative to the repository root.

## New
| File | Purpose |
|---|---|
| blender/mpfb_build.py | MPFB2 character build, stage by stage, with per-stage report |
| blender/build_logic.py | bpy-free mappings (age, gender, race, height, targets, asset choice, colours) |
| blender/panel_renderer.py | Manga/manhwa panel layers: Freestyle lines, tone, preview |
| blender/scene_builder.py | Blockout backgrounds: street / room / park, day / dusk / night |
| blender/tests/test_build_logic.py | Python tests for build_logic (one checks target files against MPFB2 if `MPFB_TARGETS_DIR` is set) |
| krita/blocktales_bridge.desktop, krita/blocktales_bridge/*, krita/README.md | Krita companion plugin (untested) |
| src/lib/integrations/actions.ts | Catalogue of every real driver action, with how each was verified |
| src/lib/integrations/drivers.ts | Registers all drivers |
| src/lib/integrations/mediaDrivers.ts | Piper `tts.lines`; FFmpeg `audio.assemble`, `video.assemble`, `pages.assemble` |
| src/lib/integrations/handoffDrivers.ts | Clip Studio `handoff.prepare`; Krita `krita.compose` |
| src/lib/integrations/robloxDriver.ts | Roblox Studio actions + Luau scene generator |
| src/lib/integrations/mcpClient.ts | MCP stdio client, launcher parsing, live MCP connection test |
| src/lib/integrations/proc.ts | Process runner with cancel and timeout |
| src/lib/integrations/drivers.test.ts, testdata/fake-mcp-server.mjs | Driver unit tests; fake MCP server (not Roblox) |
| src/lib/jobs/workspace.ts | Per-job workspace folder helpers |
| src/lib/script.ts | "Speaker: line" script parser for pages |
| src/app/api/jobs/direct/route.ts | Create jobs from explicit actions (no Ollama) |
| src/app/api/characters/builds/route.ts | List a character's builds |
| src/app/api/files/route.ts | Preview job outputs (data folder only) |
| src/app/{audio,roblox,manga,scenes}/page.tsx | Workflow pages |
| src/components/ui.tsx | Shared page helpers |
| CHANGES_MANIFEST.md | This file |

- `blender/hair_strands.py`: strand hair (Blender hair curves) grown from the scalp, rigged to the head bone.
- `blender/set_library.py`: set-dressing kit: procedural materials, furniture, buildings, street props, room shells with windows and doors.
- `blender/set_locations.py`: ten generated locations (street, park, bedroom, living room, kitchen, classroom, office, cafe, shop, hallway).
- `src/lib/orchestrator/director.ts` + `director.test.ts`: one-prompt director.

### Three finished productions (this round)
| File | Purpose |
|---|---|
| blender/roblox_animation.py | Roblox-style animated scene rendered in Blender: R15-style avatars from the specs, acting, camera cuts, PNG frames |
| blender/anim_logic.py | bpy-free: avatar looks, beat/shot plan, talking, mouth, blink |
| blender/page_composer.py | Manga pages / manhwa strip as layered renders, finished PNG, layered PSD, layout.json |
| blender/page_logic.py | bpy-free: page grids (right to left), webtoon strip, head-aware crops, balloon and tail placement |
| blender/psd_writer.py | Layered PSD writer (PackBits) for Clip Studio |
| blender/tests/test_anim_logic.py, test_page_logic.py, test_psd_writer.py | Tests |
| src/lib/integrations/animationPlan.ts (+ test) | Timeline slices, edit decision list, FFmpeg mux graph |
| src/lib/integrations/robloxCutscene.ts (+ test) | Roblox Studio cutscene Luau: set, rigs, actor and camera scripts |
| src/lib/integrations/luau.ts | Safe Luau string literal (shared) |
| krita/blocktales_bridge/pages.py | Krita pages with editable vector balloons and lettering |
| krita/kritarunner_pages.py | Headless entry for kritarunner |

## Modified
| File | Change |
|---|---|
| blender/character_engine.py | Adds `build` mode (delegates to mpfb_build.py); probe also asks MPFB2's AssetService for asset roots |
| src/lib/integrations/blenderDriver.ts | Actions: mpfb.probe, character.build, panels.render, scene.render |
| src/lib/jobs/worker.ts | Per-job workspace, step outputs, action check, step start/finish logs |
| src/lib/orchestrator/planner.ts | Ollama must pick catalogued actions; shared step validation |
| src/lib/types.ts | `action`/`params` on steps, `options` on integrations, `outputs` on jobs |
| src/lib/integrations/catalog.ts | Option fields, Roblox live launcher test, FFmpeg `-version` fix, updated setup steps |
| src/app/api/integrations/route.ts | Saves option fields; runs the live MCP test |
| src/app/api/characters/probe/route.ts | Probe step uses the `mpfb.probe` action |
| src/components/StudioHome.tsx | Page links, option fields, outputs gallery, updated text |
| src/components/CharacterStudio.tsx | Build controls and latest-build gallery |
| package.json | Test scripts include the new tests |
| .gitignore | Ignores data/workspace, data/handoff, data/krita-bridge |
| IMPLEMENTATION_STATUS.md, NEXT_STEPS.md, README.md | Rewritten status, first-run checklist |

- `blender/scene_builder.py`: rewritten around the locations; places built characters, stages them, renders shots and line/tone layers.
- `blender/mpfb_build.py`, `blender/build_logic.py`: fallback clothes, strand hair, procedural eyes.
- `src/lib/integrations/blenderDriver.ts`: `scene.render` takes characters and shots; scene shots and panels share one panel list for pages and handoffs.
- `src/lib/integrations/handoffDrivers.ts`: panels without a line layer are handled.
- `src/app/api/jobs/route.ts`, `src/components/StudioHome.tsx`: the director is the default planner; Ollama is optional.
- `src/lib/characters/characterSpec.ts`: more garments (t-shirt, jeans, sweater, shorts, skirt...), hair length with colour words.

- This round: `blenderDriver.ts` (animation.render, pages.compose; panels carry head positions and lines), `mediaDrivers.ts` (video.assemble cuts rendered clips), `robloxDriver.ts` (roblox.buildCutscene), `handoffDrivers.ts` (Krita pages headless or via the bridge; Clip Studio PSD pages), `actions.ts`, `catalog.ts` (lettering font, kritarunner, font family), `proc.ts` (env), `director.ts` (+ tests: three productions), `scene_builder.py` (head screen positions per shot), `krita/blocktales_bridge/bridge.py` (pages action), `krita/README.md`, docs.

- Comic styles round (2026-12-17). New: `blender/npr_logic.py` (cel shading for manhwa, ink plan for manga, focus lines; numpy, no bpy), `blender/tests/test_npr_logic.py` (6 tests). Modified: `blender/scene_builder.py` (albedo and character-mask passes, comic key/rim light, `style` option, Freestyle line-weight modifiers, bolder comic lines), `blender/page_composer.py` (manga ink plan to black / hatching / dot tone / white at page resolution), `blenderDriver.ts` (passes the mode's style to scene.render; panels carry `style` and the plain `render`), `actions.ts` (verified labels), `IMPLEMENTATION_STATUS.md`, `NEXT_STEPS.md`. Everything else preserved.
- Line art round (2026-12-17). New: `blender/lineart.py` (Blender Line Art ink for comic shots). Modified: `blender/npr_logic.py` (`stroke_widths`, `draw_strokes`, `silhouette`), `blender/scene_builder.py` (comic shots: colour, albedo, mask and Line Art ink; Freestyle kept for plain line art), `blender/roblox_animation.py` (level heads: smaller head turn and nods), tests (+2), docs.
- Reference-video round (2026-12-17). Modified: `blender/hair_strands.py` (dense hair gathered into locks, fringe, `grow_brows_and_lashes`), `blender/build_logic.py` (strand counts, `COMIC_SCULPT`, `COMIC_MACROS`, `sculpt_targets`), `blender/mpfb_build.py` (comic sculpt, brows/lashes stage), `blender/anim_logic.py` (`split_long_beats`, `mood`, `expression`), `blender/roblox_animation.py` (vertical lenses, golden look, smile/brow face, camera occlusion check), `src/lib/integrations/animationPlan.ts` (`wordCaptions`, `toAss`, glow grade), `mediaDrivers.ts` (word captions, glow), `blenderDriver.ts` (sculpt, vertical), `actions.ts` (params), tests (+11), docs.
- Krita + Clip Studio round (2026-12-17). New: `krita/blocktales_bridge/cover.py`, `krita/kritarunner_cover.py` (Roblox cover in Krita). Modified: `krita/blocktales_bridge/pages.py` (finishing pass), `krita/kritarunner_pages.py`, `src/lib/integrations/handoffDrivers.ts` (`krita.cover`, finishing log, Clip Studio open pages + Auto Action), `catalog.ts` (Krita in Roblox mode, Clip Studio options), `actions.ts`, `director.ts` (cover step), tests (+2), docs.
- AI redraw round (2026-12-17). New: `src/lib/integrations/comfyPlan.ts` (prompts, tags, workflow), `comfyClient.ts` (ComfyUI HTTP client), `comfy.test.ts`, `testdata/fake-comfy-server.mjs`, `krita/kritarunner_redraw.py` (layered .kra per panel). Modified: `handoffDrivers.ts` (`krita.redraw`, redrawn panels in the Clip Studio handoff), `blender/page_composer.py` (uses redrawn art), `blenderDriver.ts` (panels record place and time), `director.ts` + route (redraw step when enabled), `catalog.ts` (Krita AI options), `actions.ts`, `package.json` (test list), tests (+7), docs.
- Manga/manhwa rerun fixes (2026-12-28). New: `blender/shot_logic.py` (close-up camera in three-quarter view of the face), `blender/tests/test_shot_logic.py` (4 tests). Modified: `blender/npr_logic.py` (`background_levels`: the set's manga ink plan follows each surface's colour, no round patches where light falls off), `blender/scene_builder.py` (close-ups use `shot_logic`), `blender/tests/test_npr_logic.py` (+1 test), `IMPLEMENTATION_STATUS.md`. Everything else preserved.
- AI draws the characters (2026-12-28). New: `blender/pose_logic.py` (OpenPose pictures from the mannequins), `blender/tests/test_pose_logic.py` (3 tests). Modified: `blender/scene_builder.py` (per figure: mask, box and pose), `blender/page_composer.py` (layer Characters (AI) and Touch-ups), `krita/blocktales_bridge/pages.py` and `krita/kritarunner_redraw.py` (the same layers in Krita), `src/lib/integrations/comfyPlan.ts` (`figureCrop`, `figureTags`, `figurePrompt`, `characterWorkflow`), `handoffDrivers.ts` (`drawCharacters`, `3-characters.png`), `blenderDriver.ts` (panel figures), `director.ts` and `api/jobs/route.ts` (AI drawing keeps the mannequins), `actions.ts`, `catalog.ts`, tests (+4 TypeScript), `IMPLEMENTATION_STATUS.md`, `NEXT_STEPS.md`. Everything else preserved.

## Preserved unchanged
Job store, settings store, Ollama client, CharacterSpec parser and tests, probe catalogue, the characters/jobs/status
API routes, layout, styles, Next/Tailwind/TS config, CI workflow.
- AI drawing removed (2026-12-28): the panel redraw and the character drawing on Krita's add-on server are taken out entirely (code, settings, tests, docs); manga and manhwa pages use the Blender art and the mannequins to draw over. Everything else preserved.
- OBS Studio and PhotoStage (2026-12-28). New: `src/lib/integrations/obsClient.ts` (obs-websocket v5 client), `obsDriver.ts` (obs.record, obs.showcase, obs.status), `photoStagePlan.ts`, `photoStageDriver.ts` (photostage.prepare), `obs.test.ts` (4 tests). Modified: `types.ts`, `catalog.ts`, `actions.ts`, `drivers.ts`, `api/integrations/route.ts` (live OBS test), `api/jobs/route.ts`, `director.ts` (record the Roblox cutscene, showcase, motion comic), `mediaDrivers.ts` (video.assemble takes an OBS recording), `robloxDriver.ts` (Studio tools for pressing Play), `package.json`, `IMPLEMENTATION_STATUS.md`, `NEXT_STEPS.md`, `README.md`. Everything else preserved.
- Character build audit fixes (2026-12-28). Modified: `blender/mpfb_build.py` (height fitted after the comic sculpt targets, which lengthen head, chin and torso: Kai built 2.01 m instead of 1.94 m), `src/lib/integrations/blenderDriver.ts` (a second build of the same character in one job gets its own folder instead of overwriting the first). Checked with six real builds (Mara and Kai, no sculpt / manhwa / manga). Everything else preserved.
- Line art from drawn panels with dark parts (2027-01-02). `blender/ink_logic.py`: `ink_drawing` lifts the darks (gamma 0.5) so lines in black hair, dark trousers and gloves show, inks the whole picture (a smooth backdrop has no lines), and `smooth_strokes` evens ragged strokes from small sources; `ink_extract.py` uses it (the AI line-art redraw's inking too). Test for a fold in dark cloth on a dark backdrop.
- Line art to colour, and an AI redraw that gives line art (2027-01-02). New `blender/ink_logic.py` (`extract_ink`: drawn lines darker than their surroundings plus hard light-to-shadow edges, on the subject only, specks dropped; `SOFT` settings for a soft 3D render; `ink_layer`, `ink_on_paper`), `blender/ink_extract.py` (the same as a script), `blender/tests/test_ink_logic.py`. `blender/scene_builder.py`: every manga/manhwa mannequin panel also writes `shot-NN-shade.png` (the panel softly shaded, no cel bands) and `shot-NN-inks.png` (its line art, black on transparent, inked from the soft shading so muscle grooves become lines). `src/lib/integrations/handoffDrivers.ts`: `krita.redraw` gives line art by default (Krita → AI redraw gives = lineart / colour): per panel the model redraws the soft panel at strength 0.42, held to the panel's inks by the line-art ControlNet at full strength and prompted only with what the panel shows (`lineartPrompt` in `comfyPlan.ts`), then the result is inked: `panels/lineart/panel-NN-inks.png` and `panel-NN.png` on white, which the pages use. Checked for real on the back-turn panel (ComfyUI on CPU, about 6 min).
- Painted backgrounds with a mood (2027-01-02). `blender/npr_logic.py`: `MOODS` (day, dusk, night, interior, dramatic) and `mood_for`; `painted_background` grades each set to its mood (light and shadow tint, deeper cool shadows and a darker corner step, more contrast, a vignette into shadow, a wider glow around lights) and paints a webtoon sky (`painted_sky`: gradient and soft long clouds) where the render's sky is washed out. `blender/scene_builder.py`: the mood from the time of day and interior, or the config's `mood`; reported. `src/lib/orchestrator/director.ts`: `moodOf` gives violent or menacing scenes the dramatic (red) grade; `blenderDriver.ts` passes it on. Tests: mood choice, sky painted blue, edges darker, night darker; `moodOf`.
- AI drawing restored (2027-01-02): the AI redraw and the character drawing on Krita's AI engine (Krita AI Diffusion / ComfyUI) are back, as they were before their removal, on top of everything since (`comfyClient.ts`, `comfyPlan.ts`, `krita.redraw`, `kritarunner_redraw.py`, `pose_logic.py`, per-figure masks and poses in `scene_builder.py`, settings, tests, docs). `blender/pose_logic.py`: `MPFB_BONES`, so the pose pictures read the joints of the MPFB mannequins' rig too. Checked against a real ComfyUI (CPU, AnyLoRA + anime line-art ControlNet): an inked back-view panel redrawn with hair, trousers and detail in 4–6 min.
- Inked figures and manhwa proportions (2027-01-02). `blender/npr_logic.py`: `cel_figure` turns a figure's soft render into three hard skin-tone bands (shadow / mid / light, measured against the figure's own brightness range). `blender/scene_builder.py`: comic styles (`style` manga or manhwa) now cel-shade the mannequins and ink them in near-black, with a bolder outline (3.4 px per 1280) and stronger inner contours; plain renders are unchanged. `blender/mannequin_mpfb.py`: men get a short, thick neck and a larger head (`MALE_NECK`) instead of the long column. Test: `test_cel_figure_makes_three_hard_bands`.
- An eight-pack (2027-01-01). `blender/anatomy_logic.py`: a fourth crossing line (`abs_4`) and the lowest pair of blocks (`abs_eighth`), so the abs run in four rows down to the waist on the same strap.
- Physique closer to the panels (2027-01-01). `blender/anatomy_logic.py`: a thicker, square chest plate (`PEC_HEIGHT` 2.6, `PEC_THIN` 0.9, `PEC_FLATTEN` 0.6); the trapezius pressed further down and out (`TRAP_LOWER` 0.034, deeper toward the shoulder) and the top of the shoulder cap pressed in (`SHOULDER_ROUND`, scaled by the build's muscle, only skin facing up so the shoulders keep their width for 2:1), so the shoulder slopes into a rounded deltoid instead of a shelf; a peaked biceps (6.0), a clearer pec-deltoid line, stronger serratus and obliques, a shorter groin V. `blender/mannequin_mpfb.py`: thicker forearms for the muscular man.
- Fuller legs and a lumpier back (2027-01-01). `blender/anatomy_logic.py`: hamstrings (biceps femoris, semitendinosus 4.2) with a deeper split, rectus femoris 4.0, adductors 3.2 and soleus 3.0; the back's infraspinatus (6.5), teres major (5.5), latissimus (6.5), erectors (6.0), rhomboids (3.5) and trapezius (3.6) raised so it reads in masses.
- A full triceps and fuller forearms (2027-01-01). `blender/anatomy_logic.py`: the back of the upper arm is built as a triceps, a long head (6.2) on the inner back and a lateral head (5.0) under the deltoid split by a shallow groove, with a medial fill above the horseshoe tendon, so it is no longer flat; the forearm bellies are fuller near the elbow (brachioradialis 4.2, flexors 4.0, extensors 3.8) and taper to the wrist.
- Leaner bulky build, shoulders that flow into the arm (2027-01-01). `blender/mannequin_mpfb.py`: the bulky man gets thinner thighs and calves, slimmer upper arms and smaller shoulder caps. `blender/anatomy_logic.py`: the groove under the deltoid is shallower and wider (4.0, 0.013) and the deltoid belly lower and longer, so the shoulder no longer overhangs the arm like a pad.
- Leaner muscular build (2027-01-01). `blender/mannequin_mpfb.py`: the muscular man gets thinner thighs and calves (thigh and calf circumference down), slimmer upper arms, narrower shoulders and smaller shoulder caps. `blender/anatomy_logic.py`: calf bellies (4.0 / 3.3) and glutes (3.4) lower, so they no longer balloon.
- Longer neck, lower trapezius, panel fixes (2026-12-31). `blender/anatomy_logic.py`: `trap_lower` (`TRAP_LOWER` 0.024) presses the top of a man's trapezius down beside the neck; test. `blender/mannequin_mpfb.py`: the thick-neck target lowered for the muscular, athletic and bulky men. `blender/mannequin_logic.py`: `lotus` rebuilt as a real cross-legged seat (thighs out flat, shins crossing, hands on the knees), `hang` with the legs dangling. `blender/scene_builder.py`: a hanging figure is lifted by its raised hand, whichever side the pose was mirrored to (it was measured on the right hand only, so a mirrored hang floated about a metre too high).
- Chest flat in profile (2026-12-31). `blender/anatomy_logic.py`: `chest_push` / `chest_flatten` (with `PEC_FLATTEN`, `PEC_FLAT_REF`, `PEC_FLAT_CELL`) move a man's chest straight back by most of how far its broad shape (averaged over 3 cm) stands forward; test. `blender/mannequin_mpfb.py`: applies it after the carve, smoothed.
- Flatter, angular chest (2026-12-31). `blender/anatomy_logic.py`: `PEC_EDGE` is now level to a corner then straight to the armpit, `PEC_HEIGHT` 1.5, `PEC_THIN` 0.75, a tighter turn-under and a narrower edge groove. `blender/mannequin_mpfb.py`: MakeHuman pectoral target removed from the lean to bulky men.
- Chest plate and connected abs (2026-12-30). `blender/anatomy_logic.py`: `pectoral_plate` (with `PEC_EDGE`, `PEC_HEIGHT`, `PEC_TOP`, `PEC_THIN`) replaces the round pectoral mounds; `rectus_abdominis` strap under gentler ab blocks, shallower crossing lines; tests. `blender/mannequin_mpfb.py`: nipple size and point reduced for men, MakeHuman pectoral target lowered for lean to bulky men.
- More definition, still blended (2026-12-30). `blender/anatomy_logic.py`: `GROOVE` 2.0, `BULGE` 2.8, `SMOOTH_PASSES` 2, deeper abs rows and centre line; `blender/mannequin_mpfb.py`: `CAVITY` 0.62.
- Blended muscles and a new chest (2026-12-30). `blender/anatomy_logic.py`: bellies ease out with no edge and overlap (`BULGE_SPREAD`), `smooth_field` relaxes the whole carve over the surface (`SMOOTH_PASSES`), one pectoral mass (`pectoral` plus `pectoral_fan`) instead of separate pads, softer sternum and pec-deltoid lines; `blender/mannequin_mpfb.py` runs the relaxation over the mesh edges; tests for both.
- Crisp muscles, glutes and legs (2026-12-30). `blender/mannequin_mpfb.py`: `refine_body` bakes the build and subdivides the body before carving, and the carve writes the mesh directly. `blender/anatomy_logic.py`: glute crease and hollow, gluteus and gluteus medius placed from the mesh, two hamstring heads, knee tendons, kneecap, outer quad edge, Achilles, bigger chest and calves, the hips counting thigh-weighted vertices, softer back lines.
- Stronger muscles (2026-12-30). `blender/anatomy_logic.py`: 15 more bellies, `GROOVE` and `GROOVE_WIDTH` (deeper, narrower grooves), `BULGE` 2.4. `blender/mannequin_mpfb.py`: ridge and valley shading from surface curvature (`RIDGE`, `RIDGE_RANGE`).
- Muscle bellies (2026-12-30). `blender/anatomy_logic.py`: `BULGES` (22 muscle bellies raised between the grooves, scaled by `BULGE`), tests for them in `blender/tests/test_anatomy_logic.py`.
- Carved muscle definition (2026-12-30). New `blender/anatomy_logic.py` (groove map and depths, numpy only) with `blender/tests/test_anatomy_logic.py`; `blender/mannequin_mpfb.py`: `carve_anatomy` adds the grooves as a shape key before the joint smoothing is bound.
- Reference panels (2026-12-30). `blender/mannequin_mpfb.py`: `anatomy_shading` (ambient-occlusion cavity shading in the figure clay), abdominal tone for lean to bulky men, a longer male neck. `blender/mannequin_logic.py`: 22 new poses and an optional 4th pose value (twist about the bone). `blender/mannequin.py`: twist support. `blender/scene_builder.py`: per-figure `props`, `grip`, `tilt`, `lift`, `floor`. `blender/set_locations.py`: `studio_white`, `studio_dark`, `sky`, `plaza`, `cell`, `dojo`. `blender/tests/test_mannequin_logic.py`: symmetry test reads the optional twist.
- Neck and pointing hand (2026-12-30). `blender/mannequin_mpfb.py`: `MALE_NECK` (longer neck for men), `SHARP_JAW_BUILDS`, a `point` hand shape and `POSE_HANDS` (one hand shaped per pose side, swapped by mirror).
- Body builds and hands (2026-12-30).
  - `src/lib/characters/bodyBuilds.ts` (new): the build list, labels and the MPFB muscle and weight per build.
  - `src/lib/characters/characterSpec.ts`: `build` on the spec; build words in descriptions; "bulkier"/"leaner" step along a ladder; `applyBuild()`.
  - `src/app/api/characters/route.ts`: accepts `build`. `src/components/CharacterStudio.tsx`: a Body build picker.
  - `src/lib/integrations/blenderDriver.ts`: mannequins take the saved character's build.
  - `blender/mannequin_logic.py`: skinny, lean, bulky and heavy builds, aliases and `build_name()`.
  - `blender/mannequin_mpfb.py`: MPFB recipes for every build (men and women); hand shapes table (`HANDS`) with absolute joint angles (`_bend_to`) and the thumb aimed at a finger joint.
  - `blender/tests/measure_mpfb_mannequin.py`: measures all 17 builds; every male build must be 2:1.
- Planted feet (2026-12-30). `blender/mannequin_mpfb.py`: `plant_feet()` after every pose levels the lower foot and tips a raised one onto its toes. `blender/mannequin_logic.py`: `punch` leans into the strike (hips and shoulders turned further, rear leg driving, chin tucked).
- Mannequin hands and feet (2026-12-30). `blender/mannequin_mpfb.py`: fingers closed together (`_spread`), thumb tuck, tighter fists, `simple_feet()` (toe-area smooth plus displace to keep volume).
- Natural, symmetric joints (2026-12-29). `blender/mannequin_mpfb.py`: `natural_joints()` adds a corrective smooth (bound in the rest pose) after the rig. `blender/mannequin_logic.py`: relaxed, listen, hands_in_pockets and confident made mirror-exact. Test: `StandingPoseSymmetryTest`.
- Mannequin refinements (2026-12-29). `blender/mannequin_mpfb.py`: head scaled to ~8 heads, stronger sharp jaw, collarbone shrug for raised arms, darker clay. `blender/scene_builder.py`: figure pass key light from the side, set hidden from diffuse/glossy/shadow rays (it was flooding figures with light).
- Anatomical MPFB mannequins (2026-12-29). New: `blender/mannequin_mpfb.py` (MPFB base body in grey clay, per-build shapes, game-engine rig with rest-corrected poses, finger curls for fists and pockets), `blender/tests/measure_mpfb_mannequin.py`. Modified: `blender/scene_builder.py` (uses MPFB mannequins when available; figure layer with self-shadow, AgX tone mapping, key light from above, set casts no shadow on it, figure contour ink), `blender/mannequin_logic.py` (`hands_in_pockets` arms).
- Clay mannequins and five-panel sets (2026-12-29). Modified: `blender/mannequin.py` (metaball clay body, field skinning, spread rest pose with pose() correction, fists, guides as a separate object), `blender/mannequin_logic.py` (BUILDS incl. muscular/curvy, UPPER_TO_LOWER 2:1 for men, fight and attitude poses, views), `blender/scene_builder.py` (build/jaw/view/faceTo/at per figure, exact `camera` shots), `blender/shot_logic.py` (`orbit_camera`), `blender/set_library.py` (alley and warehouse pieces, bus seats and poles, vinyl floor), `blender/set_locations.py` (new `alley`, `warehouse`, `bus`; richer hallway and office), `blender/npr_logic.py` (painted manhwa backgrounds with cool shadows), `src/lib/integrations/blenderDriver.ts` (passes the new figure options). New: `blender/tests/measure_mannequin.py`. Tests added in `test_mannequin_logic.py`, `test_shot_logic.py`.
