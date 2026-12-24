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
                      notes=["The TV is on the left wall, facing the sofa."])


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
    return S.Location("office", Vector((0, 0.6, 1.1)), [(0.8, -1.4, 10), (-1.1, -1.1, -10), (2.4, -1.6, -30)],
                      {"pos": (1.5, -4.0, 1.7), "lens": 20}, True)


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
    for i in range(5):
        k.box("Notice", (1.5, -3.6 + i * 0.3, 1.5 + (i % 2) * 0.2), (0.01, 0.2, 0.28), "plain:#f5f5f0")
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
        inner, outer = side * (road_w / 2 + 0.13), side * (road_w / 2 + 4.0)
        k.joints(min(inner, outer), max(inner, outer), -length / 2, length / 2, 1.0, 1.0, 0.0, z=0.153)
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


def alley(k, night):
    """Narrow back alley between two brick buildings, closed by a wall at the far end."""
    r, half, y0, y1 = k.rng, 1.9, -7.5, 8.5
    floor = k.box("Floor", (0, (y0 + y1) / 2, -0.05), (half * 2 + 0.2, y1 - y0, 0.1), "pavers:#989184")
    for x0, x1 in ((-half, -0.15), (0.15, half)):
        k.joints(x0, x1, y0, y1, 0.6, 0.4)
    # drain down the middle, manhole, cracks and potholes holding rain water
    k.box("Drain", (0, (y0 + y1) / 2, 0.002), (0.3, y1 - y0, 0.01), "concrete:#7d776d")
    k.lines("DrainSlots", [[(-0.09, y0 + 0.1 * i, 0.011), (0, y0 + 0.1 * i, 0.011), (0.09, y0 + 0.1 * i, 0.011)]
                           for i in range(int((y1 - y0) / 0.1)) if (i // 9) % 3 == 0])
    k.cyl("Manhole", (-0.85, -1.9, 0.006), 0.36, 0.02, "metal:#55585c")
    k.cyl("ManholeLid", (-0.85, -1.9, 0.014), 0.29, 0.02, "metal:#6a6e73")
    cracks = []
    for _ in range(9):
        x, y, a = r.uniform(-1.6, 1.6), r.uniform(-5, 6), r.uniform(0, 6.28)
        pts = [(x, y, 0.004)]
        for _ in range(r.randint(3, 6)):
            a += r.uniform(-0.8, 0.8)
            x, y = min(max(x + math.cos(a) * 0.13, -1.8), 1.8), y + math.sin(a) * 0.13
            pts.append((x, y, 0.004))
        cracks.append(pts)
    k.lines("Cracks", cracks)
    k.pothole(floor, 1.0, -0.9, 0.44, 0.62)
    k.pothole(floor, -0.8, 2.6, 0.32, 0.4)

    for side, h, brick in ((-1, 9.5, "brick:#8c4a32"), (1, 8.0, "brick:#7a5546")):
        x = side * half
        k.box("Building", (x + side * 2, (y0 + y1) / 2 + 0.5, h / 2), (4, y1 - y0 + 1, h), brick)
        k.box("Plinth", (x - side * 0.02, (y0 + y1) / 2, 0.2), (0.08, y1 - y0, 0.4), "concrete:#77736c")
        k.box("Cornice", (x - side * 0.08, (y0 + y1) / 2, h - 0.1), (0.3, y1 - y0, 0.25), "concrete:#a39d92")
        k.brick_patches(x, y0, y1, 0.45, 4.5, 22, side)
        for z in (3.6, 6.2):
            for y in (-5.2, -2.2, 0.8, 3.8, 6.6):
                lit = r.random() < (0.5 if night else 0.0)
                k.box("Window", (x - side * 0.01, y, z), (0.05, 0.9, 1.3), "glow:#ffd7a0" if lit else "paint:#39434e")
                for dy in (-0.45, 0, 0.45):
                    k.box("WindowFrame", (x - side * 0.04, y + dy, z), (0.05, 0.05, 1.3), "paint:#cfc8ba")
                for dz in (-0.65, 0, 0.65):
                    k.box("WindowFrame", (x - side * 0.04, y, z + dz), (0.05, 0.95, 0.05), "paint:#cfc8ba")
                k.box("Sill", (x - side * 0.08, y, z - 0.72), (0.18, 1.15, 0.08), "concrete:#a39d92")

    # far end: a wall with a coping, and the back of another building behind it
    k.box("EndWall", (0, y1 + 0.1, 1.5), (half * 2, 0.2, 3.0), "brick:#6e3b2a")
    k.box("Coping", (0, y1 + 0.1, 3.05), (half * 2, 0.32, 0.12), "concrete:#a39d92")
    k.box("FarBuilding", (0, y1 + 7, 4), (14, 4, 8), "plaster:#b9b3a6")
    for x in (-1.2, 0.2, 1.6):
        k.box("FarWindow", (x, y1 + 4.98, 5.4), (0.8, 0.05, 1.2), "glow:#ffd7a0" if night else "paint:#4b5662")

    # left wall: fire escape
    metal = "metal:#3a3d41"
    for z in (2.9, 5.5):
        k.box("EscapeFloor", (-half + 0.45, 2.2, z), (0.9, 3.0, 0.06), metal)
        for zz in (0.5, 0.95):
            k.box("EscapeRail", (-half + 0.88, 2.2, z + zz), (0.035, 3.0, 0.035), metal)
        for i in range(9):
            k.box("EscapePost", (-half + 0.88, 0.72 + i * 0.37, z + 0.48), (0.025, 0.025, 0.95), metal)
        for y in (0.9, 3.5):
            k.box("EscapeBrace", (-half + 0.4, y, z - 0.35), (1.05, 0.04, 0.04), metal, rot=(0, -42, 0))
    for dy in (-0.2, 0.2):
        k.box("Ladder", (-half + 0.7, 0.95 + dy, 4.0), (0.04, 0.04, 3.2), metal)
    for i in range(10):
        k.box("Rung", (-half + 0.7, 0.95, 2.6 + i * 0.3), (0.03, 0.4, 0.03), metal)

    # right wall: steel door with a lamp, pipes, air conditioners, meter box
    k.box("DoorFrame", (half - 0.03, 1.2, 1.08), (0.1, 1.1, 2.16), "paint:#5a5f63")
    k.box("Door", (half - 0.07, 1.2, 1.04), (0.06, 0.94, 2.0), "paint:#4f6b62")
    k.box("DoorPlate", (half - 0.11, 1.2, 0.3), (0.02, 0.8, 0.35), "metal:#8a8f94")
    k.box("DoorHandle", (half - 0.13, 0.84, 1.05), (0.06, 0.04, 0.2), "metal:#c0c4c8")
    k.box("Step", (half - 0.25, 1.2, 0.06), (0.5, 1.3, 0.12), "concrete:#8d897f")
    k.box("LampArm", (half - 0.15, 1.2, 2.55), (0.3, 0.05, 0.05), metal)
    k.cyl("LampShade", (half - 0.32, 1.2, 2.5), 0.16, 0.12, metal)
    k.ball("LampBulb", (half - 0.32, 1.2, 2.43), 0.12, "glow:#ffe2b0")
    k.light("AlleyLamp", "POINT", (half - 0.4, 1.2, 2.3), 160 if night else 15, (1.0, 0.82, 0.55), 0.2)
    if night:
        k.light("AlleyFar", "AREA", (0, 6.5, 4.5), 220, (0.55, 0.68, 1.0), 2.0)
        k.light("AlleyNear", "AREA", (0, -5.5, 4.5), 160, (0.6, 0.72, 1.0), 2.0)
    for y, rad in ((-0.4, 0.06), (-0.2, 0.04), (5.4, 0.07)):
        k.cyl("Pipe", (half - 0.1, y, 4.0), rad, 8.0, "metal:#7c7468")
        for z in (0.7, 2.4, 4.1, 5.8):
            k.cyl("PipeRing", (half - 0.1, y, z), rad + 0.02, 0.07, "metal:#5f594f")
    for side, y, z in ((1, 3.2, 2.55), (1, -3.4, 2.5), (-1, -2.6, 2.6)):
        x = side * half
        k.box("AirCon", (x - side * 0.22, y, z), (0.4, 0.85, 0.6), "paint:#d5d3cb")
        k.cyl("AirConFan", (x - side * 0.43, y - 0.12, z), 0.22, 0.02, "paint:#4a4d50", rot=(0, 90, 0))
        k.cyl("AirConHub", (x - side * 0.445, y - 0.12, z), 0.06, 0.02, "paint:#d5d3cb", rot=(0, 90, 0))
        k.box("AirConFeet", (x - side * 0.2, y, z - 0.35), (0.4, 0.7, 0.05), metal)
    k.box("MeterBox", (half - 0.08, -1.3, 1.4), (0.16, 0.45, 0.6), "paint:#8c9195")

    # things against the walls; the middle stays free for the cast
    g = k.group("Dumpster", (-half + 0.5, 4.0, 0))
    k.box("Body", (0, 0, 0.65), (0.85, 1.7, 0.95), "paint:#3f6b57", g)
    k.box("Lid", (0.02, 0, 1.17), (0.95, 1.76, 0.07), "paint:#2c4a3d", g, rot=(0, 6, 0))
    for dy in (-0.6, -0.2, 0.2, 0.6):
        k.box("Rib", (0.44, dy, 0.65), (0.05, 0.07, 0.9), "paint:#35594a", g)
    for dy in (-0.7, 0.7):
        for dx in (-0.3, 0.3):
            k.cyl("Wheel", (dx, dy, 0.09), 0.09, 0.06, "plastic:#1d1d1f", g, rot=(0, 90, 0))
    for x, y, s in ((-1.45, 2.75, 0.55), (-1.2, 2.45, 0.42), (1.45, 4.3, 0.5)):
        k.trash_bag((x, y, 0), s * 1.15)
    for x, y, z, rot in ((1.5, 2.45, 0, 4), (1.48, 2.45, 0.42, -7), (1.45, 3.0, 0, 12), (-1.55, -3.6, 0, -6)):
        c = k.group("Crate", (x, y, z), rot)
        k.box("CrateCore", (0, 0, 0.21), (0.44, 0.44, 0.38), "wood:#7a5a36", c)
        for dz in (0.06, 0.21, 0.36):
            k.box("Slat", (0, 0, dz), (0.5, 0.5, 0.09), "wood:#a67c4b", c)
    p = k.group("Pallet", (-half + 0.24, -0.9, 0.56))
    p.rotation_euler.y = math.radians(14)
    for i in range(6):
        k.box("PalletBoard", (0.05, 0, -0.5 + i * 0.2), (0.025, 1.1, 0.12), "wood:#a67c4b", p)
    for dy in (-0.5, 0, 0.5):
        k.box("PalletBeam", (0, dy, 0), (0.08, 0.08, 1.12), "wood:#8a6438", p)
    S.bin_(k, (-1.55, 0.6, 0))
    for y, z, tilt, col in ((-2.0, 1.6, 2, "#e8dcc0"), (-1.55, 1.5, -3, "#c9553f"), (6.2, 1.6, 1, "#e8dcc0")):
        k.box("Poster", (-half + 0.01, y, z), (0.02, 0.4, 0.58), "paint:" + col, rot=(tilt, 0, 0))
    # cables across the gap, sagging
    k.lines("Cables", [[(-half + 2 * half * t, y + dy * t, z - 0.5 * math.sin(math.pi * t)) for t in (i / 14 for i in range(15))]
                       for y, dy, z in ((3.5, 0.8, 5.2), (3.7, 0.6, 5.0), (6.8, -0.7, 4.4), (-0.5, 0.9, 5.6))])
    return S.Location("alley", Vector((0, 1.5, 1.4)), [(0.0, 0.0, 0), (0.5, 1.4, 20), (-0.4, 2.0, -20)],
                      {"pos": (0.25, -6.2, 1.55), "lens": 24}, False, True)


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


LOCATIONS = {
    "street": street, "alley": alley, "park": park, "bedroom": bedroom, "living_room": living_room, "kitchen": kitchen,
    "classroom": classroom, "office": office, "cafe": cafe, "shop": shop, "hallway": hallway,
}
ALIASES = {"room": "bedroom"}
