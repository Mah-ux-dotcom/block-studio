# Art direction

What the 16 supplied references do, how it is turned into settings, and where each setting lives.
The references are a craft target only: no character, artist or series is named or copied.

## The references are not one style

| Family | Seen in | What defines it | Preset |
|---|---|---|---|
| Action manhwa | muscular backs, slicked-back men, laughing profile | thick outer contour, flat two-tone shadow with hard edges, hair as one black mass with a few white strands, hatching only where a shadow ends | `action_ink` |
| Drama manhwa | portrait grids, suits, the woman with loose hair | fine even lines, muted colour, soft shadow, hair falling over lowered eyes | `soft_drama` |
| Noir wash | near-grey portraits, figures against black | almost no colour, half the face in black, light only along the edge | `noir_wash` |
| Pen manga | eye study, line sketches, black and white portraits | line and white paper first, tone second | `seinen_ink`, `fine_pen` |

Presets live in `src/lib/characters/artDirections.json` (prompt words, ink, light). Add one there to add a style.

## What they share (the rules every preset keeps)

| Subject | Observation | Where it is applied |
|---|---|---|
| Face | long oval, narrow tapering jaw or a clearly square one, never in between; long nose drawn by its shadow side, tip as one small mark | `faceProfile.ts` -> `build_logic.FACE_TARGETS` |
| Eyes | narrow, lid line heavy, lower lid barely drawn, small dark iris partly under the lid; tilt separates characters | traits `eyeTilt`, `eyeSize`, `eyeSpacing` |
| Brows | close to the eye, thick at the inner end, tapering; they carry most of the expression | traits `browThickness`, `browArch`; brow strands follow the expression |
| Mouth | one line with a break, small shadow under the lower lip | expression units |
| Hair | silhouette first, then 3 to 6 large locks, then loose strands crossing the forehead | haircut per character; head pass |
| Neck, shoulders | long neck, visible neck muscle, broad sloping shoulders | `comic_muscle`, `body_targets` |
| Anatomy | back and arms split into clear muscle shapes, each with one shadow shape; lean characters stay lean | `body_targets` (heavy builds only) |
| Line weight | contour > overlap > inner detail; heavier in shadow and towards the viewer | `npr_logic` ink pass, `lineart.py` |
| Shadow | one direction, one hard edge, warm on skin; the face is often half in shadow | `light` in the preset |
| Colour | saturation 0.03 to 0.13 (measured on 7 references), 10 to 46 % near-black | `ink.saturation`, `ink.black` |
| Acting | head tilted or lowered, eyes looking off, uneven mouth; almost never a level passport view | `acting.json` |
| Panels | face or back fills the frame; background blurred, pale or absent | shot types in `scene_builder.py` |

## Who draws what

1. **Blender decides** identity (face landmarks, haircut, build), acting (expression, pose, head, gaze), camera, light and room.
2. **The redraw model draws**: each character alone inside their own mask, then the head again, zoomed in.
3. **The ink pass finishes**: line hierarchy, blacks, tone. It must never have to rescue a weak drawing.

## Directing a shot

`scene.render` shots accept, besides `shot`, `target`, `yaw`, `angle`, `line`:

| Field | Values |
|---|---|
| `shot` | `wide`, `full`, `medium`, `close`, `extreme`, `over` (past the listener's shoulder) |
| `angle` | `eye`, `low`, `high` |
| `expression` | calm, restrained, restrained_smile, smirk, laugh, anger, frustration, disappointment, shock, exhaustion, intimidating, holding_back, sadness, questioning, speaking |
| `pose` | relaxed, weight_shift, walking, fighting, punching, arms_crossed, hands_in_pockets, hand_on_hip, back_tense, looking_back, slumped, pointing |
| `head` | `[chin down, turn to own left, tilt to own left]` in degrees |
| `gaze` | `[to own left, down]` in degrees |
| `turn` | degrees the body turns away from its place in the scene |
| `solo` | `true` hides everyone else |
| `face` | extra MPFB face units, e.g. `{"units": {"mouth-open": 0.3}}` |
| `cast` | the same fields for other characters by name |

## What it costs on a small computer

Measured with the draft setting on a 4-core processor with 16 GB of memory and no graphics card (Linux, not Windows):
75 to 190 seconds for each redrawn panel, about 20 to 25 minutes for nine panels with staging and page layout.
Larger SDXL models were not used: they need more than 16 GB here (NEXT_STEPS.md lists the models to install).
Windows 11 with integrated graphics has not been tried yet.
