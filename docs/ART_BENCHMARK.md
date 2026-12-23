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

Not judged yet: the over-the-shoulder, extreme close-up and high-angle shots as drawings, a full nine-panel manga and
manhwa run with one version, and the before/after comparison with the reference images. Known fault: "arms crossed"
comes out as clasped hands in the 3D guide.
