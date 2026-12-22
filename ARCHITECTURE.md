# BlockStudio architecture

Updated 2026-12-22. This is the owner's picture of BlockStudio, checked against the code. Each stage
says what runs today, where the code is, and what is still to build. When this file and the code
disagree, the code wins and this file is wrong: fix it.

## What BlockStudio is

BlockStudio is AJA Studio's production system, built for AJA's own use first. It is planned in three
tiers:

1. **Freelancers**: one artist on one PC.
2. **AJA Studio**: the studio's own weekly manhwa and Roblox output (the current target).
3. **An engine other studios use**: later, once tier 2 ships weekly.

It drives real creative applications: **Blender, Krita, Clip Studio Paint, Roblox Studio**, plus
FFmpeg and Piper for audio and video. Partnerships with these are a goal, not a dependency: everything
below works through their public scripting or file formats.

It produces:

- publishing-ready **manhwa strips and manga pages**;
- **Roblox animations**;
- **characters and backgrounds from Blender**.

People draw the characters and fights in **Krita and Clip Studio**, over the layers BlockStudio
prepares. There is no AI image generation: the AI redraw was removed on 2026-12-22. The only AI
left is the optional local planner (Ollama), which reads a prompt and proposes a plan.

## The pipeline

```
story, cast, locations ──▶ script ──▶ storyboard (pages, panels, shots)
                                         │
              ┌──────────────────────────┼──────────────────────────┐
              ▼                          ▼                          ▼
      characters (Blender)        sets (Blender)          Roblox Studio scene
   library import / MPFB2       generated / imported         (animation)
              └──────────┬───────────────┘                          │
                         ▼                                          ▼
              shots: pose, camera, light                   capture + audio (FFmpeg)
                         │
                         ▼
   layers per panel: tone · flats · set lines · SKETCH · character lines · mask
                         │
              ┌──────────┴──────────┐
              ▼                     ▼
     Krita (scripted pages)   Clip Studio (layered PSD handoff)
              └──────────┬──────────┘
                         ▼
        artist draws characters + fights, approves
                         ▼
           pages / vertical strip export
```

### 1. One source of truth

A project holds the cast (character specs), the locations and the episode scripts. Every panel is
made from them, so a character looks the same in chapter 1 and chapter 300.

- Character specs: `src/lib/characters/characterSpec.ts`, saved under `data/characters/`.
- Locations and imported sets: `src/lib/sets/`, `blender/set_*.py`.
- **Still to build:** a story bible with power rules and continuity notes per project. Today the cast
  and locations are global, not per project.

### 2. Script to storyboard

An episode script is split into scenes and panels. Each panel gets a shot type, a camera angle, the
characters in it, their poses, dialogue, captions and SFX.

- Code: `src/lib/script.ts` and `src/lib/orchestrator/director.ts` (unit-tested).
- Example script: `examples/the-crew-ch1-panels-01-10.txt`.

### 3. Blender builds the world

**Characters.** There are two routes. Both save the same kind of file, so every later step treats them
alike.

1. **Library character (preferred).** A character that already exists, used as it is: no
   sculpting, no reshaping.
   - Where they come from:
     - the bases folder (`data/characters/bases`);
     - any folder set as a "Character library" in the Blender settings, such as Blender asset
       libraries, the Human Base Meshes bundle or a studio's own cast;
     - a file path, or a download link.
   - A `.blend` can name one asset inside it as `file.blend#Asset`.
   - What the import does (`blender/character_import.py`):
     - keeps the character and drops stray lights, floors and props;
     - stands it on the floor, facing the camera, at the spec's height;
     - names its bones by what they are. `blender/rig_logic.py` reads the skeleton's shape, so
       Mixamo, Rigify, VRM, game rigs and oddly named rigs all work;
     - builds a skeleton for a model that has none;
     - lowers T-pose arms;
     - gives a plain skin material to a mesh that has no material;
     - renders a line-art model sheet.
   - In the app: the Characters page has a "Ready-made character from the library" list
     (`/api/characters/library`).
2. **MPFB2 character.** Built from the description using only MPFB's own artist-made targets
   (`blender/mpfb_build.py`), plus a head-size and height fit for manhwa proportions
   (`blender/manhwa_body.py`). On 2026-12-22 the code that moved the mesh's vertices directly was
   removed: the face sculpt, the designed head outline, the neck tendons, the muscle bulges and the
   fit to another body. Those passes made meshes lumpy.

**Sets.** Generated locations (`set_locations.py`, `set_prison.py`, `set_library.py`) or imported
scenes (`set_import.py`).

**Shots.** `blender/scene_builder.py` stages the characters, poses them for each panel (`poses.py`),
frames the camera and lights the shot. Shot sizes are `wide`, `full` (the whole posed figure, raised
or outstretched arms included, fitted from its posed bounds), `medium` and `close`.

