# Art benchmark log

What was tried to make the drawings look drawn, and what a person looking at the pictures saw. Tests passing says
nothing about drawing quality, so every verdict here comes from comparing images side by side.

Run it: `npx tsx scripts/artbench.ts <run> <manhwa|manga> [build] [scene] [redraw] [compose]`. Cast, shots and
seeds are fixed in `scripts/artbench.json`, so two runs differ only by the change being tested.

| Change | Verdict | Kept |
| --- | --- | --- |
| Acting in the 3D guide (expressions, poses, gaze, a face per character) | The largest gain. Before, smirk, anger and calm were one blank face and the back view was drawn from the front | yes |
| Second pass on the head | Rescues small faces in full-body shots; a modest gain in close-ups | yes |
| See-through hair cards, brows and lashes in the guide | Removes the black "helmet" and side flap; the redraw then draws real strands | yes |
| Age words and matching negatives | A 27-year-old no longer gets an old man's forehead and stubble | yes |
| Straight necklines and hems in the guide | The invented high collar becomes a T-shirt neck | yes |
| Stricter lines for wide and full figures (`LINE_HOLD`) | The redraw follows the raised fist instead of turning it into smoke; the fist is still a little pale | yes |
| Redrawing from the full 3D render instead of flat colours | Slightly better hair sheen, but a grey shirt and invented buttons | no |
| MeinaMix V12 | Flatter shirt, near-solid hair, invented buttons; no better than V10 | no |
| SpiritMix DeepLine | Cleaner cel look but coarse faces and thick brows | no |
| Strong ink pass (every line widened to black) | Harmful on good drawings: broken, blotchy lines and lost hair strands | no |
| Gentle ink pass (lines deepened by their own contrast, weight on the silhouette only) | Clean tapers, firmer outline, strands kept | yes |
| Haircuts picked by chance: quiff and fringe only | Judged on the 3D guide: both show the eyes and a natural hairline. Slick bared the forehead (the drawings looked balding), side covered an eye like a helmet. In the drawings: fuller hair, loose strands, no high forehead | yes |
| Manga: the cast's 3D outline left out beside a redrawn face | It showed as a second chin in profile. Gone, but scraps of the room still clung to the face | yes |
| Manga: focus lines only for strong feelings | They stood behind every close-up, calm ones too. Now only behind the angry one | yes |
| Manga close-ups drawn on blank paper instead of in the 3D room | The scraps are gone; the profile and the calm faces stand clean on the page | yes |
| Garments pinned to one cut (tags, and a collar on shirts in the guide) | The bare neckline had turned shirts into a loose sheet. Now the same collared, buttoned shirt in every manhwa panel, and a zipped jacket. The tank top still slips off one shoulder in the close-up | yes |
| Face pass kept to the head on whole figures | It had painted over a raised fist beside the face; both fists are there now, one still a little pale in colour | yes |
| Wider lens for whole figures in landscape panels | Head and feet were cut off; the whole pose fits | yes |
| Manga whole figures outlined with Blender's lines, faces excepted | A white shirt no longer melts into a white wall | yes |
| Manhwa rooms as flat colour with ink edges (`painted_room`) instead of a blur | Reads as a drawn background, not a 3D render, and the hair strands lie cleanly over it | yes |
| 3D shadow laid over the redrawn face | Looks like bruises: the drawn face does not sit exactly on the 3D one | no |

First full nine-panel run against the baseline: expressions now differ, and the back view is a back view.
Over-the-shoulder, extreme close-up, high angle and crossed arms all came out as proper drawings.
Still behind the references: bolder light and shadow on faces, hair in clear flowing strands from every angle, and
small clothing details in manga close-ups (an invented choker or lace collar).

## The selectable art directions

One portrait each (same face, same seed), looked at side by side:

- `action_ink`: warm colour, solid blacks. The default for manhwa and the only one run on all nine panels.
- `soft_drama`: paler and calmer, but close to `action_ink`; the difference is colour more than drawing.
- `noir_wash`: grey, with the richest hair strands. Closest to the monochrome references. The half-black face its prompt asks for does not appear.
- `seinen_ink`: the manga default, run on all nine panels.
- `fine_pen`: mostly white, thin line, hair in grey tone. Clearly different; clothes are only hinted at.
