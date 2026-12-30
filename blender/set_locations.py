"""Generated BlockTales locations (runs inside Blender): interiors and exteriors.

Each function builds one location with set_library and returns a Location with a
focus point, character spots (x, y, facing degrees; 0 = facing -Y, toward the
default camera) and a default camera. Variation comes from the seeded rng.
"""
from __future__ import annotations

import math

from mathutils import Vector  # type: ignore

import set_library as S


# ---------------------------------------------------------------- interiors
def bedroom(k, night):
    w, d = 4.6, 4.2
    S.room_shell(k, w, d, wall="plaster:#dfe6ea", windows_back=1, night=night)
    S.bed(k, (-1.0, 0.95, 0), 0)
    S.nightstand(k, (0.15, 1.8, 0))
    S.nightstand(k, (-2.0, 1.8, 0))
    S.wardrobe(k, (1.6, 1.75, 0))
    S.rug(k, (-0.4, -0.4), 2.2, 1.5, "#8a6f9c")
    S.table(k, (1.85, -0.6, 0), 0.6, 1.2, 0.74, 90, wood="#b88a55")
    S.chair(k, (1.3, -0.6, 0), 90)
    S.bookshelf(k, (-2.15, -0.8, 0), 90, w=0.9, h=1.6)
    S.frame(k, (-1.0, 2.02, 1.6), 0.8, 0.5)
    S.plant(k, (1.9, 0.6, 0), 0.8)
    return S.Location("bedroom", Vector((0, 0, 1.2)), [(0.2, -0.6, 0), (-0.8, -0.9, 20), (0.9, -0.2, -30)],
                      {"pos": (0.6, -3.6, 1.55), "lens": 22}, True)


def living_room(k, night):
    w, d = 6.0, 5.0
    S.room_shell(k, w, d, wall="plaster:#efe6d8", windows_back=2, night=night, ceiling_lights=2)
    S.sofa(k, (0, 1.6, 0), 0)
    S.sofa(k, (2.1, -0.1, 0), -90, w=1.2, color="#8a6f5a")
    S.rug(k, (0, 0.2), 3.0, 2.2, "#b65a3c")
    S.table(k, (0, 0.3, 0), 1.1, 0.6, 0.42, wood="#5a3a22")
    S.tv_unit(k, (-2.72, 0.3, 0), 90)
    S.bookshelf(k, (2.2, 2.3, 0), 0, w=1.2)
    S.floor_lamp(k, (-2.4, 1.9, 0))
    S.plant(k, (2.5, -1.9, 0), 1.2)
    S.frame(k, (0, 2.42, 1.75), 1.2, 0.7)
    return S.Location("living_room", Vector((0, 0.3, 1.0)), [(0.6, -0.4, 0), (-0.6, -0.6, 15), (1.4, 0.4, -40)],
                      {"pos": (1.2, -2.3, 1.55), "lens": 18}, True,
                      ["The TV is on the left wall, facing the sofa."])


def kitchen(k, night):
    w, d = 5.0, 4.0
    S.room_shell(k, w, d, floor="tiles:#d9d2c5", wall="tiles:#f0ede6", windows_back=1, night=night, ceiling_lights=2)
    S.counter(k, (-0.9, 1.65, 0), 3.0)
    S.upper_cabinets(k, (-1.4, 1.82, 1.5), 2.0)
    S.sink(k, (-0.4, 1.65, 0))
    S.stove(k, (-2.2, 1.65, 0))
    S.fridge(k, (1.0, 1.62, 0))
    S.counter(k, (2.1, 0.6, 0), 1.6, rot=-90)
    S.table(k, (0.2, -0.5, 0), 1.2, 0.8)
    for x, rot in ((-0.35, 0), (0.75, 0)):
        S.chair(k, (x, 0.1, 0), 180)
        S.chair(k, (x, -1.1, 0), 0)
    S.plant(k, (-2.2, -1.5, 0), 0.6)
    return S.Location("kitchen", Vector((0, 0.4, 1.1)), [(-0.2, 0.9, 0), (1.3, -0.3, -45), (-1.2, -0.3, 30)],
                      {"pos": (0.9, -3.4, 1.6), "lens": 20}, True)


def classroom(k, night):
    w, d = 9.0, 7.5
    S.room_shell(k, w, d, floor="tiles:#cfc8b8", wall="plaster:#e9e4cf", window_left=3, night=night, ceiling_lights=4)
    S.blackboard(k, (0, 3.64, 1.45), 4.0)
    S.table(k, (2.4, 2.4, 0), 1.4, 0.7, wood="#7b5434")
    S.chair(k, (2.4, 3.0, 0), 180)
    for row in range(4):
        for col in range(4):
            S.school_desk(k, (-2.7 + col * 1.6, 1.0 - row * 1.35, 0), 180)
    S.lockers(k, (3.6, -1.0, 0), 5, rot=-90)
    S.bookshelf(k, (-4.3, -2.6, 0), 90, w=1.2, h=1.6)
    k.cyl("Clock", (-2.8, 3.66, 2.35), 0.2, 0.04, "plain:#f5f5f5", rot=(90, 0, 0))
    S.plant(k, (4.0, 3.3, 0), 0.9)
    return S.Location("classroom", Vector((0, 1.0, 1.2)), [(0.0, 2.6, 180 + 180), (-1.1, -0.2, 0), (1.0, -1.8, 10)],
                      {"pos": (1.5, -4.4, 1.9), "lens": 18}, True,
                      ["Student desks face the blackboard on the back wall."])


