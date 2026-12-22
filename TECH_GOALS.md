# Blockstudio tech goals: consistent manhwa characters

**Why this matters.** The panels look off because the characters start from a realistic 3D human
(MakeHuman via MPFB), and the AI drawing step changes faces from panel to panel. A manhwa is
recognisable by its faces and bodies: the same sharp jaw, the same eyes, the same build, in every
panel, from every angle. These five goals make the characters consistent *before* any drawing
happens.

**How we work through them.** One goal at a time, in order. A goal is only done when every point in
its "Done when" list is met, measured where it can be, and you have approved it. Nothing is
rerun on the panels until goal 1 is signed off.

**Rules that apply to every goal**
- Reference faces and panels from other artists are targets to measure against or look at. They
  are never used to train anything.
- Anything downloaded must have a licence that allows our use (CC0 or similar). Non-commercial
  assets such as the Habitat humanoids are not used.
- Everything is generic: it works for any character, pose, camera and scene, not only Jake and
  the Giant.
- Local-first and low cost: it runs on your own PC. AI is the last step and only cleans up.

---

## Goal 1: one manhwa base model, made once

**What.** A stylised head and body in Blender with manhwa proportions. Every character is built
from it, so the face shape is part of the 3D model and stays identical in every panel and from
every angle.

**How.**
- It stays on MPFB's base mesh topology, so the rig, clothes, hair, eyes and teeth, the muscle
  lines and every existing tool keep working.
- The manhwa shape is stored once as our own MPFB target files (`bt-manhwa/...`). They are made
  by code from the neutral base mesh and saved in the repository, not re-sculpted per character.
- Sliders are made the same way, each its own target:
  - jaw shape: sharp, square, long, round
  - face width
  - body type: lean, balanced, big
  - muscle size

**Proportions (male, balanced; the others shift as noted).**

| Measure | Target |
|---|---|
| Height | 8 to 8.5 heads (lean up to 8.5, big 7.75 to 8) |
| Eye line | middle of the head (0.48 to 0.52 of head height, from the crown) |
| Face below the eyes (eyes to chin) | 0.48 to 0.52 of head height |
| Jaw | sharp: a clear underside ledge from a small, pointed chin back to a corner below the ear |
| Cheeks | flat planes from cheekbone to jaw corner, no fleshy folds |
| Eyes | long and narrow, brows low and close to the eyes |
| Nose and mouth | nose long and narrow, mouth small |
| Neck, lean or balanced | measured just under the jaw against the width across the jaw corners (in front of the ears), so it sits inside the jaw line but never reads as a stalk: lean 0.66 to 0.78, balanced 0.7 to 0.82; about as deep as it is wide; the two neck tendons and (men) an Adam's apple are modelled so they shade and ink; the traps start about a third of a head below the chin and fall to the top of the shoulder (at least 1 in 3, never flat) |
| Neck, big | thick but still inside the jaw: 0.74 to 0.88 of the jaw corners' width, the traps starting about a quarter of a head below the chin. The neck is shaped after any fit to an imported base model, so the import cannot pull it back to its own |
| Shoulders, balanced | 2.3 to 2.6 head heights wide (lean 2.2 to 2.4; big 2.6 to 3.0): drawn manhwa men have broad, square shoulders even when slim |
| Legs | crotch at or below half the height |
| Women | the same face rules, softer jaw, slimmer neck and shoulders |
| Face outline (designed once) | front half-widths by height, in head heights from the chin: chin 0.07, jaw corner 0.29 at about a quarter head up (under the ear), cheek 0.33, eye line 0.34, times the face width (default 0.93). Only the outer part of each slice moves, so the eyes, nose and mouth keep their places (`blender/head_design.py`) |
| Eyes and brows | narrow almond eyes with the outer corner up; low, straight, bold brows close to the eye; in ink only the upper lash line and a dark iris |

**Done when.**
1. The measuring script reports every proportion inside its range for lean, balanced and big,
   and for each jaw shape.
