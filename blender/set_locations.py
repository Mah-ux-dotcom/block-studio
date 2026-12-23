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


def _prism(k, name, loc, w, d, h, mat):
    """A gable roof: ridge along x."""
    import bpy  # type: ignore
    me = bpy.data.meshes.new(name)
    x, y = w / 2, d / 2
    me.from_pydata([(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0), (-x, 0, h), (x, 0, h)], [],
                   [(3, 2, 1, 0), (0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5)])
    me.materials.append(k.m.get(mat))
    obj = bpy.data.objects.new(name, me)
    k.coll.objects.link(obj)
    obj.location = loc
    return obj


def house(k, x, y, night, wall, trim, door):
    """A two-floor toy house facing -Y, with a porch, shuttered windows and flower boxes."""
    w, d, h = 7.4, 5.0, 5.4
    k.box("House", (x, y + d / 2, h / 2), (w, d, h), "plastic:" + wall)
    for i in range(12):  # siding
        k.box("Siding", (x, y - 0.01, 0.4 + i * 0.44), (w, 0.03, 0.025), "plastic:" + S.darker(wall))
    k.box("Base", (x, y + d / 2, 0.15), (w + 0.2, d + 0.2, 0.3), "concrete:#b9b4aa")
    _prism(k, "Roof", (x, y + d / 2, h), w + 0.9, d + 1.1, 2.1, "plastic:" + trim)
    k.box("Chimney", (x + 2.2, y + d / 2 + 0.6, h + 1.7), (0.7, 0.7, 1.9), "brick")
    glass = "glow:#ffdf9a" if night else "plastic:#a9bccb"
    for wx, wz in ((-2.35, 1.75), (2.35, 1.75), (-2.35, 4.05), (0, 4.05), (2.35, 4.05)):
        k.box("WindowFrame", (x + wx, y - 0.05, wz), (1.25, 0.12, 1.5), "plastic:#f4f4f2")
        k.box("Pane", (x + wx, y - 0.10, wz), (1.05, 0.06, 1.3), glass)
        k.box("Bar", (x + wx, y - 0.14, wz), (0.06, 0.04, 1.3), "plastic:#f4f4f2")
        k.box("Bar", (x + wx, y - 0.14, wz), (1.05, 0.04, 0.06), "plastic:#f4f4f2")
        for s in (-1, 1):
            k.box("Shutter", (x + wx + s * 0.85, y - 0.05, wz), (0.4, 0.08, 1.5), "plastic:" + trim)
        k.box("FlowerBox", (x + wx, y - 0.25, wz - 0.88), (1.3, 0.34, 0.24), "plastic:#6b3f22")
        for j in range(6):
            k.ball("Flower", (x + wx - 0.52 + j * 0.21, y - 0.28, wz - 0.70), 0.2, "plastic:" + ("#e8427c", "#f5d23c", "#3fae49")[j % 3])
    k.box("Door", (x, y - 0.06, 1.35), (1.1, 0.12, 2.1), "plastic:" + door)
    k.ball("Knob", (x + 0.4, y - 0.16, 1.3), 0.11, "plastic:#e6c34a")
    k.box("PorchFloor", (x, y - 0.85, 0.15), (2.9, 1.7, 0.3), "concrete:#cfc9bd")
    k.box("PorchRoof", (x, y - 0.85, 2.85), (3.1, 1.9, 0.18), "plastic:#f4f4f2")
    for s in (-1, 1):
        k.box("PorchPost", (x + s * 1.3, y - 1.6, 1.5), (0.18, 0.18, 2.6), "plastic:#f4f4f2")


def toy_tree(k, x, y, h):
    k.cyl("Trunk", (x, y, h / 2), 0.2, h, "plastic:#6b3f22")
    for dx, dy, dz, s in ((0, 0, 0.7, 2.5), (0.95, 0.1, 0.2, 1.8), (-0.95, -0.1, 0.25, 1.9), (0.1, -0.75, 0.1, 1.7), (0, 0.6, 0.2, 1.8)):
        k.ball("Crown", (x + dx, y + dy, h + dz), s, "plastic:#2f9a36")


def neighborhood(k, night):
    """A bright toy suburb: a pavement along x with houses behind it and a road in front."""
    k.box("Lawn", (0, 0, -0.06), (120, 120, 0.1), "plain:#35a02f")
    k.box("Sidewalk", (0, 0, 0.0), (120, 3.2, 0.12), "concrete:#aeb0b4")
    for i in range(-24, 25):
        k.box("Joint", (i * 2.4, 0, 0.061), (0.04, 3.2, 0.004), "plain:#85878c")
    k.box("Curb", (0, -1.75, 0.02), (120, 0.3, 0.16), "concrete:#dedad0")
    k.box("Road", (0, -5.9, -0.03), (120, 8.0, 0.1), "concrete:#54565e")
    for i in range(-15, 16):
        k.box("LaneMark", (i * 4, -5.9, 0.023), (2.0, 0.16, 0.01), "plain:#f2d13a")
    k.box("FarWalk", (0, -11.2, 0.0), (120, 2.4, 0.12), "concrete:#c9c5bc")
    looks = [("#f0c65a", "#8c2f2a", "#1f4fc0"), ("#3a3f49", "#c22f2f", "#1f8f86"), ("#8fb7d8", "#f4f4f2", "#c22f2f"), ("#e79aa6", "#5a3a78", "#f4f4f2"), ("#8fae6a", "#5b3a22", "#e2b53a")]
    k.rng.shuffle(looks)
    for i in range(-2, 3):
        x = i * 11.0
        house(k, x, 6.6, night, *looks[i % 5])
        k.box("Path", (x, 3.4, 0.0), (1.3, 3.8, 0.1), "concrete:#d8d3c8")
        for j in range(12):  # picket fence with a gap at the path
            fx = x - 4.6 + j * 0.8
            if abs(fx - x) > 0.95:
                k.box("Picket", (fx, 2.1, 0.45), (0.16, 0.06, 0.9), "plastic:#f7f7f5")
        for s in (-1, 1):
            k.box("Rail", (x + s * 2.95, 2.13, 0.55), (3.6, 0.05, 0.1), "plastic:#f7f7f5")
        toy_tree(k, x + 5.5, 4.4, k.rng.uniform(2.6, 3.3))
        k.cyl("MailPost", (x + 1.35, 1.95, 0.5), 0.05, 1.0, "plastic:#6b3f22")
        k.box("Mailbox", (x + 1.35, 1.95, 1.08), (0.3, 0.5, 0.3), "plastic:#2b5fd0", round_edges=True)
        toy_tree(k, x + 1.0, -14.5, 3.0)
    for x, color in ((-8.5, "#1f4fc0"), (9.5, "#c22f2f")):
        S.car(k, (x, -7.6, 0), 90, color)
    if night:
        for x in (-12, 0, 12):
            S.street_lamp(k, (x, -1.4, 0.06), night)
    return S.Location("neighborhood", Vector((0, 0, 1.4)), [(0, 0, 0), (1.4, 0.2, 0), (-1.4, 0.2, 0)],
                      {"pos": (2.5, -9.5, 1.9), "lens": 28}, False)


LOCATIONS = {
    "neighborhood": neighborhood,
    "street": street, "park": park, "bedroom": bedroom, "living_room": living_room, "kitchen": kitchen,
    "classroom": classroom, "office": office, "cafe": cafe, "shop": shop, "hallway": hallway,
}
ALIASES = {"room": "bedroom", "neighbourhood": "neighborhood"}