def office(k, night):
    w, d = 8.0, 6.0
    S.room_shell(k, w, d, floor="concrete:#8d8f91", wall="plaster:#e9ecef", windows_back=3, night=night, ceiling_lights=4)
    for i, x in enumerate((-2.2, 0.0, 2.2)):
        for y, rot in ((1.3, 180), (-0.1, 0)):
            S.desk_with_computer(k, (x, y, 0), rot, screen=["#4a7cc0", "#5aa36a", "#c07a4a"][i])
            S.office_chair(k, (x, y + (0.6 if rot == 180 else -0.6), 0), rot)
        k.box("Partition", (x, 0.6, 0.6), (1.4, 0.04, 1.2), "fabric:#6b7a8f")
    k.box("Whiteboard", (-3.93, 0.5, 1.5), (0.03, 2.4, 1.2), "plain:#fafafa")
    S.plant(k, (3.5, 2.5, 0), 1.3)
    S.plant(k, (-3.5, 2.5, 0), 1.0)
    k.box("Printer", (3.5, -1.8, 0.5), (0.6, 0.5, 1.0), "plastic:#d8d8d8", round_edges=True)
    # what a manhwa office panel shows behind a character: a city through the windows, blinds, shelves, a clock
    for i in range(18):  # skyline
        x = -30 + i * 3.6 + k.rng.uniform(-0.6, 0.6)
        h = k.rng.uniform(12, 45)
        y = d / 2 + k.rng.uniform(18, 40)
        bw = k.rng.uniform(2.6, 4.2)
        k.box("Tower", (x, y, h / 2 - 8), (bw, 4, h), k.rng.choice(["concrete:#9aa6b2", "concrete:#b5bcc4", "metal:#7d8c99", "concrete:#c8c2b6"]))
        for fz in range(int(-6), int(h - 8), 3):
            k.box("TowerBand", (x, y - 2.01, fz), (bw * 0.92, 0.02, 1.2), "glow:#ffe2a8" if night and k.rng.random() < 0.4 else "glass")
    for i in range(3):  # blinds half down in each window
        off = w / 4 * (i + 1) - w / 2
        for j in range(9):
            k.box("Blind", (off, d / 2 - 0.16, 2.16 - j * 0.05), (1.4, 0.04, 0.012), "plastic:#eeeae2")
        k.box("BlindHead", (off, d / 2 - 0.16, 2.22), (1.5, 0.08, 0.06), "plastic:#e0dcd4")
    k.cyl("Clock", (2.2, d / 2 - 0.1, 2.35), 0.2, 0.04, "plain:#fafafa", rot=(90, 0, 0))
    k.cyl("ClockRim", (2.2, d / 2 - 0.09, 2.35), 0.22, 0.03, "plain:#222222", rot=(90, 0, 0))
    S.bookshelf(k, (-3.3, -2.4, 0), 90, w=1.2, h=1.9)
    k.box("WaterCooler", (3.6, -0.6, 0.55), (0.32, 0.32, 1.1), "plastic:#e8e8e8", round_edges=True)
    k.cyl("CoolerBottle", (3.6, -0.6, 1.3), 0.13, 0.4, "glass")
    for x in (-2.0, 2.0):
        for y in (-1.5, 1.5):
            k.box("CeilingPanel", (x, y, 2.78), (1.2, 0.6, 0.03), "glow:#f4f8ff")
    return S.Location("office", Vector((0, 0.6, 1.1)), [(0.8, -1.4, 10), (-1.1, -1.1, -10), (2.4, -1.6, -30)],
                      {"pos": (1.5, -4.0, 1.7), "lens": 20, "exposure": -0.9}, True)


def cafe(k, night):
    w, d = 8.0, 6.0
    S.room_shell(k, w, d, floor="floorboards:#7a5634", wall="brick:#9a5a40", window_left=2, night=night, ceiling_lights=4)
    S.counter(k, (1.6, 2.2, 0), 4.0, body="#2f3b35", top="#3b2a1e", h=1.05)
    S.espresso_machine(k, (2.6, 2.3, 1.05))
    k.box("PastryCase", (0.4, 2.2, 1.25), (1.2, 0.55, 0.4), "glass")
    for i in range(6):
        k.ball("Pastry", (0.0 + i * 0.16, 2.2, 1.1), (0.12, 0.12, 0.06), "plain:#c98a3c")
    k.box("MenuBoard", (1.6, 2.92, 2.0), (2.6, 0.04, 0.9), "chalkboard")
    for x, y in ((-2.6, 0.8), (-2.6, -1.0), (-0.6, -0.2), (1.2, -1.4), (-0.8, -2.0)):
        S.table(k, (x, y, 0), 0.7, 0.7, 0.75, round_top=True, wood="#5a3a22")
        S.chair(k, (x - 0.55, y, 0), -90, wood="#2a2a2a")
        S.chair(k, (x + 0.55, y, 0), 90, wood="#2a2a2a")
    for x in (-2, 0, 2):  # pendant lamps
        k.cyl("PendantCord", (x, 0.4, 2.45), 0.005, 0.7, "plain:#111111")
        k.cyl("Pendant", (x, 0.4, 2.05), 0.18, 0.2, "glow:#ffd9a0")
    S.plant(k, (-3.5, 2.5, 0), 1.2)
    return S.Location("cafe", Vector((0, 0.6, 1.1)), [(0.4, 1.4, 180), (-0.6, -0.7, 0), (1.4, -0.7, -20)],
                      {"pos": (1.6, -4.0, 1.6), "lens": 20}, True)


def shop(k, night):
    w, d = 8.0, 7.0
    S.room_shell(k, w, d, floor="tiles:#e8e8e8", wall="plaster:#f4f4f4", night=night, ceiling_lights=4)
    for x in (-2.4, 0.0, 2.4):  # aisles run away from the camera
        S.shelf_unit(k, (x - 0.22, 0.6, 0), 3.4, rot=-90)
        S.shelf_unit(k, (x + 0.22, 0.6, 0), 3.4, rot=90)
    for i in range(3):  # fridges with glass doors along the back wall
        g = k.group("DrinksFridge", (-2.4 + i * 1.0, 3.2, 0))
        k.box("Body", (0, 0, 1.0), (0.95, 0.7, 2.0), "metal:#d8dde2", g)
        k.box("Door", (0, -0.36, 1.05), (0.85, 0.02, 1.7), "glass", g)
        for z in (0.5, 0.95, 1.4):
            for j in range(5):
                k.cyl("Drink", (-0.32 + j * 0.16, -0.1, z), 0.035, 0.22, "plastic:" + k.rng.choice(["#e63946", "#2a9d8f", "#f1c453"]), g)
        k.light("FridgeLight", "AREA", (-2.4 + i * 1.0, 2.75, 1.9), 30, (0.85, 0.95, 1.0), 0.6, rot=(0, 0, 0))
    S.counter(k, (2.6, -2.2, 0), 1.8, rot=90, body="#264653")
    k.box("Register", (2.6, -2.2, 1.05), (0.4, 0.35, 0.2), "plastic:#222222")
    k.box("RegisterScreen", (2.6, -2.4, 1.25), (0.3, 0.02, 0.2), "screen:#5aa36a")
    k.box("Sign", (0, 3.48, 2.4), (3.0, 0.04, 0.4), "glow:#ffcc33")
    return S.Location("shop", Vector((-1.2, 1.5, 1.1)), [(-1.2, -0.6, 0), (2.0, -2.2, -90), (1.2, -0.2, 20)],
                      {"pos": (-0.9, -4.6, 1.7), "lens": 20}, True)


