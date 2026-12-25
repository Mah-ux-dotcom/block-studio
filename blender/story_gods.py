"""The places and magic of stories about gods: a golden temple, heaven, a bakery, a cellar, ashes; and the effects that go with them.

World mixes these in. Effects are small shared objects moved by plain functions of time, so any frame can be rendered on its own.
"""
from __future__ import annotations

import math
import random

import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

from story_kit import Parts, disc, link, round_tree, set_halo

GOLD = (1.0, 0.74, 0.22)
WARM = (1.0, 0.86, 0.50)


class Gods:
    # ------------------------------------------------------------ places
    def _temple(self):
        """A white and gold temple at the top of wide steps, with an enormous statue of its god."""
        from story_sets import Place
        K, r, p = self.K, random.Random(5), Parts()
        marble, gold = K.flat((0.93, 0.90, 0.85), 0.35, "noise", 0.9, 0.10), K.flat(GOLD, 0.22)
        paving, red = K.flat((0.80, 0.75, 0.68), 0.85, "brick", 0.55), K.flat((0.62, 0.08, 0.12), 0.8)
        p.box((0, 30, -0.3), (260, 260, 0.5), self.grass).box((0, -14, -0.03), (17, 46, 0.1), paving)
        for k in range(12):
            p.box((0, 9 + k * 0.4 + 12, 0.1 + k * 0.2), (15 - k * 0.25, 24, 0.2), marble)
            p.box((0, 9 + k * 0.4 - 0.004, 0.115 + k * 0.2), (3.0, 0.03, 0.2), red).box((0, 9.2 + k * 0.4, 0.205 + k * 0.2), (3.0, 0.4, 0.012), red)
        top = 2.4
        p.box((0, 19, top + 0.02), (3.0, 11, 0.02), red)
        for s in (-1, 1):
            for k, y in enumerate((14.6, 18.2, 21.8, 25.4)):
                x = s * 5.2
                p.box((x, y, top + 0.2), (1.5, 1.5, 0.4), gold, bevel=0.04).cyl((x, y, top + 4.4), 0.52, 8.0, marble, r2=0.45, seg=28).box((x, y, top + 8.55), (1.5, 1.5, 0.4), gold, bevel=0.04)
                for q in range(10):
                    a = q * math.tau / 10
                    p.cyl((x + math.cos(a) * 0.49, y + math.sin(a) * 0.49, top + 4.4), 0.06, 7.8, marble, seg=8)
            p.box((s * 7.3, 13.4, 1.2), (0.9, 5, 2.4), marble, bevel=0.03).box((s * 7.3, 11.6, 2.5), (1.3, 1.3, 0.24), gold, bevel=0.03)
            p.cyl((s * 7.3, 11.6, 3.0), 0.3, 0.8, gold, r2=0.55, seg=24)
            for q in range(5):
                a = q * math.tau / 5
                p.ball((s * 7.3 + math.cos(a) * 0.22, 11.6 + math.sin(a) * 0.22, 3.62), 0.22, K.glow("Brazier", (1.0, 0.50, 0.12), 5), (0.8, 0.8, 1.7), 2)
        p.box((0, 20, top + 9.0), (13.2, 13.4, 0.6), marble).box((0, 13.4, top + 9.0), (13.4, 0.2, 0.25), gold).prism((0, 20, top + 9.3), (13.4, 13.6, 2.6), marble)
        p.cyl((0, 13.2, top + 10.1), 0.75, 0.2, gold, (90, 0, 0), seg=40)
        for q in range(12):
            a = q * math.tau / 12
            p.box((math.sin(a) * 1.05, 13.2, top + 10.1 + math.cos(a) * 0.72), (0.09, 0.1, 0.4), gold, (0, math.degrees(a), 0))
        # the statue sits inside, a sun behind its head
        y, z = 23.0, top
        p.box((0, y, z + 0.7), (4.4, 3.4, 1.4), marble, bevel=0.05).box((0, y + 0.4, z + 2.4), (3.0, 1.8, 2.0), gold, bevel=0.1).box((0, y + 0.5, z + 4.4), (2.6, 1.3, 2.3), gold, bevel=0.12)
        for s in (-1, 1):
            p.box((s * 0.75, y - 1.0, z + 2.6), (1.1, 1.9, 1.0), gold, bevel=0.1).box((s * 0.75, y - 1.75, z + 1.9), (1.0, 0.7, 2.0), gold, bevel=0.1)
            p.box((s * 1.75, y + 0.4, z + 4.4), (0.9, 1.0, 2.1), gold, bevel=0.1).box((s * 1.75, y - 0.5, z + 3.4), (0.8, 1.9, 0.7), gold, bevel=0.1)
        p.box((0, y + 0.35, z + 6.35), (1.7, 1.55, 1.6), gold, bevel=0.2)
        dark = K.flat((0.35, 0.18, 0.06), 0.4)
        for s in (-1, 1):
            p.ball((s * 0.38, y - 0.43, z + 6.45), 0.17, K.glow("StatueEye", (1.0, 0.55, 0.15), 1.0), (1.2, 0.35, 0.8), 3).box((s * 0.38, y - 0.46, z + 6.75), (0.5, 0.1, 0.1), dark, (0, -s * 14, 0))
        p.box((0, y - 0.45, z + 5.95), (0.6, 0.06, 0.07), dark)
        p.cyl((0, y + 1.35, z + 6.5), 1.9, 0.16, K.glow("SunDisc", (1.0, 0.80, 0.35), 1.4), (90, 0, 0), seg=48)
        for q in range(20):
            a = q * math.tau / 20
            p.box((math.sin(a) * 2.35, y + 1.35, z + 6.5 + math.cos(a) * 2.35), (0.16, 0.12, 0.9 if q % 2 else 0.6), gold, (0, math.degrees(a), 0))
        p.build("Temple")
        t = Parts()
        for s in (-1, 1):
            for k in range(7):
                round_tree(K, t, s * r.uniform(11.5, 13.5), -26 + k * 6.2, r.uniform(1.1, 1.4), r)
            for k in range(4):  # banners along the square
                x, y = s * 8.3, -18 + k * 7
                t.cyl((x, y, 2.6), 0.07, 5.2, gold, seg=12).box((x - s * 0.55, y, 4.0), (1.0, 0.04, 2.0), red).cyl((x - s * 0.55, y - 0.04, 4.2), 0.27, 0.03, gold, (90, 0, 0), seg=24)
        for _ in range(26):  # hills behind
            x, y, k = r.uniform(-90, 90), r.uniform(60, 110), r.uniform(9, 20)
            t.ball((x, y, -k * 0.35), k, K.flat((0.30, 0.52, 0.26), 0.95), (1.6, 1, 0.8), 3)
        t.build("TempleTrees")
        for s in (-1, 1):
            self._lamp("BrazierLight", (s * 6.6, 10.6, 3.9), 420, (1.0, 0.55, 0.22))["keep"] = True
        self._lamp("StatueLight", (0, 17.0, 5.0), 700, (1.0, 0.78, 0.42))["keep"] = True
        self.places["temple"] = Place((0, 7.0, 0.02), 0, 9, 8, 0, [((2.6, -23, 3.0), (1.6, -18.5, 3.4), (0, 18, 5.2), 27), ((-3.4, -13.5, 1.5), (-2.6, -10.5, 1.9), (0.4, 16, 5.0), 27), ((0.7, 11.8, 4.2), (0.35, 15.0, 6.4), (0, 22.6, 8.6), 32), ((1.2, 8.0, 2.7), (0.6, 5.6, 2.5), (0, -9, 0.3), 30)])

    def worshippers(self, rise=0.0):
        """Where the crowd is before the temple, facing it. rise 0: on their knees, 1: on their feet."""
        r, out = random.Random(9), []
        for k in range(150):
            x, y = -6.4 + 0.98 * (k % 14) + r.uniform(-0.2, 0.2), 3.2 - 1.5 * (k // 14) + r.uniform(-0.3, 0.3)
            up = max(0.0, min(1.0, rise * 2.6 - 1.6 * r.random()))
            if abs(x) > 0.9:
                out.append((x, y, -0.40 * (1 - up * up * (3 - 2 * up)) + 0.02, 180))
        return out

    def _heavens(self):
        """Above the clouds: a golden gate and white columns."""
        from story_sets import Place
        K, r, p = self.K, random.Random(2), Parts()
        cloud, gold, marble = K.flat((0.98, 0.97, 1.0), 0.95), K.flat(GOLD, 0.22), K.flat((0.95, 0.93, 0.90), 0.35)
        for _ in range(420):
            d = r.uniform(0, 1) ** 0.7 * 60
            a = r.uniform(0, math.tau)
            x, y = d * math.cos(a), 12 + d * math.sin(a)
            k = r.uniform(1.0, 2.0) * (1 + d / 22)
            p.ball((x, y, -k * 0.72 - 0.05), k, cloud, (1.25, 1.1, 0.72), 3)
        for _ in range(16):
            x, y, k = r.choice((-1, 1)) * r.uniform(10, 34), r.uniform(24, 60), r.uniform(1.6, 4)
            for q in range(4):
                p.ball((x + q * k * 0.9, y, 6 + r.uniform(0, 9)), k * r.uniform(0.7, 1.1), cloud, (1.2, 1, 0.7), 3)
        for s in (-1, 1):
            p.cyl((s * 3.1, 9, 3.4), 0.48, 7.0, marble, r2=0.42, seg=28).box((s * 3.1, 9, 7.0), (1.4, 1.4, 0.35), gold, bevel=0.04).box((s * 3.1, 9, 0.1), (1.5, 1.5, 0.5), gold, bevel=0.04).ball((s * 3.1, 9, 7.6), 0.42, gold)
            for k in range(7):
                x, h = s * (0.22 + k * 0.38), 5.4 - 0.12 * k * k * 0.6
                p.cyl((x, 9, h / 2), 0.045, h, gold, seg=10).ball((x, 9, h + 0.06), 0.1, gold, (0.8, 0.8, 1.5), 2)
            p.box((s * 1.4, 9, 1.0), (2.6, 0.08, 0.1), gold).box((s * 1.4, 9, 3.6), (2.6, 0.08, 0.1), gold)
            for k in range(3):
                p.cyl((s * (7 + k * 4.2), 11 + k * 2, 2.6), 0.42, 6.2, marble, r2=0.36, seg=24).box((s * (7 + k * 4.2), 11 + k * 2, 5.8), (1.2, 1.2, 0.3), gold, bevel=0.03)
        p.cyl((0, 9, 4.4), 0.72, 0.12, gold, (90, 0, 0), seg=36)
        p.build("Heavens")
        self.places["heavens"] = Place((0, 0, 0.0), 0, 8, 5, 0, [((1.6, -8, 1.8), (1.0, -6.4, 2.0), (0, 9, 3.6), 27)])

    def _bakery(self):
        """A small warm bakery, loaves everywhere, the window on the right."""
        from story_sets import Place
        K, r, p = self.K, random.Random(6), Parts()
        wood, pale, iron = K.flat((0.55, 0.34, 0.20), 0.6, "planks", 1.3), K.flat((0.80, 0.58, 0.36), 0.6, "planks", 1.2), K.flat((0.16, 0.16, 0.18), 0.4)
        crust = [K.flat(c, 0.65) for c in ((0.86, 0.55, 0.24), (0.76, 0.42, 0.17), (0.94, 0.70, 0.36))]
        self._room(p, 6.4, 2.9, 3.2, K.flat((0.96, 0.84, 0.66), 0.85), K.flat((0.70, 0.40, 0.28), 0.6, "brick", 0.8), (0.55, 0.34, 0.20))
        p.box((0, 2.84, 0.55), (6.4, 0.06, 1.1), wood)
        # brick oven with a fire in it
        brick = K.flat((0.70, 0.36, 0.27), 0.85, "brick", 2.2)
        p.box((-2.1, 2.3, 1.1), (1.7, 1.2, 2.2), brick, bevel=0.03).box((-2.1, 2.45, 2.7), (0.9, 0.8, 1.1), brick).box((-2.1, 1.68, 1.12), (0.95, 0.05, 0.72), iron, bevel=0.02).box((-2.1, 1.655, 1.10), (0.80, 0.03, 0.55), K.glow("OvenFire", (1.0, 0.42, 0.10), 3.0))
        for k in range(3):
            p.ball((-2.32 + k * 0.22, 1.63, 0.98), 0.09, K.glow("OvenFlame", (1.0, 0.78, 0.25), 5), (0.7, 0.3, 1.6), 2)
        # shelves of bread
        for row, z in enumerate((1.35, 1.92, 2.49)):
            p.box((0.35, 2.66, z), (2.7, 0.42, 0.06), pale)
            for k in range(8):
                x = -0.80 + k * 0.33
                c = crust[r.randrange(3)]
                if (k + row) % 3 == 0:
                    p.ball((x, 2.62, z + 0.13), 0.15, c, (1, 1, 0.75), 3).box((x, 2.52, z + 0.225), (0.14, 0.02, 0.012), crust[2], (0, 0, 20))
                elif (k + row) % 3 == 1:
                    p.ball((x, 2.62, z + 0.12), 0.12, c, (0.75, 1.5, 0.8), 3)
                else:
                    p.box((x, 2.62, z + 0.13), (0.22, 0.32, 0.19), c, bevel=0.06)
        for x in (-0.98, 1.68):
            p.box((x, 2.66, 1.7), (0.07, 0.42, 1.9), wood)
        # window with a sill, small bunting
        p.box((2.45, 2.86, 1.85), (1.15, 0.06, 1.15), K.glow("Window", (1, 0.9, 0.7), 1.0))
        for a, b in (((2.45, 2.82, 1.85), (0.05, 0.05, 1.15)), ((2.45, 2.82, 1.85), (1.15, 0.05, 0.05)), ((2.45, 2.80, 1.24), (1.35, 0.22, 0.07)), ((2.45, 2.80, 2.46), (1.35, 0.12, 0.09)), ((1.84, 2.80, 1.85), (0.09, 0.12, 1.25)), ((3.06, 2.80, 1.85), (0.09, 0.12, 1.25))):
            p.box(a, b, wood)
        flags = ((0.92, 0.32, 0.30), (0.98, 0.78, 0.28), (0.32, 0.66, 0.72), (0.98, 0.95, 0.90))
        for k in range(17):
            x = -3.0 + k * 0.375
            sag = 0.16 * math.sin((k % 6) / 6 * math.pi)
            p.box((x, 2.0, 2.98 - sag), (0.22, 0.015, 0.22), K.flat(flags[k % 4]), (0, 45, 0))
        # the counter stands at the side, so that people can stand in the middle
        p.box((2.55, 0.9, 0.48), (0.9, 2.4, 0.96), wood, bevel=0.02).box((2.55, 0.9, 1.0), (1.05, 2.55, 0.07), pale, bevel=0.015)
        for k in range(4):
            p.ball((2.45, 0.05 + k * 0.52, 1.12), 0.16, crust[k % 3], (1, 1.1, 0.7), 3)
        p.cyl((-2.85, 0.7, 0.32), 0.33, 0.64, K.flat((0.88, 0.80, 0.66), 0.9), r2=0.30, seg=20).ball((-2.85, 0.7, 0.66), 0.28, K.flat((0.97, 0.96, 0.93), 0.9), (1, 1, 0.4), 3)
        p.build("Bakery")
        self._lamp("BakeryLamp", (0.3, -2.0, 2.1), 330, (1.0, 0.86, 0.64)), self._lamp("OvenLight", (-2.0, 1.1, 1.1), 60, (1.0, 0.50, 0.18))
        self.places["bakery"] = Place((0.1, 0.3, 0.0), 0, 4.8, 1.0, 0, [((0.6, -3.6, 1.6), (0.3, -2.8, 1.6), (0, 2.6, 1.6), 25), ((0.3, -1.2, 1.7), (0.75, -0.7, 1.75), (2.3, 2.8, 1.85), 28)])

    def _cellar(self):
        """Stone room under the bakery; red light falls through the trapdoor."""
        from story_sets import Place
        K, p = self.K, Parts()
        stone, wood = K.flat((0.42, 0.40, 0.44), 0.95, "brick", 1.1), K.flat((0.42, 0.28, 0.18), 0.8, "planks", 1.4)
        self._room(p, 5.6, 2.4, 2.9, stone, K.flat((0.33, 0.31, 0.33), 0.95, "noise", 2, 0.3), (0.28, 0.26, 0.28))
        for k in range(7):
            p.box((1.9, 0.5 + k * 0.27, 0.12 + k * 0.36), (1.2, 0.3, 0.09), wood)
        p.box((1.9, 2.36, 2.35), (1.25, 0.05, 1.05), K.glow("Trapdoor", (1.0, 0.24, 0.10), 2.0))
        for x, z in ((-2.2, 0.36), (-1.5, 0.36), (-1.85, 1.02)):
            p.cyl((x, 1.75, z), 0.34, 0.62, wood, (90, 0, 0), seg=24)
            for y in (1.52, 1.98):
                p.cyl((x, y, z), 0.355, 0.05, K.flat((0.2, 0.2, 0.22), 0.4), (90, 0, 0), seg=24)
        for k in range(3):
            p.ball((-0.6 + k * 0.42, 1.95, 0.24), 0.27, K.flat((0.80, 0.70, 0.52), 0.95), (1, 0.8, 0.95), 3)
        p.build("Cellar")
        for o in (self._lamp("CellarRed", (1.6, 1.1, 2.4), 60, (1.0, 0.28, 0.14)), self._lamp("CellarCandle", (-1.8, -0.9, 1.7), 26, (1.0, 0.72, 0.42))):
            o["keep"] = True
        self.places["cellar"] = Place((-0.2, -0.1, 0.0), 0, 4.0, 0.6, 0, [((0.6, -3.0, 1.5), (0.4, -2.4, 1.5), (0, 2.2, 1.3), 26)])

    def _ashes(self):
        """What is left of the bakery the morning after."""
        from story_sets import Place
        K, r, p = self.K, random.Random(14), Parts()
        ash, coal = K.flat((0.46, 0.45, 0.47), 1.0, "noise", 0.9, 0.35), K.flat((0.10, 0.09, 0.09), 0.95, "noise", 5, 0.4)
        brick = K.flat((0.46, 0.30, 0.26), 0.95, "brick", 1.6)
        p.box((0, 30, -0.3), (240, 240, 0.6), ash)
        for _ in range(120):
            x, y = r.uniform(-9, 9), r.uniform(-7, 13)
            if abs(x) > 1.3 or y > 1.6:
                p.ball((x, y, -0.06), r.uniform(0.2, 0.75), ash, (1.3, 1, 0.42), 2)
        p.box((-2.6, 4.4, 1.3), (1.9, 1.3, 2.6), brick).box((-2.6, 4.5, 3.4), (1.0, 0.8, 1.8), brick).box((-2.6, 3.72, 1.2), (0.95, 0.05, 0.72), coal)
        for x, y, h, a in ((-4.6, 5.6, 2.6, 6), (-0.4, 6.2, 3.4, -8), (2.2, 5.4, 2.2, 12), (4.4, 6.0, 3.0, -5), (3.3, 2.8, 1.5, 20)):
            p.box((x, y, h / 2), (0.24, 0.24, h), coal, (0, a, 0))
        for x, y, z, l, a, b in ((0.8, 5.8, 2.2, 4.0, 24, 10), (-1.0, 4.6, 0.4, 3.0, 6, 50), (3.0, 4.2, 0.7, 3.2, -22, -30), (1.8, 6.8, 1.5, 3.4, -38, 5), (-4.4, 3.0, 0.3, 2.4, 9, 70)):
            p.box((x, y, z), (l, 0.22, 0.22), coal, (0, a, b))
        for s, w in ((-1, 2.6), (1, 1.7)):  # broken walls
            for k in range(int(w / 0.42)):
                h = max(0.3, 1.7 - 0.42 * k + r.uniform(-0.2, 0.2))
                p.box((s * (5.4 - k * 0.42), 7.0, h / 2), (0.42, 0.3, h), brick)
        q = K.flat((0.36, 0.26, 0.20), 0.9, "planks", 1.5)  # the sign fell down
        p.box((1.75, 1.9, 0.42), (1.7, 0.09, 0.5), q, (-22, -9, -12)).text("BAKERY", (1.74, 1.83, 0.45), 0.34, K.flat((0.88, 0.76, 0.55), 0.8), (68, -9, -12))
        for _ in range(46):
            x, y = r.uniform(-5.5, 5.5), r.uniform(1.8, 7.0)
            p.ball((x, y, r.uniform(0.02, 0.2)), r.uniform(0.02, 0.05), K.glow("Cinder", (1.0, 0.34, 0.08), 3.5), sub=1)
        for _ in range(70):  # leafless trunks
            x, y, h = r.uniform(-55, 55), r.uniform(22, 60), r.uniform(3, 7)
            p.cyl((x, y, h / 2), 0.17, h, coal, (r.uniform(-7, 7), r.uniform(-7, 7), 0), r2=0.05, seg=7)
            p.cyl((x + 0.4, y, h * 0.7), 0.07, h * 0.4, coal, (0, 38, 0), r2=0.02, seg=6)
        p.build("Ashes")
        self.places["ashes"] = Place((0, 0, 0.02), 0, 8, 4, 0, [((2.2, -7.6, 1.5), (1.3, -5.6, 1.4), (0, 5, 1.5), 27)])

    # ------------------------------------------------------------ magic
    def make_magic(self, wanted):
        """Prepare the objects the wanted effects need."""
        K = self.K
        self.fx, self.fx_size = {}, {}

        def pool(name, count, build):
            first = build()
            objs = [first] + [link(bpy.data.objects.new(name, first.data)) for _ in range(count - 1)]
            for o in objs:
                o.hide_render, o.visible_shadow = True, False
            self.fx[name] = objs
            self.fx_size[name] = first.scale.x

        def ball(name, r, colour, power, size=(1, 1, 1)):
            return lambda: Parts().ball((0, 0, 0), r, K.glow(name, colour, power), size, 2).build(name)
        if wanted & {"souls", "burst", "return", "few"}:
            pool("Soul", 70, ball("Soul", 0.075, (1.0, 0.86, 0.45), 4.5))
            pool("SoulGlow", 70, lambda: self._glow_disc("SoulGlow", 0.30, WARM, 0.9))
        if wanted & {"embers", "fire", "caught", "sunball"}:
            pool("Ember", 90, ball("Ember", 0.020, (1.0, 0.42, 0.10), 6))
        if "fire" in wanted:
            pool("Fire", 26, lambda: self._flame())
            self.fx["FireLight"] = []
            for k in range(2):
                o = self._lamp("FireLight", (0, 0, 1), 200, (1.0, 0.42, 0.12))
                o.hide_render = True
                self.fx["FireLight"].append(o)
        if wanted & {"halos", "three"}:
            pool("Ring", 120, lambda: ring_mesh(K, "Ring", 0.26, 0.040, K.glow("RingGlow", (1.0, 0.84, 0.42), 3.4)))
            pool("RingGlow2", 120, lambda: self._glow_disc("RingHaze", 0.55, WARM, 0.55))
        if wanted & {"sunball", "caught"}:
            pool("Sun", 1, ball("SunBall", 0.55, (1.0, 0.72, 0.25), 6))
            pool("SunGlow", 1, lambda: self._glow_disc("SunGlow", 1.9, (1.0, 0.55, 0.16), 1.3))
            o = self._lamp("SunLight", (0, 0, 1), 600, (1.0, 0.62, 0.25))
            o.hide_render = True
            self.fx["SunLight"] = [o]
        if "crack" in wanted:
            pool("Shard", 60, lambda: Parts().box((0, 0, 0), (0.13, 0.02, 0.10), K.flat(GOLD, 0.2), (0, 24, 0)).box((0.03, 0, 0.03), (0.07, 0.02, 0.12), K.flat(GOLD, 0.2), (0, -30, 0)).build("Shard"))

    def _glow_disc(self, name, r, colour, power):
        o = disc(name, self.K.halo(name), r)
        set_halo(o, colour, power)
        return o

    def _flame(self):
        p, K = Parts(), self.K
        p.ball((0, 0, 0.28), 0.26, K.glow("Flame1", (1.0, 0.30, 0.06), 2.6), (1, 1, 1.25), 3).cyl((0, 0, 0.78), 0.20, 0.75, K.glow("Flame1", (1.0, 0.30, 0.06), 2.6), r2=0.01, seg=16)
        p.ball((0.02, -0.12, 0.22), 0.19, K.glow("Flame2", (1.0, 0.68, 0.16), 4.2), (1, 1, 1.2), 3).cyl((0.02, -0.12, 0.56), 0.13, 0.45, K.glow("Flame2", (1.0, 0.68, 0.16), 4.2), r2=0.01, seg=14)
        return p.build("Fire")

    def magic_off(self):
        for objs in getattr(self, "fx", {}).values():
            for o in objs:
                if not o.hide_render:
                    o.hide_render = True

    def _spot(self, name, i, at, scale=1.0, turn=None):
        o = self.fx[name][i]
        k = self.fx_size.get(name, 1.0)
        o.location, o.scale = at, (scale * k,) * 3 if isinstance(scale, (int, float)) else scale
        if turn is not None:
            o.rotation_euler = turn
        if o.hide_render:
            o.hide_render = False
        return o

    def _soul(self, i, at, k=1.0):
        self._spot("Soul", i, at, k), self._spot("SoulGlow", i, at, k, self.cam.rotation_euler)

    def magic_now(self, names, place, t, u, people, talking=0.0):
        """Set every effect of this moment. people: [(position of the feet, height, heading)] of who is in the picture."""
        cam = self.cam
        rot = cam.rotation_euler.to_matrix()
        ahead, right, up = rot @ Vector((0, 0, -1)), rot @ Vector((1, 0, 0)), rot @ Vector((0, 1, 0))
        flat = Vector((ahead.x, ahead.y, 0)).normalized()
        feet = people[0][0] if people else place.world(0, 0)
        tall = people[0][1] if people else 1.4
        r = random.Random(77)
        if "souls" in names:  # out of the chests of the crowd and up to the statue
            spots, goal = self.worshippers(), Vector((0, 21.0, 8.6))
            for i in range(70):
                x, y, z, _ = spots[(i * 11) % len(spots)]
                k = (t * 0.30 + r.random()) % 1
                a = Vector((x, y - 0.3, 0.75))
                m = a.lerp(goal, k * k)
                m.z += 1.5 * math.sin(math.pi * k) * (0.6 + 0.8 * r.random())
                m.x += 0.25 * math.sin(t * 2 + i)
                self._soul(i, m, min(1, k * 8) * (1.15 - 0.4 * k))
        if "return" in names:  # and back again
            spots = self.worshippers()
            for i in range(70):
                x, y, z, _ = spots[(i * 11) % len(spots)]
                k = max(0.0, min(1.0, u * 1.9 - 0.9 * r.random()))
                m = Vector((r.uniform(-4, 4), 9, 6 + r.uniform(-1, 2))).lerp(Vector((x, y + 0.2, 1.1)), k * (2 - k))
                self._soul(i, m, 1.0 if k < 0.98 else 0.55)
        if "few" in names:
            for i in range(26):
                a = i * 2.4 + t * 0.5
                d = 0.8 + 1.5 * r.random()
                self._soul(i, feet + Vector((math.cos(a) * d, 0.7 + math.sin(a) * d * 0.6, 0.35 + (0.25 * t + 2.3 * r.random()) % 2.3)), 0.45 + 0.35 * r.random())
        if "burst" in names:
            for i in range(70):
                a, e = r.uniform(0, math.tau), r.uniform(-0.1, 1.2)
                k = max(0.0, u * 1.5 - 0.35 * r.random())
                d = 0.3 + 6.5 * k
                self._soul(i, feet + Vector((math.cos(a) * math.cos(e) * d, math.sin(a) * math.cos(e) * d * 0.7 + 0.5, tall * 0.75 + math.sin(e) * d + 0.3)), 0.7 + 0.5 * r.random())
        if {"embers", "caught", "sunball"} & set(names):
            for i in range(90):
                x, y = r.uniform(-1.6, 1.6), r.uniform(1.2, 7.0)
                z = (r.random() * 4.2 + t * (0.5 + 0.7 * r.random())) % 4.2 - 2.1
                at = cam.location + ahead * y + right * (x * (0.35 + y * 0.28) + 0.16 * math.sin(t * 1.7 + i)) + up * z * (0.4 + y * 0.2)
                self._spot("Ember", i, at, 0.35 + 0.75 * r.random())
        if "fire" in names:
            for i in range(26):
                s = -1 if i % 2 else 1
                x, y = s * r.uniform(1.3, 4.6), r.uniform(0.9, 5.0)
                k = 0.75 + 0.95 * r.random()
                f = 1 + 0.22 * math.sin(t * 13 + i * 2.1) + 0.13 * math.sin(t * 23 + i)
                base = feet + flat * y + right * x
                self._spot("Fire", i, (base.x, base.y, feet.z - 0.05), (k * (1.05 - 0.15 * f), k, k * f), (0.10 * math.sin(t * 7 + i), 0.12 * math.sin(t * 9 + i * 3), i))
            for k, o in enumerate(self.fx["FireLight"]):
                at = feet + flat * 1.3 + right * (2.0 if k else -2.0)
                self._spot("FireLight", k, (at.x, at.y, feet.z + 1.0))
                o.data.energy = 230 * (1 + 0.22 * math.sin(t * 17 + k * 2) + 0.12 * math.sin(t * 29 + k))
        if "halos" in names:  # everybody he ever threw away, row upon row behind the hero
            grow = 1.0 if t > 1.2 else min(1.0, 0.25 + t / 0.9)
            for i in range(120):
                row = i // 20
                x = (i % 20 - 9.5) * (0.62 + row * 0.13) + r.uniform(-0.2, 0.2)
                y = 1.6 + row * 1.35
                z = 0.75 + row * 0.72 + r.uniform(-0.2, 0.25) + 0.08 * math.sin(t * 1.6 + i)
                on = max(0.0, min(1.0, grow * 1.6 - 0.6 * r.random()))
                at = feet + flat * y + right * x
                at.z = feet.z + z
                if on > 0.01:
                    self._spot("Ring", i, at, on, (math.radians(24), math.radians(8 * math.sin(i)), t + i))
                    self._spot("RingGlow2", i, at, on, cam.rotation_euler)
        if "three" in names:
            for i in range(3):
                at = place.world(1.95 + i * 0.42, 2.28, 1.82 + 0.16 * (i == 1) + 0.03 * math.sin(t * 1.8 + i * 2))
                k = max(0.0, min(1.0, (u - 0.12 - i * 0.16) / 0.12))
                if k > 0.01:
                    self._spot("Ring", i, at, 0.72 * k, (math.radians(20), 0, t + i)), self._spot("RingGlow2", i, at, 0.95 * k, cam.rotation_euler)
        if "sunball" in names or "caught" in names:
            if "sunball" in names:  # gathers over his head, then comes at us
                k = max(0.0, (u - 0.55) / 0.45)
                at = Vector((feet.x, feet.y, feet.z + tall * 1.42)).lerp(cam.location + ahead * 1.6, k * k)
                size = min(1.0, 0.25 + u * 1.6)
            else:
                k = min(1.0, u / 0.22)
                at = (cam.location + ahead * 1.3 + up * 0.5).lerp(feet - flat * 0.95 * tall / 1.2 + Vector((0, 0, tall * 0.56)), k * (2 - k))
                size = 0.50 - 0.10 * k + 0.03 * math.sin(t * 20)
            self._spot("Sun", 0, at, size), self._spot("SunGlow", 0, at - ahead * 0.05, size * (1 + 0.05 * math.sin(t * 25)), cam.rotation_euler)
            self._spot("SunLight", 0, at - ahead * 0.7).data.energy = 600 if "sunball" in names else 60
        if "crack" in names:
            for i in range(60):
                start = 3.0 * r.random() ** 1.2
                k = t - start
                a, z = r.uniform(0, math.tau), r.uniform(0.15, 1.05) * tall
                w = 0.30 * tall / 1.4
                x, y = math.cos(a) * w * (1.4 if z < tall * 0.7 else 0.7), -abs(math.sin(a)) * w * 0.9 - 0.02
                if k > 0:
                    x, y, z = x * (1 + 1.6 * k), y * (1 + 2.2 * k), z + 0.9 * k - 4.9 * k * k
                    if z < 0.02:
                        z = 0.02
                at = feet + right * x + flat * -y * -1
                self._spot("Shard", i, (at.x, at.y, feet.z + z), 0.6 + 0.9 * r.random(), (5 * max(0, k) * r.random(), 6 * max(0, k) * (r.random() - 0.5), a))


def ring_mesh(K, name, r, thick, mat):
    """A halo: a glowing ring lying flat around the origin."""
    p = Parts()
    n = 24
    for k in range(n):
        a = k * math.tau / n
        p.cyl((math.cos(a) * r, math.sin(a) * r, 0), thick, math.tau * r / n * 1.12, mat, (90, 0, math.degrees(a)), seg=8)
    return p.build(name)


# every rank has a design of its own. rows: (feathers, shortest, longest, width, depth, first angle, last angle, bend, shape, bands);
# bands: ((up to this part of the feather, material), ...). arm: the curve of the wing's leading edge, in studs
DESIGNS = {
    "sparrow": {"arm": ((0.0, -0.1), (0.05, 1.6), (1.2, 2.2), (2.1, 1.5)), "edge": "b", "rows": (
        (9, 1.0, 1.7, 0.62, 0.14, -98, -40, -0.2, "round", ((0.45, "a"), (0.60, "c"), (0.80, "a"), (1, "c"))), (8, 0.75, 1.05, 0.56, 0.05, -98, -46, -0.2, "round", ((0.72, "b"), (1, "c"))), (7, 0.45, 0.62, 0.50, -0.03, -98, -50, -0.2, "round", ((1, "b"),)))},
    "swan": {"arm": ((0.0, -0.15), (0.10, 2.3), (1.4, 3.1), (2.5, 2.1)), "edge": "b", "rows": (
        (15, 1.3, 3.1, 0.42, 0.14, -96, -46, -0.45, "round", ((1, "a"),)), (13, 0.9, 1.9, 0.38, 0.06, -96, -50, -0.36, "round", ((1, "b"),)), (12, 0.5, 1.0, 0.34, -0.02, -96, -54, -0.25, "round", ((1, "b"),)))},
    "owl": {"arm": ((0.0, -0.1), (0.05, 2.2), (1.7, 3.0), (2.8, 1.9)), "edge": "c", "spots": True, "rows": (
        (11, 1.5, 2.5, 0.68, 0.14, -100, -30, -0.15, "broad", ((0.30, "a"), (0.42, "c"), (0.62, "a"), (0.74, "c"), (1, "a"))), (9, 1.0, 1.55, 0.62, 0.05, -100, -38, -0.15, "broad", ((0.80, "b"), (1, "c"))), (8, 0.55, 0.85, 0.54, -0.04, -100, -44, -0.1, "broad", ((1, "b"),)))},
    "crystal": {"arm": ((0.0, -0.1), (0.5, 1.2), (1.5, 2.6), (2.6, 3.9)), "edge": "gem", "rows": (
        (15, 1.4, 3.0, 0.66, 0.12, -92, 38, 0.0, "blade", ((0.50, "a"), (0.84, "b"), (1, "c"))), (13, 0.9, 1.6, 0.60, 0.02, -88, 30, 0.0, "blade", ((0.6, "b"), (1, "c"))))},
    "eagle": {"arm": ((0.0, -0.1), (-0.05, 2.7), (1.5, 3.8), (3.0, 3.0)), "edge": "armour", "rows": (
        (13, 1.5, 3.4, 0.50, 0.14, -98, -22, -0.30, "round", ((0.80, "a"), (1, "c"))), (11, 1.0, 1.9, 0.46, 0.05, -98, -30, -0.28, "round", ((0.84, "b"), (1, "c"))), (9, 0.6, 1.0, 0.42, -0.04, -98, -38, -0.2, "round", ((1, "b"),)))},
    "flame": {"arm": ((0.0, -0.1), (0.1, 2.0), (1.3, 3.0), (2.5, 2.8)), "edge": "c", "rows": (
        (12, 1.3, 3.3, 0.62, 0.14, -100, 24, 0.55, "flame", ((0.35, "a"), (0.70, "b"), (1, "c"))), (10, 0.9, 1.9, 0.54, 0.04, -100, 16, 0.5, "flame", ((0.40, "b"), (1, "c"))), (8, 0.5, 0.9, 0.44, -0.05, -100, 8, 0.4, "flame", ((1, "c"),)))},
    "star": {"arm": ((0.0, -0.1), (0.05, 2.4), (1.4, 3.3), (2.6, 2.5)), "edge": "b", "tips": True, "rows": (
        (12, 1.6, 3.5, 0.44, 0.14, -98, -26, -0.55, "round", ((0.40, "b"), (0.72, "a"), (1, "c"))), (10, 1.0, 1.9, 0.42, 0.05, -98, -34, -0.40, "round", ((0.70, "b"), (1, "a"))), (9, 0.6, 1.0, 0.36, -0.03, -98, -40, -0.3, "round", ((1, "b"),)))},
}


def width(shape, t):
    if shape == "blade":
        return 0.35 + 2.6 * t if t < 0.25 else max(0.0, (1 - t) / 0.75)
    if shape == "flame":
        return 0.45 + 2.2 * t if t < 0.25 else max(0.0, (1 - t) / 0.75) ** 0.8
    full = 0.80 if shape == "broad" else 0.72
    return (0.50 + 0.50 * math.sin(math.pi * min(0.5, t * 0.75))) * (1.0 if t < full else math.sqrt(max(0.0, 1 - ((t - full) / (1 - full)) ** 2)))


def feather(p, root, angle, long, wide, mats, bands, y, side, bend=0.0, shape="round"):
    """One feather with a raised quill. bands colour it along its length. Returns (middle, tip) on its front."""
    n, rows, at, a, spots = 17, [], Vector((root[0], 0, root[1])), angle, []
    for k in range(n):
        t = k / (n - 1)
        w = wide * 0.5 * width(shape, t)
        across = Vector((-math.sin(a), 0, math.cos(a)))
        middle = at + across * (0.16 * wide * math.sin(t * 7.5) * t if shape == "flame" else 0)
        row = []
        for x, lift in ((-1, 0.0), (-0.45, 0.6), (0, 1.0), (0.45, 0.6), (1, 0.0), (0, -0.5)):
            v = middle + across * x * w
            row.append(p.bm.verts.new((side * v.x, y - lift * 0.055 * wide / 0.4 * (1 - 0.7 * t) + 0.10 * t * t * long, v.z)))
        rows.append(row)
        if k in (9, n - 1):
            spots.append(row[2].co.copy())
        a += bend / (n - 1)
        at = at + Vector((math.cos(a), 0, math.sin(a))) * long / (n - 1)
    p._paint([v for r in rows for v in r], mats[bands[0][1]], Matrix.Identity(4), True)
    for k, (q, r) in enumerate(zip(rows, rows[1:])):
        mat = mats[next(m for end, m in bands if (k + 0.5) / (n - 1) <= end)]
        if mat not in p.mats:
            p.mats.append(mat)
        for i in range(6):
            f = p.bm.faces.new([q[i], q[(i + 1) % 6], r[(i + 1) % 6], r[i]])
            f.material_index, f.smooth = p.mats.index(mat), shape != "blade"
    return spots


def wing(side, U, design, mats, tilt=0.0):
    """A wing around its shoulder joint, in one of the DESIGNS. mats: materials a, b, c and gold, gem.
    tilt: degrees the whole wing is turned up."""
    p, plan = Parts(), DESIGNS[design]

    def arm(t):
        u, (a, b, c, d) = 1 - t, plan["arm"]
        return tuple(u ** 3 * a[i] + 3 * u * u * t * b[i] + 3 * u * t * t * c[i] + t ** 3 * d[i] for i in (0, 1))
    for row, (count, long0, long1, wide, y, a0, a1, bend, shape, bands) in enumerate(plan["rows"]):
        for k in range(count):
            t = k / (count - 1)
            middle, tip = feather(p, arm(0.06 + 0.94 * t), math.radians(a0 + (a1 - a0) * t ** 1.4), long0 + (long1 - long0) * math.sin(math.pi / 2 * t), wide, mats, bands, y - 0.004 * k, side, bend, shape)
            if plan.get("spots") and row == 1:
                p.ball(middle + Vector((0, -0.02, 0)), 0.11, mats["c"], (1, 0.35, 1), 2)
            if plan.get("tips") and row == 0:  # a small halo at the end of every long feather
                for q in range(12):
                    a = q * math.tau / 12
                    p.ball(tip + Vector((math.cos(a) * 0.15, -0.05, math.sin(a) * 0.15)), 0.045, mats["gem"], sub=1)
    edge = plan["edge"]
    for k in range(26):
        t = k / 25
        x, z = arm(t)
        if edge == "armour":  # golden plates with red stones
            p.ball((side * x, -0.06, z), 0.27 - 0.13 * t, mats["gold"], (1, 0.65, 1), 3)
            if k % 8 == 4:
                p.ball((side * x, -0.20 + 0.07 * t, z), 0.13 - 0.05 * t, mats["gem"], (1, 0.6, 1), 2)
        elif edge == "gem":  # a row of cut stones
            p.ball((side * x, 0.02, z), 0.16 - 0.08 * t, mats["b"], (1, 0.7, 1), 1)
            if k % 4 == 1:
                p.cyl((side * x, -0.08, z), 0.22 - 0.09 * t, 0.30, mats["gem"], (0, side * 38, 0), r2=0.03, seg=6)
        else:
            p.ball((side * x, -0.02, z), 0.21 - 0.12 * t, mats[edge], (1, 0.72, 1), 2)
    turn = Matrix.Rotation(math.radians(-side * tilt), 3, "Y")
    for v in p.bm.verts:
        v.co = turn @ v.co * U
    return p
