"""Generated prison locations (runs inside Blender): exterior, cell block, yard and cell.

Built from set_library's unit boxes and cylinders like the other generated locations, in a grim
grey concrete palette. Each returns an S.Location; `crowd` lists spots for extras (guards on the
perimeter, inmates packed in the yard) that a shot can fill.
"""
from __future__ import annotations

import math

from mathutils import Vector  # type: ignore

import set_library as S

CONCRETE = "concrete:#a3a097"
CONCRETE_DARK = "concrete:#7d7a73"
STEEL = "metal:#4a4f55"
BARS = "metal:#3a3d42"


def _fence(k, a, b, h=4.5, step=3.0):
    """Chain-link perimeter fence from a to b (x, y): posts, rails and a coil of razor wire on top."""
    a, b = Vector((a[0], a[1], 0)), Vector((b[0], b[1], 0))
    d = b - a
    n = max(1, int(d.length // step))
    ang = math.degrees(math.atan2(d.y, d.x))
    for i in range(n + 1):
        p = a + d * (i / n)
        k.cyl("FencePost", (p.x, p.y, h / 2), 0.05, h, STEEL)
    mid = (a + b) / 2
    for z in (0.15, h * 0.5, h - 0.1):
        k.box("FenceRail", (mid.x, mid.y, z), (d.length, 0.04, 0.04), STEEL, rot=(0, 0, ang))
    # the mesh itself: thin wires, sparse enough to read as chain-link at a distance
    wires = max(2, int(d.length / 0.6))
    for i in range(wires):
        p = a + d * ((i + 0.5) / wires)
        k.box("FenceWire", (p.x, p.y, h / 2), (0.012, 0.012, h - 0.2), "metal:#8a9096", rot=(0, 0, ang))
    k.cyl("RazorWire", (mid.x, mid.y, h + 0.25), 0.25, d.length, "metal:#9aa0a6", rot=(0, 90, ang))


def _wall(k, a, b, h, t=0.8, mat=CONCRETE):
    a, b = Vector((a[0], a[1], 0)), Vector((b[0], b[1], 0))
    d = b - a
    mid = (a + b) / 2
    ang = math.degrees(math.atan2(d.y, d.x))
    k.box("PerimeterWall", (mid.x, mid.y, h / 2), (d.length + t, t, h), mat, rot=(0, 0, ang))
    k.box("WallCap", (mid.x, mid.y, h + 0.1), (d.length + t + 0.2, t + 0.3, 0.2), CONCRETE_DARK, rot=(0, 0, ang))


def _tower(k, x, y, h=12.0, night=False):
    k.box("TowerShaft", (x, y, h / 2), (2.6, 2.6, h), CONCRETE)
    k.box("TowerCabin", (x, y, h + 1.4), (4.4, 4.4, 2.8), CONCRETE_DARK)
    k.box("TowerGlass", (x, y, h + 1.6), (4.5, 4.5, 1.2), "glow:#ffe6b0" if night else "glass")
    k.box("TowerRoof", (x, y, h + 3.0), (5.4, 5.4, 0.35), "metal:#3b3f44")
    k.box("TowerRail", (x, y, h + 0.1), (5.2, 5.2, 0.12), STEEL)
    k.cyl("Searchlight", (x + 2.0, y - 2.0, h + 3.4), 0.3, 0.5, "glow:#fff6d0" if night else "metal:#cfd3d6", rot=(60, 0, 0))
    if night:
        k.light("TowerLight", "SPOT", (x, y - 2.5, h + 2.0), 4000, (1.0, 0.95, 0.85), 0.3, rot=(55, 0, 0))


def _block(k, cx, cy, w, d, h, night=False):
    """A cell-block building: concrete mass with rows of narrow slit windows."""
    k.box("CellBlock", (cx, cy, h / 2), (w, d, h), "concrete:#8f8c86")
    floors = max(2, int(h // 3.2))
    n = max(3, int(w // 2.2))
    for f in range(floors):
        z = 1.8 + f * 3.2
        for i in range(n):
            x = cx - w / 2 + (i + 0.5) * w / n
            lit = night and k.rng.random() < 0.35
            k.box("SlitWindow", (x, cy - d / 2 - 0.02, z), (0.25, 0.05, 1.2), "glow:#ffd890" if lit else "paint:#1d1f22")
    k.box("BlockRoof", (cx, cy, h + 0.25), (w + 0.4, d + 0.4, 0.5), CONCRETE_DARK)


def prison_exterior(k, night):
    k.box("Ground", (0, 0, -0.05), (240, 240, 0.1), "concrete:#8d8a84")
    k.box("Road", (0, -40, -0.04), (10, 60, 0.1), "asphalt")
    W, D, cy = 84.0, 60.0, 22.0      # perimeter wall rectangle, centred at (0, cy); front wall at y = cy - D/2
    fy = cy - D / 2
    _wall(k, (-W / 2, fy), (-6, fy), 8.0)
    _wall(k, (6, fy), (W / 2, fy), 8.0)
    _wall(k, (-W / 2, cy + D / 2), (W / 2, cy + D / 2), 8.0)
    _wall(k, (-W / 2, fy), (-W / 2, cy + D / 2), 8.0)
    _wall(k, (W / 2, fy), (W / 2, cy + D / 2), 8.0)
    k.box("GateFrame", (0, fy, 4.5), (13, 1.2, 9), CONCRETE_DARK)
    k.box("Gate", (0, fy - 0.3, 3.6), (11.6, 0.3, 7.2), "metal:#565b61")
    for x in range(-5, 6):
        k.box("GateRib", (x, fy - 0.5, 3.6), (0.12, 0.1, 7.0), "metal:#3e4247")
    k.box("GateSign", (0, fy - 0.65, 8.2), (6.0, 0.1, 0.9), "paint:#e8e6df")
    # outer fence, a few metres outside the wall
    m = 7.0
    _fence(k, (-W / 2 - m, fy - m), (-8, fy - m))
    _fence(k, (8, fy - m), (W / 2 + m, fy - m))
    _fence(k, (-W / 2 - m, fy - m), (-W / 2 - m, cy + D / 2 + m))
    _fence(k, (W / 2 + m, fy - m), (W / 2 + m, cy + D / 2 + m))
    for x, y in ((-W / 2, fy), (W / 2, fy), (-W / 2, cy + D / 2), (W / 2, cy + D / 2), (-20, fy), (20, fy)):
        _tower(k, x, y, 12.0, night)
    # tall concrete blocks that rise well over the wall: the complex towers over anyone at the gate
    _block(k, -17, cy + 4, 28, 14, 27, night)
    _block(k, 17, cy + 4, 26, 14, 31, night)
    _block(k, 0, cy + 22, 50, 10, 22, night)
    for x in (-30, -10, 10, 30):
        k.cyl("FloodPole", (x, fy - 3.5, 6), 0.12, 12, STEEL)
        k.box("Floodlight", (x, fy - 3.8, 12.2), (1.4, 0.3, 0.6), "glow:#fff4d6" if night else "metal:#cfd3d6")
    # guards: along the front, between fence and wall, and on the wall top near the towers
    # (the ones by the gate first: they are in most shots of the front)
    crowd = [(-7.5, fy - 1.6, 0), (7.5, fy - 1.6, 0), (-3.8, fy - 4.5, 0), (3.8, fy - 4.5, 0), (-11.5, fy - 5.0, 0),
             (11.5, fy - 5.0, 0), (-1.5, fy - 9.0, 0), (5.5, fy - 9.5, 0)]
    crowd += [(x, fy - 3.2, 0) for x in (-34, -26, -14, 14, 26, 34)] + [(-20, fy - 0.2, 0), (20, fy - 0.2, 0)]
    return S.Location("prison_exterior", Vector((0, fy, 7.0)), [(-3.0, fy - 12, 0), (3.0, fy - 12, 0)],
                      {"pos": (3.0, fy - 26, 1.0), "lens": 18}, False, crowd=crowd)


def _cell_front(k, x, y0, y1, z0, h, side):
    """Barred cell front between y0 and y1 at x, from z0 up h; side = -1 (cells to -X) / +1."""
    w = abs(y1 - y0)
    yc = (y0 + y1) / 2
    k.box("CellFrameTop", (x, yc, z0 + h - 0.1), (0.15, w, 0.2), BARS)
    k.box("CellFrameBottom", (x, yc, z0 + 0.05), (0.15, w, 0.1), BARS)
    n = int(w / 0.22)
    for i in range(1, n):
        k.cyl("Bar", (x, min(y0, y1) + i * w / n, z0 + h / 2), 0.022, h - 0.2, BARS)
    k.box("CellBack", (x + side * 2.6, yc, z0 + h / 2), (0.2, w, h), CONCRETE)
    k.box("CellBunk", (x + side * 1.6, yc + w * 0.25, z0 + 0.45), (1.0, w * 0.4, 0.12), STEEL)


def prison_block(k, night):
    w, L, tier, tiers = 12.0, 42.0, 3.4, 3
    H = tier * tiers + 1.6
    k.box("Floor", (0, 0, -0.05), (w + 6, L + 2, 0.1), "concrete:#8a877f")
    k.box("Ceiling", (0, 0, H + 0.1), (w + 6, L + 2, 0.2), CONCRETE_DARK)
    k.box("EndWall", (0, L / 2, H / 2), (w + 6, 0.4, H), CONCRETE)
    for i in range(-2, 3):  # skylight strips
        k.box("Skylight", (0, i * 8, H - 0.02), (2.0, 5.0, 0.05), "glow:#dfe8ee" if not night else "paint:#1a1d22")
    cell = 2.6
    for side in (-1, 1):
        x = side * w / 2
        for t in range(tiers):
            z0 = t * tier
            for j in range(int(L // cell)):
                y0 = -L / 2 + j * cell
                _cell_front(k, x, y0 + 0.12, y0 + cell - 0.12, z0, tier - 0.4, side)
                k.box("CellDivider", (x + side * 1.3, y0, z0 + (tier - 0.4) / 2), (2.6, 0.24, tier - 0.4), CONCRETE)
            if t > 0:  # catwalk with railing
                k.box("Catwalk", (x - side * 0.7, 0, z0 - 0.3), (1.4, L, 0.16), "metal:#5b6066")
                k.box("CatwalkRail", (x - side * 1.38, 0, z0 + 0.75), (0.05, L, 0.05), STEEL)
                k.box("CatwalkRailMid", (x - side * 1.38, 0, z0 + 0.35), (0.04, L, 0.04), STEEL)
                for y in range(int(-L / 2) + 1, int(L / 2), 2):
                    k.cyl("RailPost", (x - side * 1.38, y, z0 + 0.4), 0.025, 0.9, STEEL)
        k.box("TierBand", (x, 0, tiers * tier + 0.6), (0.3, L, 1.2), CONCRETE_DARK)
    # stairs at the far end, a lighting rig down the middle, steel tables on the floor
    for s in range(12):
        k.box("Stair", (-w / 2 + 2.2, L / 2 - 3 - s * 0.3, 0.15 + s * 0.28), (1.2, 0.32, 0.06), "metal:#5b6066")
    for y in range(-16, 17, 8):
        k.box("LightRig", (0, y, H - 1.2), (0.3, 4.0, 0.15), "glow:#f4f1e4")
        k.cyl("RigCable", (0, y, H - 0.6), 0.01, 1.1, STEEL)
        k.light("RigLight", "AREA", (0, y, H - 1.35), 900 if night else 600, (0.95, 0.97, 1.0), 2.5)
    for y in (-8, 0, 8):
        k.box("SteelTable", (0, y, 0.74), (1.0, 2.4, 0.06), "metal:#8a8f95")
        k.box("TableLeg", (0, y, 0.37), (0.08, 0.08, 0.74), STEEL)
    return S.Location("prison_block", Vector((0, 4, 3.4)), [(0.0, -10.0, 0), (1.2, -8.5, -30)],
                      {"pos": (1.2, -L / 2 + 1.5, 1.7), "lens": 20}, True,
                      crowd=[(side * k.rng.uniform(3.2, 4.3), y, side * 90) for side in (-1, 1) for y in (-14, -6, 2, 10)])


def prison_yard(k, night):
    k.box("Ground", (0, 0, -0.05), (80, 80, 0.1), "concrete:#9b978e")
    k.box("Court", (8, 6, 0.0), (14, 10, 0.02), "paint:#7d6f62")
    _wall(k, (-24, -20), (24, -20), 7.0)
    _wall(k, (-24, -20), (-24, 22), 7.0)
    _wall(k, (24, -20), (24, 22), 7.0)
    _block(k, 0, 28, 52, 12, 14, night)
    _fence(k, (-20, -16), (20, -16), 4.0)
    _tower(k, -24, -20, 12.0, night)
    _tower(k, 24, 22, 12.0, night)
    k.cyl("HoopPole", (8, 11.2, 1.7), 0.07, 3.4, STEEL)
    k.box("Backboard", (8, 11.0, 3.3), (1.8, 0.06, 1.1), "paint:#e8e6df")
    for x in (-14, -10):
        k.box("WeightBench", (x, 10, 0.45), (0.5, 1.4, 0.1), "metal:#3a3d42")
    for y in (-8, 0, 8):
        k.box("YardBench", (-20, y, 0.45), (0.5, 3.0, 0.1), "concrete:#bdb8ae")
    # the crowd: rings of inmates around the open centre, packed toward the camera side
    crowd = []
    for r, n in ((4.5, 12), (6.5, 16), (8.5, 20), (10.5, 22)):
        for i in range(n):
            a = 2 * math.pi * (i + 0.5 * (r % 2)) / n
            x, y = r * math.cos(a), r * math.sin(a)
            face = math.degrees(math.atan2(-x, -y))  # facing the centre
            crowd.append((round(x + k.rng.uniform(-0.3, 0.3), 2), round(y + k.rng.uniform(-0.3, 0.3), 2), round(face, 1)))
    return S.Location("prison_yard", Vector((0, 0, 1.0)), [(0.0, 0.0, 0), (1.4, 0.6, -60)],
                      {"pos": (1.5, -14.0, 11.0), "lens": 24}, False, crowd=crowd)


def prison_cell(k, night):
    w, d, h = 3.8, 4.4, 2.8
    S.room_shell(k, w, d, h, floor="concrete:#7f7c75", wall="concrete:#9d998f", door_right=False, ceiling_lights=1, night=True)
    # the barred door wall on the right; a small barred window high on the back wall
    _cell_front(k, w / 2, -d / 2, d / 2, 0, h, 1)
    k.box("WindowHole", (0.6, d / 2 - 0.05, 2.25), (0.7, 0.12, 0.45), "glow:#cfd8e0" if not night else "paint:#141619")
    for i in range(4):
        k.cyl("WindowBar", (0.35 + i * 0.17, d / 2 - 0.12, 2.25), 0.015, 0.45, BARS)
    # two-tier steel bunk on the left, toilet and sink at the back right
    for z in (0.45, 1.45):
        k.box("Bunk", (-w / 2 + 0.5, 0.6, z), (0.9, 2.0, 0.1), STEEL)
        k.box("Mattress", (-w / 2 + 0.5, 0.6, z + 0.1), (0.85, 1.9, 0.12), "fabric:#7a7f73")
    for y in (-0.4, 1.6):
        k.box("BunkPost", (-w / 2 + 0.95, y, 0.9), (0.06, 0.06, 1.8), STEEL)
    k.box("Toilet", (1.2, d / 2 - 0.45, 0.22), (0.45, 0.55, 0.44), "metal:#b9bec4", round_edges=True)
    k.box("Sink", (0.4, d / 2 - 0.25, 0.85), (0.5, 0.35, 0.2), "metal:#b9bec4")
    return S.Location("prison_cell", Vector((0, 0.3, 1.5)), [(-0.3, -0.3, 90), (0.8, -0.3, -90)],
                      {"pos": (0.2, -3.4, 1.6), "lens": 20}, True)


LOCATIONS = {"prison_exterior": prison_exterior, "prison_block": prison_block, "prison_yard": prison_yard, "prison_cell": prison_cell}