2. The same character spec builds the same mesh, vertex for vertex, every time.
3. Every slider moves only its own feature: jaw changes the jaw, body type the body.
4. Muscle sliders, the drawn muscle lines and the cel shading read as defined anatomy on big
   and balanced builds.
5. You approve front, side and ¾ renders of Jake (lean) and the Giant (big).

## Goal 2: line art from the 3D model, not the AI

**What.** All character and background line art comes from Blender:
- outline, jaw, creases and clothing folds (Line Art)
- hair strands
- drawn muscle lines placed by the skeleton: pecs, abs, serratus, deltoids, biceps and triceps,
  forearms, shoulder blades, lats, spine

The same model gives the same lines in every panel.

**Done when.**
1. The ink in every panel comes from Blender's lines; the AI adds no outlines of its own.
2. Line weight is consistent at every distance: a bolder outline, finer inner lines.
3. Muscle lines appear only on visible bare skin, never through clothes.
4. You approve a lean figure and a big figure, front and back, in close, medium and wide shots.

Started: muscle lines and "ink from Blender's lines" are in the code; they need goal 1's model to
be judged properly.

## Goal 3: character model sheets

**What.** For every character, a sheet rendered from the base model: front, side and ¾ views,
face close-ups, height next to a head-unit scale, and colours (skin, hair, eyes, clothes). The
sheet is kept as that character's reference and goes into the Krita and Clip Studio handoff. For
posing in Clip Studio, its own 3D drawing figures (with body-shape sliders) can be set to the
sheet's proportions and drawn over.

**Done when.**
1. Every character build writes its sheet as a PNG and as a layered Krita file with line art on
   its own layer.
2. The sheet's views and the panels show the same face and build.
3. The handoff guide explains how to match Clip Studio's 3D figure to the sheet.

## Goal 4: a drawing guide layer in Krita and Clip Studio

**What.** For each panel, a hidden guide layer placed from the 3D camera, like the perspective
rulers:
- head-height units
- face construction lines: centre line, eye line, nose, mouth, jaw
- body landmarks: shoulder, chest, waist, hip and knee lines

It shows where everything goes when you draw or correct a character by hand.

**Done when.**
1. Every panel's Krita file has a "Construction guides" layer, and the handoff has the same as
   SVG for Clip Studio.
2. The guides line up with the rendered character in close, medium and wide shots, including
   turned heads and low or high cameras.

## Goal 5 (later, optional): AI consistency from your own drawings

**What.** Once you have finished drawings of Jake and the Giant, train a small add-on (a LoRA) on
those drawings only, so the clean-up step keeps their faces. Until then, the AI only cleans up:
it never decides shapes, faces or lines.

**Done when.**
1. The add-on is trained only on your own art, with a record of which drawings were used.
2. Faces in AI-cleaned panels match the model sheets.
3. Turning the add-on off still gives correct panels from goals 1 to 4.

---

## Status

| Goal | Status |
|---|---|
| 1. Manhwa base model | **In progress**: head size, eye line, height, legs, neck sized against the jaw corners (with tendons and Adam's apple), broad shoulders, big = muscle not fat, and the designed face outline (flat cheeks, high sharp jaw corner, straight line to a narrow chin; jaw styles sharp / square / long / round and a face-width slider) done; boxy square skull for big builds (straight sides, flatter top) and muscle forms sculpted into the body by its bones (`blender/muscle_form.py`: pecs, deltoids, traps, lats, arms, separations; depth by muscle) with the anatomy lines inked on the sheet; judged as line art with `blender/ink_sheet.py` (full body, head and torso front, 3/4 and back). Next: a relaxed sheet pose, the shirt collar (cloth simulation), stronger back and arm forms |
| 2. Line art from 3D | Started (muscle lines and Blender inking in the code) |
| 3. Model sheets | Not started |
| 4. Drawing guide layer | Not started (perspective rulers already done) |
| 5. LoRA on your own art | Later, optional |
