# Legend film scripts

Each 2D paper-puppet legend film reads its narration from one plain-text file here,
named after the film: `<id>.txt`. One line per scene, in scene order — blank lines are
skipped. The storyteller voice (the `legend.voice` step) reads the whole script in one
steady narrator and times each scene to its spoken sentences; the renderer (`legend.render`)
then draws the scenes to match.

The narration text is yours to write or edit; it is not shipped in the repo. Put a file
here (or point the 2D Paper-Puppet Studio's "Film scripts folder" at your own folder) before
you plan a film.

| id            | film                        | scenes |
|---------------|-----------------------------|:------:|
| mercy_brown   | Mercy Brown                 |   9    |
| gevaudan      | The Beast of Gévaudan       |   9    |
| nang_nak      | Nang Nak                    |   9    |
| kuchisake     | The Slit-Mouthed Woman      |   9    |
| wagadu        | Wagadu and the Serpent Bida |   9    |
| pied_piper    | The Pied Piper of Hamelin   |   19   |

Example (`mercy_brown.txt`, first lines — one line per scene):

    In the winter of 1892, a sickness crept through the town of Exeter, Rhode Island.
    First the mother, Mary, grew pale and thin, and then she was gone.
    ...

The line count should match the film's scene count above.