**Checks.** `blender/drawing_check.py` scores each shot's drawing against the 3D render (outline
closed, form kept, shadows where the form pass is dark). `blender/identity_check.py` measures a
character's posed body in every pose (height, shoulder breadth, chest width and depth, upper-arm
girth) and flags drift between poses, separating real anatomy (a flexed biceps, shoulders lifted by
the girdle) from a body that changes shape.

### 4. Layers for drawing in Krita and Clip Studio

For each manga or manhwa panel, Blender writes these layers (`scene_builder.stylize`,
`npr_logic.py`):

| Layer | What it is for |
|---|---|
| `tone` | the shading: manhwa colour or manga tones |
| `albedo` (flats) | one flat colour per material, a fill reference |
| `lines-background` | the set's line art (Blender Line Art), ready to keep |
| `sketch` | blue pencil: loose lines over the 3D shapes, plus each figure's construction (head circle with centre and eye lines, line of action, shoulder and hip lines, limbs and joints), taken from the skeleton. The artist draws characters and fights over it. |
| `shadows-characters` | the characters' 3D form as drawn shadow shapes: the shadow side of each mass and the turning tone between light and shadow (pecs, deltoids, ribcage, lats, back), plus **form accents** where the surface dips below the light around it (under the pecs, between the ab blocks, the deltoid split, the serratus, the core shadow past the terminator). All of it is read from the **form pass**: the figures rendered in plain grey under the shot's lamps (no sky dome: drawn shadow follows the key light's direction), to float EXR so daylight doesn't clip, so dark skin or a black shirt shades by its form, not its colour, and a slim clothed lead and a heavily muscled giant each get their own anatomy. |
| `form` | that form pass as a grey picture, the reference the checks compare the drawing with |
| `lines-characters` | the characters' 3D lines, a guide to hide once inked |
| `drawing` | preview only: paper, form shadows and character lines together, i.e. what the panel's character looks like as a drawing |
| `lines` | all lines together; the page composer uses this one |
| `mask` | the characters' area, for selections |
| `strokes.json` | the same lines as editable vectors (SVG in Clip Studio, vector layers in Krita) |

- **Krita** (`krita/`, scripted through kritarunner or the bridge plugin): builds the pages with
  balloons, lettering, perspective assistants from each Blender camera, and a finishing pass.
- **Clip Studio Paint** has no scripting API. `handoffDrivers.ts` writes a numbered layer folder per
  panel, a layered PSD per page, SVG lines and perspective guides, and an import guide. It can open
  the pages and fire one Auto Action you recorded.

### 5. Roblox Studio

- Today: `blender/roblox_animation.py` renders Roblox-style animated scenes in Blender. A Roblox
  Studio MCP driver exists, but it has not been run against a real Studio session.
- **Still to build:** building and animating scenes inside Roblox Studio itself, and using that motion
  as pose and fight reference for panels.

### 6. Page assembly

`blender/page_composer.py` (layout in `page_logic.py`) lays out manga pages or manhwa vertical strips,
with balloons and lettering, and exports a layered PSD per page. Krita then builds an editable `.kra`
version of each page.

### 7. Automation with checkpoints

Jobs are planned, then approved as a whole or step by step. Only one heavy job runs at a time. Jobs can
be cancelled, retried and resumed (`src/lib/jobs/`). The intended checkpoints are:

- the storyboard;
- the first build of each character (its model sheet);
- the final pages.

Today you approve the plan before it runs. **Still to build:** a pause after the storyboard and after
each character's first build.

## Answers to the open questions

- **How much of the drawing is done by the system?**
  - The system does: everything up to the drawing (the set lines, the shading, the flats, a sketch of
    each figure posed and framed), then the pages, balloons and lettering after it.
  - The artist does: the characters and fights, drawn over the sketch.
  - The share the system covers rises as the sketch and line layers improve. It never draws the
    final character art itself.
- **Is Roblox a product or a reference tool?** Both, as planned. Roblox animations are a product in
  their own right (the weekly shorts), and the same motion can serve as pose reference for panels.
  Only the product side has any code today.

## Removed on 2026-12-22, and why

| Removed | Why |
|---|---|
| AI redraw (ComfyUI client and plan, redraw cache, the finishing pass that split redraws into layers, the Krita redraw runner, the Colorize Mask seeds made from redraws) | The drawing belongs to the artist in Krita and Clip Studio; the goal is to have no image AI at all. |
| Vertex sculpt passes (face sculpt, head outline design, neck tendons and Adam's apple, muscle bulges) | They moved mesh vertices directly and made meshes lumpy. Shapes now come from MPFB's own targets or from a ready-made character. |
| Shaping an MPFB body onto a downloaded body (`base_fit`) | A downloaded character is now used as it is, which is cleaner and keeps the artist's mesh. |
| Masking out background lines in manhwa panels | The set's line art is wanted in every panel; it now has its own layer. |
| Old source-archive audits and change manifests | Out of date. Git history keeps them. |
