import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import ink_logic as IL  # noqa: E402


def lit_figure():
    """A lit disc on black with a drawn crease across it and a hard shadow on one side."""
    h, w = 1600, 1200  # panel-sized: the thresholds are tuned in pixels of a full panel
    yy, xx = np.mgrid[0:h, 0:w]
    img = np.zeros((h, w, 3), np.float32)
    disc = (xx - 600) ** 2 + (yy - 800) ** 2 < 440 ** 2
    img[disc] = 0.75
    img[disc & (xx > 680)] = 0.35            # the shadow side
    img[disc & (abs(yy - 800) < 3) & (xx < 640)] = 0.2   # a drawn crease in the light
    img[20:23, 20:23] = 0.9                  # a speck
    return img, disc


def test_ink_traces_outline_crease_and_the_shadow_edge():
    img, disc = lit_figure()
    cov = IL.extract_ink(img) > 0.3
    assert cov[797:804, 400].any()           # the crease
    assert cov[800, 150:170].any()           # the outline at the disc's left edge
    assert cov[600, 670:690].any()           # the light-to-shadow step
    assert not cov[700, 240:380].any()       # flat light above the crease, inside the outline, stays clean


def test_ink_leaves_the_black_backdrop_and_specks_empty():
    img, _ = lit_figure()
    cov = IL.extract_ink(img) > 0.3
    assert not cov[:60, :60].any()
    assert not cov[1400:, :].any()


def test_layers_are_black_ink():
    cov = np.array([[0.0, 1.0]], np.float32)
    assert IL.ink_layer(cov)[0, 1, 3] == 1 and IL.ink_layer(cov)[0, 0, 3] == 0
    assert IL.ink_on_paper(cov)[0, 0, 0] == 1 and IL.ink_on_paper(cov)[0, 1, 0] == 0


def test_drawing_ink_finds_lines_in_dark_cloth_on_a_dark_backdrop():
    h, w = 1600, 1000
    img = np.full((h, w, 3), 0.10, np.float32)          # near-black backdrop
    img[300:1500, 300:700] = 0.16                        # dark trousers, barely lighter
    img[300:1500, 498:503] = 0.05                        # a fold drawn in the trousers
    cov = IL.ink_drawing(img) > 0.5
    assert cov[900, 490:510].any()                       # the fold
    assert cov[900, 285:315].any()                       # the trousers' edge
    assert not cov[100:250, :].any()                     # the backdrop stays empty