def hallway(k, night):
    w, d = 3.2, 14.0
    S.room_shell(k, w, d, floor="tiles:#c9c3b5", wall="plaster:#e6dfc8", night=night, ceiling_lights=0, door_right=False)
    for y in range(-5, 6, 3):
        k.cyl("CeilingFixture", (0, y, 2.77), 0.25, 0.05, "glow:#fff4dc")
        k.light("HallLight", "AREA", (0, y, 2.7), 120 if night else 70, (1.0, 0.95, 0.88), 1.0)
    S.lockers(k, (-1.35, -2.5, 0), 8, rot=90)
    S.lockers(k, (1.35, 2.0, 0), 8, rot=-90, color="#a83232")
    for y in (3.5, -5.5):
        a = Vector((-1.6, y - 0.6, 0))
        S.door_in_wall(k, a, Vector((0, 1, 0)), 90, 0.6, color="#3b6ea5")
    k.box("NoticeBoard", (1.52, -3.0, 1.5), (0.03, 1.6, 1.0), "plain:#b88a55")
    k.box("NoticeFrame", (1.53, -3.0, 1.5), (0.02, 1.68, 1.08), "wood:#6b4226")
    for i in range(5):
        k.box("Notice", (1.5, -3.6 + i * 0.3, 1.5 + (i % 2) * 0.2), (0.01, 0.2, 0.28), "plain:" + ("#f5f5f0", "#f7e08a", "#a8d0f0")[i % 3])
    # detail an artist would draw: rails, ceiling grid, a lit end wall with glass doors, signs and fittings
    for x in (-1.58, 1.58):
        k.box("ChairRail", (x, 0, 1.0), (0.04, d, 0.06), "wood:#8a6a48")
        k.box("WallBand", (x, 0, 0.5), (0.02, d, 1.0), "paint:#9fb4a8")
    for y in range(-7, 8):
        k.box("CeilingGrid", (0, y, 2.79), (w, 0.03, 0.02), "paint:#cfcac0")
    for x in (-0.8, 0.8):
        k.box("CeilingGrid", (x, 0, 2.79), (0.03, d, 0.02), "paint:#cfcac0")
    end = d / 2 - 0.08
    for x in (-0.92, 0.0, 0.92):  # frame bars around and between the two glass doors (not a solid slab)
        k.box("EndDoorFrame", (x, end - 0.04, 1.3), (0.07, 0.1, 2.6), "metal:#3a4048")
    for z in (0.03, 2.57):
        k.box("EndDoorFrame", (0, end - 0.04, z), (1.9, 0.1, 0.07), "metal:#3a4048")
    for x in (-0.45, 0.45):
        k.box("EndDoorGlass", (x, end - 0.04, 1.35), (0.82, 0.02, 2.2), "glow:#e9f4ff")
        k.box("EndDoorBar", (x, end - 0.1, 1.05), (0.7, 0.04, 0.05), "metal:#b8bcc0")
    k.light("EndDaylight", "AREA", (0, end - 0.3, 1.4), 180, (0.85, 0.92, 1.0), 1.8, rot=(-90, 0, 0))
    k.box("ExitSign", (0, end - 0.1, 2.62), (0.5, 0.06, 0.18), "glow:#4fd17a")
    k.box("Extinguisher", (-1.5, 4.8, 0.55), (0.14, 0.14, 0.5), "paint:#c1272d", round_edges=True)
    k.box("ExtinguisherSign", (-1.58, 4.8, 1.35), (0.01, 0.2, 0.2), "paint:#c1272d")
    k.box("WaterFountain", (1.45, -5.2, 0.85), (0.3, 0.35, 0.3), "metal:#c9ced2", round_edges=True)
    S.bin_(k, (1.3, 5.4, 0))
    k.box("ClassSign", (-1.5, 3.5, 2.35), (0.02, 0.4, 0.15), "paint:#f2f2f2")
    k.box("ClassSign", (-1.5, -5.5, 2.35), (0.02, 0.4, 0.15), "paint:#f2f2f2")
    for y in (5.2, -6.3):  # windows into the classrooms beside the doors
        k.box("DoorWindow", (-1.56, y, 1.55), (0.02, 0.9, 0.9), "glass")
        k.box("DoorWindowBack", (-1.7, y, 1.55), (0.02, 0.9, 0.9), "glow:#fdf6e3")
    return S.Location("hallway", Vector((0, 2.0, 1.3)), [(0.0, -1.0, 0), (0.4, 0.5, 30), (-0.4, 1.8, -20)],
                      {"pos": (0.3, -6.4, 1.6), "lens": 24}, True)


# ---------------------------------------------------------------- exteriors
FACADES = ["brick:#8c4a32", "brick:#a0603e", "plaster:#d8c8a8", "plaster:#b8c4cc", "brick:#6e3b2a", "plaster:#e2d2c0"]
SHOPS = [("#2a9d8f", "#ffffff"), ("#e63946", "#ffffff"), ("#264653", "#f1c453"), ("#f4a261", "#222222"),
         ("#6a4c93", "#ffffff")]


