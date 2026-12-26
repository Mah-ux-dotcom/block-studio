"""The proportions of the megalodon, shared by shark.py (sculpts it) and film.py (moves and paints it)."""
import math

import numpy as np
from scipy.interpolate import PchipInterpolator as Pchip

L = 16.0
X = [0, .06, .25, .6, 1.0, 1.6, 2.4, 3.4, 4.6, 5.8, 7.2, 9.0, 11, 12.6, 13.8, 14.6, 15.3]
TOP = [.02, .13, .29, .49, .66, .88, 1.12, 1.40, 1.68, 1.80, 1.72, 1.36, .84, .48, .30, .20, .03]
BOT = [.02, .13, .29, .52, .76, 1.02, 1.26, 1.48, 1.66, 1.72, 1.60, 1.18, .66, .37, .25, .17, .03]
WID = [.02, .14, .33, .57, .80, 1.08, 1.37, 1.60, 1.75, 1.77, 1.62, 1.18, .64, .37, .27, .15, .03]
_q = np.sqrt(np.array(X))
top, bot, wid = (Pchip(_q, v) for v in (TOP, BOT, WID))
MID = Pchip([-1, 0, .3, .7, 1.1, 1.8, 2.7, 4, 17], [.06, .03, -.13, -.27, -.36, -.45, -.62, -.75, -.75])
CORNER, JAW_C, JAW_R = 2.72, 1.80, .72
HINGE = (3.05, -.52)
SHUT = .10  # the jaw is sculpted this many radians open


def lips(x):
    """half the height of the gap between the lips, as sculpted"""
    return .105 * np.clip((CORNER - x) / 1.6, 0, 1.2) ** .8


def prof(f, x):
    return f(np.sqrt(np.clip(x, 0, 15.3)))


def skin_y(x):
    """half width of the head at the height of the mouth"""
    return prof(wid, x) * np.sqrt(np.clip(1 - (MID(x) / prof(bot, x)) ** 2, .02, 1))


def arch(inset, n=400):
    """the U of the jaw seen from below, from one mouth corner to the other"""
    a = np.linspace(0, math.pi / 2, n)
    x1 = JAW_C - (JAW_R - inset) * np.cos(a)
    y1 = (skin_y(np.full(n, JAW_C)) - inset) * np.sin(a)
    x2 = np.linspace(JAW_C, CORNER + .03, n)[1:]
    x, y = np.r_[x1, x2], np.r_[y1, skin_y(x2) - inset]
    return np.r_[x[::-1], x[1:]], np.r_[-y[::-1], y[1:]]