def building(k, x_face, y0, depth, floors, side, night):
    """Street building with a shopfront ground floor; side=-1 west of the road (faces +X), +1 east."""
    fh = 3.2
    h = floors * fh + 0.4
    width = 8.0
    cx = x_face + side * width / 2
    facade = k.rng.choice(FACADES)
    k.box("Building", (cx, y0 + depth / 2, h / 2), (width, depth - 0.3, h), facade)
    k.box("Cornice", (x_face, y0 + depth / 2, h - 0.15), (0.4, depth - 0.2, 0.3), "paint:#e8e2d6")
    awning, text = k.rng.choice(SHOPS)
    face = x_face - side * 0.02
    rot = 90
    # shopfront: big glass, door, awning and sign
    k.box("ShopGlass", (face, y0 + depth * 0.4, 1.4), (0.05, depth * 0.5, 2.2), "glass")
    k.box("ShopInterior", (x_face + side * 0.6, y0 + depth * 0.4, 1.4), (0.05, depth * 0.5, 2.2),
          "glow:#ffe0b0" if night else "paint:#6b5a48")
    k.box("ShopDoor", (face, y0 + depth * 0.8, 1.1), (0.06, 1.1, 2.2), "wood:#3d2b1f")
    k.box("Awning", (x_face - side * 0.7, y0 + depth / 2, 2.75), (1.4, depth - 0.6, 0.08), "fabric:" + awning, rot=(0, side * 12, 0))
    k.box("Sign", (face - side * 0.05, y0 + depth / 2, 3.15), (0.08, depth * 0.6, 0.5), "glow:" + text if night else "paint:" + text)
    k.box("SignBoard", (face - side * 0.02, y0 + depth / 2, 3.15), (0.06, depth * 0.66, 0.6), "paint:" + awning)
    lit_bias = 0.45 if night else 0.0
    for f in range(1, floors):
        z = f * fh + 1.3
        n = max(2, int(depth // 2.4))
        for i in range(n):
            y = y0 + depth / (n + 1) * (i + 1)
            lit = k.rng.random() < lit_bias
            k.box("Window", (face, y, z), (0.05, 1.1, 1.5), "glow:#ffd7a0" if lit else "glass")
            k.box("WindowBack", (x_face + side * 0.25, y, z), (0.03, 1.1, 1.5), "glow:#ffd7a0" if lit else "paint:#2b2f36")
            k.box("Sill", (face - side * 0.06, y, z - 0.8), (0.14, 1.3, 0.06), "paint:#e8e2d6")
            k.box("Lintel", (face - side * 0.03, y, z + 0.8), (0.08, 1.3, 0.1), "paint:#e8e2d6")
    return h


def street(k, night):
    road_w, length = 8.0, 70.0
    k.box("Road", (0, 0, -0.05), (road_w, length, 0.1), "asphalt")
    for side in (-1, 1):
        k.box("Sidewalk", (side * (road_w / 2 + 2.0), 0, 0.075), (4.0, length, 0.15), "concrete:#9a968e")
        k.box("Curb", (side * (road_w / 2 + 0.05), 0, 0.08), (0.15, length, 0.16), "concrete:#bdb8ae")
        y = -length / 2 + 1
        while y < length / 2 - 8:
            depth = k.rng.uniform(7, 11)
            building(k, side * (road_w / 2 + 4.0), y, depth, k.rng.randint(2, 5), side, night)
            y += depth
        for j in range(-3, 4):
            lamp = S.street_lamp(k, (side * (road_w / 2 + 0.5), j * 10 + 2, 0.15), night)
            lamp.rotation_euler.z = math.radians(-90 * side)  # arm reaches over the road
            S.tree(k, (side * (road_w / 2 + 1.2), j * 10 - 3, 0.15))
        S.bench(k, (side * (road_w / 2 + 2.8), 6, 0.15), 90 * side)
        S.bin_(k, (side * (road_w / 2 + 0.8), 9, 0.15))
        S.hydrant(k, (side * (road_w / 2 + 0.6), -6, 0.15))
    for y in range(-34, 35, 6):  # centre line
        k.box("LaneMark", (0, y, 0.002), (0.15, 3.0, 0.01), "paint:#f2f2f2")
    for i in range(8):  # crossing
        k.box("Crossing", (-road_w / 2 + 0.6 + i * 1.0, -12, 0.003), (0.5, 3.0, 0.01), "paint:#f2f2f2")
    colors = ["#a83232", "#2f4f8c", "#e9ecef", "#222222", "#d0b14a"]
    for y, side in ((-20, 1), (3, -1), (16, 1), (24, -1)):
        S.car(k, (side * 2.6, y, 0), 0 if side > 0 else 180, k.rng.choice(colors))
    return S.Location("street", Vector((0, 0, 1.6)), [(-5.6, -2, 90), (-5.0, -0.5, 110), (5.6, 1, -90)],
                      {"pos": (1.5, -14, 1.7), "lens": 28}, False)


def park(k, night):
    k.box("Grass", (0, 0, -0.05), (90, 90, 0.1), "grass")
    k.box("Path", (0, 0, 0.0), (3, 90, 0.06), "concrete:#b3a58c")
    k.box("CrossPath", (0, 8, 0.0), (60, 2.5, 0.061), "concrete:#b3a58c")
    for i in range(30):
        x = k.rng.choice((-1, 1)) * k.rng.uniform(4, 32)
        S.tree(k, (x, k.rng.uniform(-38, 38), 0))
    for y in (-6, 6, 18):
        S.bench(k, (2.6, y, 0), 90)
        S.bin_(k, (2.4, y + 1.6, 0))
    for y in (-12, 0, 12, 24):
        S.street_lamp(k, (-1.9, y, 0), night)
    k.cyl("Pond", (-12, 14, 0.01), 5.0, 0.02, "glass")
    k.cyl("PondEdge", (-12, 14, 0.0), 5.4, 0.03, "concrete:#8f8c86")
    for i in range(14):  # hedges along the path
        S.plant(k, (-2.4, -30 + i * 4.2, 0), 0.7)
    return S.Location("park", Vector((0, 0, 1.6)), [(0.3, -1, 0), (1.2, -0.4, -30), (2.6, 6, 90)],
                      {"pos": (1.8, -11, 1.7), "lens": 32}, False)


def alley(k, night):
    """A narrow back alley between tall buildings: brick and concrete walls, fire escape, back doors with
    lamps, AC units, drainpipes, dumpster and rubbish, overhead cables, a neon sign and the bright street at the end."""
    w, y0, y1 = 3.4, -16.0, 24.0
    k.box("AlleyGround", (0, (y0 + y1) / 2, -0.05), (w + 0.2, y1 - y0, 0.1), "asphalt")
    k.box("Gutter", (0, (y0 + y1) / 2, 0.003), (0.3, y1 - y0, 0.01), "concrete:#5a5853")
    for y in range(int(y0), int(y1), 6):
        k.box("DrainGrate", (0, y + 0.5, 0.006), (0.45, 0.6, 0.01), "metal:#2a2c2e")
    for x, y, r in ((0.7, -2.6, 0.55), (-0.5, 3.4, 0.8), (0.3, 9.0, 0.6)):  # puddles mirror the light
        k.cyl("Puddle", (x, y, 0.004), r, 0.006, "plastic:#15181c")  # dark and glossy, not lit glass
    left = S.alley_wall(k, -w / 2, y0, y1, 5, 1, "brick:#7a3e2c", night)
    right = S.alley_wall(k, w / 2, y0, y1, 4, -1, "concrete:#9b958a", night)
    S.fire_escape(k, -w / 2, 2.0, 4.2, 5, 1)
    for y in (-4.5, 7.5):
        S.back_door(k, -w / 2, y, 1, night, color=k.rng.choice(["#5a2f24", "#2f4a5a"]))
    for y in (-1.0, 11.0):
        S.back_door(k, w / 2, y, -1, night, color="#4a5a3a")
    for x, y, z in ((-w / 2, -8.0, 3.6), (-w / 2, 13.0, 6.9), (w / 2, 4.5, 4.0), (w / 2, -6.0, 7.2), (w / 2, 15.0, 3.8)):
        S.ac_unit(k, (x, y, z), 90 if x < 0 else -90)
    for x, y, h in ((-w / 2, -2.2, left), (w / 2, 2.6, right), (w / 2, -9.5, right), (-w / 2, 10.0, left)):
        S.drainpipe(k, x, y, h, 1 if x < 0 else -1)
    S.dumpster(k, (1.05, 6.0, 0), -90)
    S.trash_bags(k, (1.2, 4.6, 0), 5)
    S.trash_bags(k, (-1.2, -6.6, 0), 3)
    S.crate(k, (-1.2, 5.2, 0), 0.65, 8)
    S.crate(k, (-1.15, 5.25, 0.65), 0.5, -14)
    S.cardboard_stack(k, (-1.25, 6.2, 0), 5)
    S.cardboard_stack(k, (1.3, -3.2, 0), -10)
    S.oil_drum(k, (1.25, 12.6, 0), "#6a2d22")
    for y in (-6, 1, 8, 15, 21):  # overhead cables across the alley
        S.cable(k, (-w / 2, y, k.rng.uniform(5.5, 8.0)), (w / 2, y + k.rng.uniform(-1.5, 1.5), k.rng.uniform(5.5, 8.0)), 0.5)
    S.cable(k, (-w / 2, -14, 9.5), (-w / 2 + 0.02, 22, 9.4), 0.0, 1, r=0.02)
    g = k.group("NeonSign", (w / 2 - 0.05, 9.0, 4.6))  # a projecting sign over a side door
    k.box("SignArm", (-0.35, 0, 0.55), (0.7, 0.05, 0.05), "metal:#202326", g)
    k.box("SignBox", (-0.6, 0, 0), (0.12, 0.9, 1.6), "plastic:#1b1b22", g)
    k.box("SignNeon", (-0.6, 0, 0), (0.14, 0.75, 1.4), "glow:#ff4f7b" if night else "paint:#e0446a", g)
    k.light("NeonSpill", "POINT", (w / 2 - 1.0, 9.0, 4.4), 140 if night else 0.0, (1.0, 0.35, 0.5), 0.4)
    # the street at the end of the alley: a sunlit facade, a lamp post and a car
    k.box("StreetBeyond", (0, y1 + 4, -0.05), (30, 8, 0.1), "asphalt")
    k.box("FacadeBeyond", (0, y1 + 9, 7), (30, 1, 14), "plaster:#e2d2c0")
    for x in (-6, -3, 0, 3, 6):
        k.box("ShopBeyond", (x, y1 + 8.45, 1.6), (2.2, 0.05, 2.4), "glow:#ffe0b0" if night else "glass")
        for fz in (5.5, 9.0, 12.5):
            k.box("WindowBeyond", (x, y1 + 8.45, fz), (1.2, 0.05, 1.6), "glow:#ffd7a0" if night and k.rng.random() < 0.5 else "glass")
    S.street_lamp(k, (2.0, y1 + 1.5, 0), night)
    S.car(k, (-3.0, y1 + 4.5, 0), 90, "#e9ecef")
    k.light("AlleyFill", "AREA", (0, y1 - 1.0, 3.0), 400 if night else 150, (0.9, 0.95, 1.0), 4.0, rot=(-90, 0, 0))
    return S.Location("alley", Vector((0, 4.0, 1.5)), [(0.2, 0.0, 0), (0.5, 2.5, 30), (-0.4, -1.5, -20)],
                      {"pos": (0.4, -8.5, 1.6), "lens": 24}, False,
                      ["A narrow alley; the street is at the far (+Y) end."])


def warehouse(k, night):
    """A big steel warehouse: concrete floor with safety markings, ribbed cladding, I-beam columns, roof trusses
    with skylights, high windows, pallet racking, drums, crates, a roller door and hanging lamps over a clear middle."""
    w, d, h = 22.0, 16.0, 8.0
    k.box("Floor", (0, 0, -0.05), (w + 0.3, d + 0.3, 0.1), "concrete:#8d8a84")
    for x in (-3.0, 3.0):  # walkway lines and a hatched loading bay
        k.box("FloorLine", (x, 0, 0.002), (0.12, d - 1.0, 0.004), "paint:#e3b505")
    k.box("FloorLine", (0, -5.8, 0.002), (6.0, 0.12, 0.004), "paint:#e3b505")
    for i in range(9):
        k.box("BayHatch", (-8.4 + i * 0.5, 6.0, 0.003), (0.16, 2.6, 0.004), "paint:#e3b505", rot=(0, 0, 35))
    for x, y, r in ((1.2, 1.8, 0.7), (-1.6, -1.2, 0.5), (4.6, 3.0, 0.9)):
        k.cyl("OilStain", (x, y, 0.002), r, 0.003, "plain:#4e4b46")
    # walls, anticlockwise so the ribs sit inside; skylight-style high windows let the sun in
    hi = [(o, 2.2, 5.0, 6.6) for o in (3.0, 7.0, 11.0, 15.0, 19.0)]
    S.corrugated_wall(k, (-w / 2, -d / 2), (w / 2, -d / 2), h, gaps=[(o, 2.2, 5.0, 6.6) for o in (4.0, 18.0)])
    S.corrugated_wall(k, (w / 2, -d / 2), (w / 2, d / 2), h, gaps=[(o, 2.2, 5.0, 6.6) for o in (3.0, 8.0, 13.0)])
    S.corrugated_wall(k, (w / 2, d / 2), (-w / 2, d / 2), h, color="#6f7d86", gaps=[(o, 2.2, 5.0, 6.6) for o in (3.0, 19.0)] + [(11.0, 5.0, 0.0, 4.6)])
    S.corrugated_wall(k, (-w / 2, d / 2), (-w / 2, -d / 2), h, gaps=hi[:3])
    S.roller_door(k, (w / 2, d / 2), (-w / 2, d / 2), 5.0, 4.6)
    for x in range(-9, 10, 4):  # columns along the walls and two inside
        for y in (-d / 2 + 0.25, d / 2 - 0.25):
            S.steel_column(k, (x, y, 0), h)
    for x, y in ((-5.5, -2.5), (5.5, -2.5), (-5.5, 3.5), (5.5, 3.5)):
        S.steel_column(k, (x, y, 0), h)
    # roof with skylight strips; trusses and purlins under it
    for y in range(-8, 9, 4):
        S.roof_truss(k, -w / 2, w / 2, y, h)
    for x in (-8.0, -4.0, 0.0, 4.0, 8.0):
        S.beam(k, "Purlin", (x, -d / 2, h + 0.05), (x, d / 2, h + 0.05), 0.1, 0.12, "metal:#4a5560")
    for x0, x1 in ((-11.2, -6.6), (-5.4, -1.0), (1.0, 5.4), (6.6, 11.2)):
        k.box("Roof", ((x0 + x1) / 2, 0, h + 0.2), (x1 - x0, d + 0.4, 0.12), "metal:#5a636a")
    for x0, x1 in ((-6.6, -5.4), (-1.0, 1.0), (5.4, 6.6)):  # skylights: open strips with frames
        for y in range(-8, 9, 2):
            k.box("SkylightFrame", ((x0 + x1) / 2, y, h + 0.2), (x1 - x0, 0.08, 0.1), "metal:#3a4048")
    # a gantry rail with a hanging chain and hook over the middle
    S.beam(k, "GantryRail", (-w / 2, 1.0, h - 1.6), (w / 2, 1.0, h - 1.6), 0.25, 0.4, "paint:#e3b505")
    k.box("Hoist", (2.2, 1.0, h - 2.0), (0.5, 0.4, 0.45), "paint:#c1272d")
    for i in range(14):
        k.box("Chain", (2.2, 1.0, h - 2.3 - i * 0.16), (0.05, 0.02 if i % 2 else 0.06, 0.14), "metal:#3a3d40")
    k.box("Hook", (2.2, 1.0, h - 4.65), (0.08, 0.2, 0.25), "metal:#3a3d40")
    # racking, pallets, drums, crates
    S.pallet_rack(k, (-4.0, d / 2 - 1.6, 0), bays=2, levels=3)
    S.pallet_rack(k, (5.6, d / 2 - 1.6, 0), bays=2, levels=3)
    S.pallet_rack(k, (-w / 2 + 1.4, -1.0, 0), bays=3, levels=3, rot=90)
    S.pallet_rack(k, (w / 2 - 1.4, -1.0, 0), bays=3, levels=3, rot=-90)
    for i, (x, y) in enumerate(((-6.8, -5.6), (-6.0, -5.9), (7.2, 5.3))):
        for z in range(1 + i % 3):
            S.pallet(k, (x, y, z * 0.15), k.rng.uniform(-6, 6))
    for x, y, c in ((7.2, -5.6, "#2f5fa0"), (7.8, -5.3, "#2f5fa0"), (7.5, -6.2, "#c1272d"), (-3.2, 5.2, "#2f7a4a"), (-2.6, 5.4, "#2f5fa0")):
        S.oil_drum(k, (x, y, 0), c)
    for x, y, s_, r in ((-7.6, 3.0, 0.8, 10), (-7.6, 3.0 + 0.9, 0.8, -6), (6.4, -3.6, 0.7, 20)):
        S.crate(k, (x, y, 0), s_, r)
    S.crate(k, (-7.55, 3.4, 0.8), 0.6, 30)
    S.cardboard_stack(k, (3.8, -5.6, 0), 12)
    S.cardboard_stack(k, (-4.2, 5.0, 0), -8)
    k.box("Workbench", (8.6, 2.5, 0.45), (0.8, 2.2, 0.9), "wood:#6b4a2c")
    k.box("ToolBoard", (w / 2 - 0.12, 2.5, 1.8), (0.04, 2.2, 1.2), "plain:#3a3d40")
    for i in range(6):
        k.box("Tool", (w / 2 - 0.16, 1.7 + i * 0.3, 1.8 + (i % 2) * 0.2), (0.03, 0.05, 0.35), "metal:#c0c4c8")
    for x in (-3.0, 3.0):  # lamps over the open middle; the fight is lit from above
        for y in (-3.0, 2.0):
            S.hanging_lamp(k, (x, y, h - 2.5), night, cord=1.2)
    if not night:  # daylight through the skylights and high windows, cool
        k.light("SkyFill", "AREA", (0, 0, h - 0.4), 900, (0.82, 0.9, 1.0), 10.0)
    return S.Location("warehouse", Vector((0, 0, 1.4)), [(-0.55, 0.0, 90), (0.55, 0.0, -90), (0.0, -2.0, 0)],
                      {"pos": (1.5, -7.0, 1.7), "lens": 22}, True,
                      ["A big open warehouse; the middle is clear for action, the roller door is on the back wall."])


def bus(k, night):
    """Inside a city bus: dark speckled aisle floor between light raised seat platforms, rows of fabric
    seats, yellow poles with rubber feet, ceiling grab rails and light strips, windows on a sunlit street."""
    w, L, h = 2.5, 11.0, 2.3
    k.box("Floor", (0, 0, -0.05), (w, L, 0.1), "vinyl:#1c1f23")
    for sx in (-1, 1):
        x_edge = sx * 0.42
        k.box("SeatPlatform", (sx * (0.42 + (w / 2 - 0.42) / 2), 0, 0.075), (w / 2 - 0.42, L, 0.15), "plain:#7b8fa3")
        k.box("PlatformNosing", (x_edge + sx * 0.02, 0, 0.15), (0.05, L, 0.02), "plastic:#e3b505")
        k.box("BusWall", (sx * (w / 2 + 0.05), 0, h / 2), (0.1, L, h), "plastic:#d9dde0")
        k.box("WallPanel", (sx * (w / 2 - 0.01), 0, 0.5), (0.02, L, 0.7), "plastic:#5c6670")
        for y in range(-5, 6):
            k.box("Window", (sx * (w / 2 - 0.005), y + 0.5, 1.45), (0.01, 0.9, 0.85), "glass")
            k.box("WindowPost", (sx * (w / 2 - 0.02), y, 1.45), (0.03, 0.08, 0.95), "plastic:#2a2e33")
            if y % 2 == 0:
                k.box("StreetOutside", (sx * (w / 2 + 3.5), y + 0.5, 1.6), (0.2, 1.8, 4.0),
                      k.rng.choice(["plaster:#e2d2c0", "brick:#8c4a32", "plaster:#b8c4cc", "glow:#ffe0b0"]))
        k.box("CeilingRail", (sx * 0.5, 0, h - 0.28), (0.03, L, 0.03), "metal:#c8ccd0")
        for y in range(-5, 6):
            k.box("RailHanger", (sx * 0.5, y, h - 0.15), (0.02, 0.02, 0.26), "metal:#c8ccd0")
            if y % 2:
                k.box("Strap", (sx * 0.5, y + 0.3, h - 0.4), (0.03, 0.06, 0.22), "plastic:#e3b505")
        for y in (-4.0, -2.8, -1.6, -0.4, 0.8, 2.0, 3.2, 4.4):
            S.bus_seat(k, (sx * 0.86, y, 0.15), 0)
        for y in (-3.4, -1.0, 1.4, 3.8):
            S.bus_pole(k, (sx * 0.4, y, 0.15), h - 0.15)
    k.box("Ceiling", (0, 0, h + 0.03), (w + 0.2, L, 0.06), "plastic:#eef0f2")
    for sx in (-1, 1):
        k.box("LightStrip", (sx * 0.85, 0, h - 0.02), (0.18, L - 0.6, 0.03), "glow:#f6fbff")
        k.light("BusLight", "AREA", (sx * 0.85, 0, h - 0.06), 260, (0.95, 0.98, 1.0), 1.0)
    for sx in (-1, 1):
        day = k.light("WindowDay", "AREA", (sx * (w / 2 + 0.6), 0, 1.5), 900 if not night else 40, (1.0, 0.96, 0.9), 2.0,
                      rot=(0, -90 * sx, 0))
        day.data.shape, day.data.size_y = "RECTANGLE", 9.0
    k.box("FrontWall", (0, L / 2 + 0.05, h / 2), (w, 0.1, h), "plastic:#2a2e33")
    k.box("BackWall", (0, -L / 2 - 0.05, h / 2), (w, 0.1, h), "plastic:#2a2e33")
    return S.Location("bus", Vector((0, 1.5, 1.2)), [(0.0, -1.0, 180), (0.0, 1.0, 0), (0.86, 0.8, 0)],
                      {"pos": (0.0, -4.6, 1.75), "lens": 22}, True, ["Inside a bus: the aisle runs along Y."])


def _studio(k, night, wall, floor, light):
    """A seamless photo-studio backdrop: floor sweeping up into the back wall, nothing else (portraits,
    dramatic single-figure panels). The halo light sits behind the figure on the wall."""
    k.box("StudioFloor", (0, 0, -0.05), (40, 40, 0.1), "plain:" + floor)
    for i in range(8):  # the sweep: a quarter circle of strips from the floor up into the wall
        a = math.radians(90 / 8 * (i + 0.5))
        r = 3.0
        k.box("Sweep", (0, 6.0 + r * math.sin(a), r - r * math.cos(a)), (40, 0.42, 0.06), "plain:" + floor, rot=(math.degrees(a), 0, 0))
    k.box("StudioWall", (0, 9.05, 8.0), (40, 0.1, 16.0), "plain:" + wall)
    k.light("Halo", "AREA", (0, 8.4, 1.8), light, (1.0, 0.98, 0.95), 3.0, rot=(-90, 0, 0))
    return S.Location("studio", Vector((0, 0, 1.3)), [(0.0, 0.0, 0), (-0.8, 0.6, 20), (0.8, 0.6, -20)],
                      {"pos": (0.0, -6.0, 1.5), "lens": 50}, True, ["A seamless studio backdrop: no set, only the figures."])


def studio_white(k, night):
    return _studio(k, night, "#f2f2f0", "#e8e8e6", 200)


def studio_dark(k, night):
    return _studio(k, night, "#2a2b2e", "#1c1d20", 120)


def open_sky(k, night):
    """Open sky over a flat roof edge seen from below: a low parapet and nothing above (heroic low angles)."""
    k.box("Roof", (0, 0, -0.05), (60, 60, 0.1), "concrete:#9a968e")
    k.box("Parapet", (0, 14, 0.5), (60, 0.3, 1.0), "concrete:#a8a49c")
    return S.Location("sky", Vector((0, 0, 1.5)), [(0.0, 0.0, 0), (-1.0, 0.5, 15), (1.0, 0.5, -15)],
                      {"pos": (0.0, -6.0, 1.0), "lens": 28}, False, ["A flat roof under open sky."])


def plaza(k, night):
    """A covered roof plaza: wide floor boards, long low walls of square panels on both sides, patio umbrellas
    and an open space-frame grid overhead (low camera, a figure from behind)."""
    w, d, h = 16.0, 40.0, 9.0
    k.box("Deck", (0, 0, -0.05), (w + 6, d, 0.1), "floorboards")
    for side in (-1, 1):
        for y in range(-18, 20, 2):  # the low walls: blocks of square panels
            k.box("WallBlock", (side * (w / 2), y, 1.0), (1.2, 1.96, 2.0), "plaster:#d8b49a")
            k.box("WallTop", (side * (w / 2), y, 2.05), (1.4, 1.96, 0.1), "concrete:#c9a58b")
            for z in (0.5, 1.5):
                k.box("Panel", (side * (w / 2 - 0.62), y, z), (0.02, 0.9, 0.85), "plaster:#e6c4aa")
        for y in (-6.0, 6.0, 16.0):
            g = k.group("Umbrella", (side * (w / 2 - 2.2), y, 0))
            k.cyl("Pole", (0, 0, 1.15), 0.03, 2.3, "metal:#d0d0d0", g)
            k.cyl("Canopy", (0, 0, 2.3), 1.3, 0.12, "fabric:#f4f2ee", g)
            k.cyl("Base", (0, 0, 0.04), 0.3, 0.08, "metal:#555555", g)
    for x in range(-int(w), int(w) + 1, 2):  # the space-frame grid overhead
        k.box("GridX", (x, 0, h), (0.08, d, 0.12), "metal:#cfcfcf")
    for y in range(-20, 21, 2):
        k.box("GridY", (0, y, h), (2 * w, 0.08, 0.12), "metal:#cfcfcf")
    k.box("Canopy", (0, 0, h + 0.3), (2 * w, d, 0.05), "plastic:#efefef")
    k.light("PlazaFill", "AREA", (0, 0, h - 0.5), 1500, (1.0, 0.97, 0.92), 12.0)
    return S.Location("plaza", Vector((0, 0, 1.4)), [(0.0, 0.0, 0), (-3.0, 7.0, 0), (3.0, 7.0, 0)],
                      {"pos": (0.0, -5.0, 1.2), "lens": 24}, True,
                      ["A covered roof plaza; walls of panels on both sides, umbrellas, a grid roof."])


def cell(k, night):
    """A prison cell: concrete walls, a steel bunk with a thin mattress along the left wall, a metal footlocker
    on it, a barred door on the right and a high window throwing a hard shaft of light."""
    w, d, h = 3.2, 4.0, 3.0
    k.box("Floor", (0, 0, -0.05), (w + 0.3, d + 0.3, 0.1), "concrete:#7d8186")
    k.box("Ceiling", (0, 0, h + 0.05), (w + 0.3, d + 0.3, 0.1), "concrete:#8c9095")
    k.box("WallBack", (0, d / 2 + 0.05, h / 2), (w + 0.3, 0.1, h), "concrete:#a2a7ad")
    k.box("WallLeft", (-w / 2 - 0.05, 0, h / 2), (0.1, d, h), "concrete:#9aa0a6")
    k.box("WallRightLow", (w / 2 + 0.05, 0.9, h / 2), (0.1, 2.2, h), "concrete:#9aa0a6")
    for y in (-1.7, -1.45, -1.2, -0.95, -0.7, -0.45):  # the barred door
        k.cyl("Bar", (w / 2 + 0.05, y, h / 2), 0.02, h, "metal:#3d4247")
    k.box("Window", (0, d / 2 - 0.01, 2.5), (0.9, 0.04, 0.45), "glow:#dfefff")
    for x in (-0.3, 0.0, 0.3):
        k.box("WindowBar", (x, d / 2 - 0.04, 2.5), (0.03, 0.03, 0.5), "metal:#3d4247")
    k.box("Bunk", (-w / 2 + 0.45, 0.3, 0.42), (0.85, 2.0, 0.06), "metal:#596068")
    for y in (-0.65, 1.25):
        for x in (-w / 2 + 0.07, -w / 2 + 0.83):
            k.box("BunkLeg", (x, y, 0.2), (0.05, 0.05, 0.4), "metal:#596068")
    k.box("Mattress", (-w / 2 + 0.45, 0.3, 0.5), (0.8, 1.9, 0.1), "fabric:#4f6a8a", round_edges=True)
    k.box("Footlocker", (-w / 2 + 0.4, 0.95, 0.67), (0.55, 0.45, 0.24), "metal:#5f6e5a", round_edges=True)
    k.box("Toilet", (w / 2 - 0.35, 1.6, 0.22), (0.4, 0.5, 0.44), "plastic:#c9cdd1", round_edges=True)
    shaft = k.light("WindowShaft", "SPOT", (0, d / 2 - 0.2, 2.5), 900 if not night else 300, (0.85, 0.92, 1.0), 0.1,
                    rot=(-120, 0, 0))
    shaft.data.spot_size = math.radians(35)
    k.light("CellFill", "AREA", (0, 0, h - 0.1), 160, (0.8, 0.88, 1.0), 2.0)
    return S.Location("cell", Vector((0, 0, 1.0)), [(-0.9, 0.3, 90), (0.6, -0.5, 0)],
                      {"pos": (0.9, -1.8, 0.4), "lens": 20}, True,
                      ["A prison cell: the bunk is along the left wall (-X), the barred door on the right."])


def dojo(k, night):
    """A Japanese room: a raised wooden dais, tatami floor, paper screens either side, a tall back panel with a
    round crest, and warm low sun slanting in from the right."""
    k.box("Tatami", (0, 0, -0.05), (8, 8, 0.1), "fabric:#b7a97c")
    for x in range(-3, 4):
        k.box("TatamiEdge", (x, 0, 0.002), (0.05, 8, 0.004), "plain:#3a3a30")
    k.box("Dais", (0, 0.6, 0.06), (3.2, 2.0, 0.12), "wood:#7a5232")
    k.box("BackPanel", (0, 2.3, 2.2), (2.6, 0.08, 4.4), "plaster:#9a7f62")
    k.cyl("Crest", (0, 2.25, 3.2), 0.75, 0.02, "plain:#4a3626", rot=(90, 0, 0))
    k.cyl("CrestInner", (0, 2.24, 3.2), 0.45, 0.02, "plaster:#9a7f62", rot=(90, 0, 0))
    for side in (-1, 1):
        for i in range(3):
            x = side * (1.6 + i * 0.95)
            k.box("Shoji", (x, 2.3, 1.6), (0.9, 0.05, 3.2), "plaster:#efe6d2")
            for z in (0.6, 1.2, 1.8, 2.4):
                k.box("ShojiRail", (x, 2.27, z), (0.9, 0.02, 0.03), "wood:#5a3c24")
            k.box("ShojiStile", (x, 2.27, 1.6), (0.03, 0.02, 3.2), "wood:#5a3c24")
    for z in (1.3, 1.6, 1.9):  # dark bands across the back
        k.box("Band", (0, 2.2, z), (2.6, 0.02, 0.12), "plain:#2a211a")
    sun = k.light("LowSun", "SUN", (3, -2, 4), 3.5 if not night else 0.3, (1.0, 0.82, 0.6), 1.0, rot=(70, 0, 60))
    k.light("DojoFill", "AREA", (0, -1.5, 3.2), 220, (1.0, 0.9, 0.78), 3.0)
    return S.Location("dojo", Vector((0, 0.6, 0.8)), [(0.0, 0.6, 0), (-1.0, 0.0, 0), (1.0, 0.0, 0)],
                      {"pos": (0.0, -3.5, 1.0), "lens": 35}, True, ["A Japanese room with a dais in front of a crested back panel."])


LOCATIONS = {
    "street": street, "park": park, "bedroom": bedroom, "living_room": living_room, "kitchen": kitchen,
    "classroom": classroom, "office": office, "cafe": cafe, "shop": shop, "hallway": hallway,
    "alley": alley, "warehouse": warehouse, "bus": bus,
    "studio_white": studio_white, "studio_dark": studio_dark, "sky": open_sky, "plaza": plaza, "cell": cell, "dojo": dojo,
}
ALIASES = {"room": "bedroom", "corridor": "hallway", "backstreet": "alley", "alleyway": "alley", "factory": "warehouse", "bus_interior": "bus", "train": "bus",
           "storage": "warehouse", "studio": "studio_white", "white": "studio_white", "void": "studio_dark", "dark": "studio_dark",
           "black": "studio_dark", "rooftop_plaza": "plaza", "prison": "cell", "prison_cell": "cell", "japanese_room": "dojo",
           "temple_room": "dojo"}
