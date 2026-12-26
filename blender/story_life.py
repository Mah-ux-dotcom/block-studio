"""Life behind the story: people with somewhere to go, pupils at their desks, traffic, clouds and birds (runs inside Blender).

Rules, so that nobody is ever there without a reason:
- who may be around comes from story_logic.bystanders: private rooms, lonely moments and monster scenes stay empty;
- everybody does something of their own (walks past, talks to a friend, shops, sits in class) instead of facing the camera;
- a crowd only gathers when the line says so, and then it stands around what happens and looks at it;
- whoever would hide the characters, walk into them or bump into the camera during a shot is left out of the whole shot."""
from __future__ import annotations

import math
import random

import bpy  # type: ignore
from mathutils import Vector  # type: ignore

import anim_logic as A
import clip_logic as C
import story_logic as G
from story_kit import car, link

STEP = 1.25  # metres a full-size walker covers in one cycle of the walking pose


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def turn_to(a, b):
    """Heading of somebody at a who faces b (0 faces -Y)."""
    return math.degrees(math.atan2(b[0] - a[0], -(b[1] - a[1])))


def between(angle):
    return (angle + 180) % 360 - 180


def standing(style, t, luck):
    """A calm pose with its own habits: arms crossed, hands on the hips, looking at a phone, talking with the hands."""
    p = C.idle((t / 2.8 + luck) % 1)
    both = ("Left", "Right")
    if style == "talk":
        k = 0.5 + 0.5 * math.sin(t * 2.3 + luck * 9)
        p.update({"RightUpperArm": C.limb("Right", 22 + 26 * k, 8), "RightLowerArm": C.elbow(48 + 34 * k), "LeftUpperArm": C.limb("Left", 10 + 12 * (1 - k), 6), "LeftLowerArm": C.elbow(26 + 20 * (1 - k)), "Head": C.lean(3 * math.sin(t * 3.1 + luck * 5), 7 * math.sin(t * 1.3 + luck * 3))})
    elif style == "listen":
        p.update({"Head": C.lean(3 + 4 * max(0, math.sin(t * 2.6 + luck * 7)), 4 * math.sin(t * 0.9 + luck))})
    elif style == "phone":
        p.update({"RightUpperArm": C.limb("Right", 34, 4), "RightLowerArm": C.elbow(78 + 3 * math.sin(t * 5)), "Head": C.lean(18, -8)})
    elif style == "hips":
        p.update({**{s + "UpperArm": C.limb(s, -16, 34) for s in both}, "LeftLowerArm": (-28, 0, -58), "RightLowerArm": (-28, 0, 58)})
    elif style == "crossed":
        p.update({"LeftUpperArm": (-34, 0, -20), "RightUpperArm": (-38, 0, 20), "LeftLowerArm": (-60, 0, -52), "RightLowerArm": (-56, 0, 52)})
    elif style == "reach":  # taking something from a shelf or a locker
        k = smooth(0.5 + 0.9 * math.sin(t * 1.5 + luck * 6))
        p.update({"RightUpperArm": C.limb("Right", 58 + 26 * k, 4), "RightLowerArm": C.elbow(42 - 30 * k), "Head": C.lean(-4 + 8 * k, 6 * math.sin(t * 1.1))})
    elif style == "work":  # hands on a counter or a keyboard
        p.update({**{s + "UpperArm": C.limb(s, 34 + 5 * math.sin(t * 6 + (0 if s == "Left" else 2.4)), 3) for s in both}, **{s + "LowerArm": C.elbow(52) for s in both}, "Head": C.lean(11, 9 * math.sin(t * 0.8 + luck * 5))})
    elif style == "cheer":
        k = abs(math.sin(t * 5 + luck * 9))
        p.update({**{s + "UpperArm": C.limb(s, 140 + 24 * k, 14) for s in both}, **{s + "LowerArm": C.elbow(24) for s in both}, "root": (0, 0, 0.10 * k)})
    return p


def seated(t, luck, size, hand_up=False):
    p = {**{s + "UpperLeg": C.limb(s, 86, 3) for s in ("Left", "Right")}, **{s + "LowerLeg": C.knee(84) for s in ("Left", "Right")}, "root": (0, 0, 0.56 / (A.STUD * size) - 2.0)}
    p.update({"LeftUpperArm": C.limb("Left", 48, -4), "LeftLowerArm": C.elbow(48), "RightUpperArm": C.limb("Right", 46 + 4 * math.sin(t * 7 + luck * 9), -4), "RightLowerArm": C.elbow(50),
              "Head": C.lean(5 + 6 * math.sin(t * 0.9 + luck * 9), 16 * math.sin(t * 0.7 + luck * 20))})
    if hand_up:
        p.update({"RightUpperArm": C.limb("Right", 168 + 5 * math.sin(t * 5), 6), "RightLowerArm": C.elbow(6), "Head": C.lean(-8)})
    return p


class Actor:
    """who: "folk", "kids" or "car"; where(t) -> (x, y, z, heading, metres walked or None, pose name)."""

    def __init__(self, who, where, low=False):
        self.who, self.where, self.low, self.body = who, where, low, None


def walker(who, x, start, way, speed, a, b, axis="y", wrap=True, z=0.12):
    """Along a line from a to b. wrap: come back in at the other end (far away); otherwise stop there."""
    def where(t):
        s = start + way * speed * t
        s = a + (s - a) % (b - a) if wrap else max(a, min(b, s))
        gone = abs(s - start) if not wrap else speed * t
        moving = wrap or a < s < b
        heading = (180 if way > 0 else 0) if axis == "y" else (90 if way > 0 else -90)
        if not moving:  # there: turn aside, to a locker or a shelf, never stand and stare
            since = t - ((b if way > 0 else a) - start) / (way * speed)
            side = 90 if x > -0.4 else -90
            return (*((x, s) if axis == "y" else (s, x)), z, heading + (side - heading) * smooth(since / 0.5), None, "reach")
        x0, y0 = (x, s) if axis == "y" else (s, x)
        return x0, y0, z, heading, gone if moving else None, "stand"
    return Actor(who, where)


def still(who, x, y, heading, style, z=0.03, low=False):
    return Actor(who, lambda t: (x, y, z, heading, None, style), low)


def pair(who, x, y, turn, z=0.03, gap=0.95):
    """Two friends in conversation."""
    a = math.radians(turn)
    dx, dy = math.cos(a) * gap / 2, math.sin(a) * gap / 2
    return [still(who, x - dx, y - dy, turn_to((x - dx, y - dy), (x + dx, y + dy)) + 14, "talk", z), still(who, x + dx, y + dy, turn_to((x + dx, y + dy), (x - dx, y - dy)) - 14, "listen", z)]


class Life:
    def __init__(self, world, lines):
        self.world, self.cars, self.shots = world, [], {}
        kinds = [G.bystanders(x) for x in lines]
        places = {x["place"] for x, k in zip(lines, kinds) if k != "none"}
        self.runs = self._runs(lines)
        if "town" in places or "home" in places:
            paints = ((0.80, 0.14, 0.14), (0.15, 0.35, 0.80), (0.93, 0.74, 0.18), (0.20, 0.55, 0.35), (0.92, 0.92, 0.94), (0.30, 0.32, 0.38), (0.93, 0.50, 0.16))
            first = [car(world.K, f"Drive{i}", (0, 0, -60), 0, c, "Parked") for i, c in enumerate(paints)]
            self.cars = [(o, k) for k, o in enumerate(first + [link(bpy.data.objects.new(o.name, o.data)) for o in first])]
            for o, _ in self.cars:
                o.hide_render = True
        self.birds = [link(bpy.data.objects.new(f"Bird{i}", m)) for i, m in enumerate([self._bird(world.K)] * 7)] if any(p not in G.INDOOR for p in {x["place"] for x in lines}) else []
        for o in self.birds:
            o.hide_render, o.visible_shadow = True, False

    @staticmethod
    def _bird(K):
        me = bpy.data.meshes.new("Bird")
        me.from_pydata([(0, -0.25, 0), (0, 0.25, 0), (0.55, 0.08, 0.16), (-0.55, 0.08, 0.16), (1.0, 0.22, 0.05), (-1.0, 0.22, 0.05)], [], [(0, 2, 1), (0, 1, 3), (2, 4, 1), (3, 1, 5)])
        me.materials.append(K.flat((0.16, 0.17, 0.22), 0.8))
        return me

    @staticmethod
    def _runs(lines):
        """The first line of every stretch that stays in one place at one time: life goes on across its cuts."""
        out, first = [], 0
        for i, x in enumerate(lines):
            if i and (lines[i - 1]["place"], lines[i - 1]["time"]) != (x["place"], x["time"]):
                first = i
            out.append(first)
        return out

    # ------------------------------------------------------------ who is around
    def cast_of(self, line, first):
        """Everybody who could be around this place, busy with their own lives."""
        r, kind, place = random.Random(first * 7 + 3), G.bystanders(line), line["place"]
        if kind == "none":
            return []
        few = kind == "few"
        out = []
        if place in ("town", "home"):
            for x, way, speed in ((5.15, 1, 1.15), (3.72, -1, 1.3), (-3.72, 1, 1.25), (-5.15, -1, 1.05)):  # both pavements, both ways, everybody in their lane
                y = -24 + r.uniform(0, 4)
                while y < 50:
                    out.append(walker("folk", x, y, way, speed, -24, 52))
                    y += r.uniform(14, 26) if few else r.uniform(8, 15) if x > 0 else r.choice((3.4, 6.0, 9.0))  # never a queue behind the characters
            for x, y, turn in ((-7.2, 10.6, 80), (7.1, 25.6, 100), (-7.1, 34.6, 90)) if not few else ():  # neighbours in front of their doors
                out += pair("folk", x, y, turn, 0.1)
            if line["action"] != "run" and not line["drive"]:
                for x, way in ((1.6, 1), (-1.6, -1)):
                    y = -45 + r.uniform(0, 8)
                    while y < 105:
                        a = walker("car", x, y, way, 6.5, -45, 110, z=0.05)
                        out.append(a)
                        y += r.uniform(38, 60) if few else r.uniform(12, 26)
        elif place == "tower":
            for y, way, speed in ((-0.2, 1, 1.2), (1.6, -1, 1.1)):
                for k in range(1 if few else 6):
                    out.append(walker("folk", y, -12 + k * 4.3 + r.uniform(0, 1.6), way, speed, -13, 13, "x", z=0.03))
        elif place == "park":
            for x, way, speed in ((0.95, 1, 1.15), (-0.85, -1, 1.2)):
                for k in range(1 if few else 5):
                    out.append(walker("folk", x, -20 + k * 11 + r.uniform(0, 5), way, speed, -24, 34, z=0.03))
            for k in range(1 if few else 4):
                out.append(walker("folk", 7.5 + (k % 2) * 1.1, -16 + k * 8 + r.uniform(0, 3), 1 if k % 2 else -1, 1.2, -20, 20, "x", z=0.03))
            if not few:
                out += pair("folk", -4.2, 5.0, 20) + pair("folk", 5.0, 12.5, 160)
        elif place == "hallway":
            for k in range(1 if few else 2):
                out.append(walker("kids", -0.82, 0.6 + k * 2.6 + r.uniform(0, 0.4), 1, 1.05, 0.0, 6.3, wrap=False, z=0.0))
            for k in range(1):
                out.append(walker("kids", 0.05, 6.5, -1, 0.95, 1.9, 6.6, wrap=False, z=0.0))
            out += [still("kids", 0.80, 1.05, 90, "reach", 0.0), *pair("kids", 0.92, 3.4, 90, 0.0, 1.0)]
        elif place == "classroom":
            up = r.randrange(6)
            for k, (x, y) in enumerate(((2.3, 1.0), (-2.7, 1.0), (2.3, -0.35), (-2.7, -0.35), (1.0, 1.0), (-1.0, 1.0), (1.0, -0.35), (-1.0, -0.35), (2.3, -1.7), (-2.7, -1.7), (1.0, -1.7), (-1.0, -1.7))):
                out.append(still("kids", x, y - 0.47, 180, "seat up" if k == up else "seat", 0.0, True))
        elif place == "cafe":
            for x, y, side in ((-2.6, 0.8, 1), (-2.6, 0.8, -1), (1.2, -1.4, 1), (-0.6, -0.2, -1), (-2.6, -1.0, 1), (-0.8, -2.0, -1))[:2 if few else 6]:
                out.append(still("folk", x + side * 0.55, y, -90 * side, "seat", 0.0, True))
            out += [still("folk", 0.35, 2.72, 0, "work", 0.0), still("folk", 1.9, 2.72, 0, "work", 0.0), still("folk", -0.95, 2.35, 90, "phone", 0.0)]
        elif place == "shop":
            out += [still("folk", -1.72, 1.7, -90, "reach", 0.0), still("folk", -0.72, 2.2, 90, "reach", 0.0), still("folk", 0.85, 1.4, -90, "reach", 0.0), still("folk", 1.55, 0.2, 90, "reach", 0.0), still("folk", 3.25, -2.2, -90, "work", 0.0), still("folk", -3.3, 1.2, 90, "reach", 0.0),
                    walker("folk", 2.55, -2.8, -1, 0.7, -3.6, 1.4, "x", False, 0.0)][:2 if few else 7]
        elif place == "office":
            for k, (x, y, turn) in enumerate(((-2.2, 1.95, 0), (0.0, 1.95, 0), (2.2, 1.95, 0), (-2.2, -0.75, 180), (2.2, -0.75, 180))[:2 if few else 5]):
                out.append(still("folk", x, y, turn, "seat", 0.0, True))
            out.append(still("folk", -3.2, 0.6, -90, "talk", 0.0)) if not few else None
        elif place == "bakery":
            out += [still("folk", 1.75, 1.35, 90, "talk", 0.0), still("folk", -2.05, 1.05, 180, "work", 0.0)][:1 if few else 2]
        return out

    def gathering(self, focus, place):
        """A crowd that came for a reason: rings around what happens, everybody looking at it, open toward the camera."""
        out, r = [], random.Random(4)
        for ring, (radius, count) in enumerate(((2.7, 7), (3.7, 9), (4.7, 12), (5.7, 14))):
            for k in range(count):
                a = math.radians(-28 + 236 * (k + 0.5 * (ring % 2)) / (count - 1) + r.uniform(-3, 3))
                at = place.world(math.cos(a) * radius + r.uniform(-0.15, 0.15) + focus[0], math.sin(a) * radius + r.uniform(-0.15, 0.15) + focus[1])
                out.append(still("folk", at.x, at.y, turn_to(at, place.world(*focus)) + r.uniform(-7, 7), r.choice(("listen", "listen", "stand", "crossed", "talk", "hips")), 0.12 if abs(at.x) > 3.2 else 0.03))
        return out

    # ------------------------------------------------------------ one shot
    def plan(self, shot, line, index, seen):
        """seen: [(camera position, camera direction, [positions of the characters])] during the shot. Decides once who takes part."""
        first = self.runs[index]
        place = self.world.places[line["place"]]
        t0 = shot["start"] - self.world.starts[first] + 3.0
        length = shot["end"] - shot["start"]
        actors = self.cast_of(line, first)
        if self.gathers(line):
            focus = (0, 0.2) if line["who"] else (0, 9.0)
            if not line["who"]:
                actors = [a for a in actors if a.who == "car"]
            else:
                actors = []
            actors += [a for a in self.gathering(focus, place) if abs(a.where(0)[0]) < 5.6 or line["place"] != "town"]
        pools = {"folk": [f for f, _ in self.world.folk], "kids": [f for f, _ in self.world.kids], "car": [c for c, _ in self.cars]}
        used = {k: 0 for k in pools}
        out = []
        for a in actors:
            k = used[a.who]
            used[a.who] += 1  # counted even when left out: everybody stays the same person from shot to shot
            if k >= len(pools[a.who]):
                continue
            a.body = pools[a.who][k]
            if self.free(a, line, seen, t0, length):
                out.append(a)
        self.shots[id(shot)] = (t0, out)

    @staticmethod
    def free(actor, line, seen, t0, length):
        """Is this one in the picture's background for the whole shot, and in nobody's way?"""
        big = actor.who == "car"
        near, lens, wide = (2.4, 3.6, 1.7) if big else (0.95, 1.9, 0.62)
        gather = Life.gathers(line)
        for k, (cam, ahead, cast) in enumerate(seen):
            t = t0 + length * k / (len(seen) - 1)
            x, y, *_ = actor.where(t)
            p = Vector((x, y))
            c = Vector(cam[:2])
            away = p - c
            flat = Vector(ahead[:2])
            if actor.low and away.length < 1.75:
                return False
            if away.length < lens + (1.2 if not cast else 0) or away.dot(flat) < 0.25 * away.length * flat.length:
                return False
            for q in cast:
                q = Vector(q[:2])
                if (p - q).length < near:
                    return False
                way = q - c
                along = away.dot(way) / max(1e-6, way.length_squared)
                if 0 < along < 1 and (away - way * along).length < (0.36 if actor.low else wide):
                    return False
            if gather and cast and away.dot(flat) < min((Vector(q[:2]) - c).dot(flat) for q in cast) - 0.2 and not big:
                return False  # the side toward the camera stays open
        return True

    @staticmethod
    def gathers(line):
        return line["crowd"] == "people" and line["place"] in G.SQUARES

    def pieces(self):
        """Every object that may move behind the characters."""
        return [o for f in (*self.world.folk, *self.world.kids) for o in f[0].items.values()] + [o for o, _ in self.cars]

    def clear(self, but=(), crowded=False):
        """Everybody goes home, except those in but. Only changes are written: every write makes Blender rebuild an object."""
        for f, _ in (*(() if crowded else self.world.folk), *self.world.kids):
            if f not in but:
                f.show(False)
        for o, _ in self.cars:
            if o not in but and not o.hide_render:
                o.hide_render = True

    def show(self, shot, line, t, cast):
        """t seconds into the shot; cast: where the characters are."""
        t0, actors = self.shots[id(shot)]
        self.clear([a.body for a in actors], line["place"] in ("skyview", "temple") or line["crowd"] in ("kneel", "rise"))
        t += t0
        since = t - t0
        taken = {(round(a.where(0)[0], 1), round(a.where(0)[1], 1)) for a in actors if a.low}
        for (x, y), desk in self.world.desks.get(line["place"], {}).items():  # a desk for every pupil; the empty ones stand aside
            for o in desk:
                hidden = line["action"] != "place" and abs(x) < 1.9 and (x, round(y - 0.47, 1)) not in taken
                if o.hide_render != hidden:
                    o.hide_render = hidden
        notice = line["crowd"] == "notice" or line["crowd"] == "people" and not self.gathers(line)
        for a in actors:
            slow = t
            if notice and a.who != "car":  # they walk on more slowly, stop and turn round
                slow = t0 + min(since, 0.9) - 0.45 * smooth(min(since, 0.9) / 0.9) * min(since, 0.9)
            x, y, z, heading, gone, style = a.where(slow)
            if a.who == "car":
                a.body.location, a.body.rotation_euler = (x, y, z), (0, 0, math.radians(heading))
                if a.body.hide_render:
                    a.body.hide_render = False
                continue
            f = a.body
            stopped = smooth((since - 0.5) / 0.4) if notice else 0.0
            if style.startswith("seat"):
                pose = seated(t, f.luck, f.size, style == "seat up")
            elif gone is None:
                pose = standing(style if style != "stand" else getattr(f, "habit", "stand"), t, f.luck)
            else:
                pose = C.walk((gone / (STEP * f.size) + f.luck) % 1)
                if getattr(f, "habit", "") == "phone":
                    pose.update({k: v for k, v in standing("phone", t, f.luck).items() if k in ("RightUpperArm", "RightLowerArm", "Head")})
                if stopped:
                    rest = standing("listen", t, f.luck)
                    pose = {b: tuple(p + (q - p) * stopped for p, q in zip(pose.get(b, (0, 0, 0)), rest.get(b, (0, 0, 0)))) for b in {*pose, *rest}}
            look = 6 * math.sin(t * 0.8 + f.luck * 20)
            curious = stopped if notice else 0.75 if self.gathers(line) else 0.6 * smooth(math.sin(t * 0.9 + f.luck * 30)) if f.luck < 0.2 and not style.startswith("seat") else 0.0
            if cast and curious:
                want = between(turn_to((x, y), min(cast, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2)) - heading)
                if notice:
                    heading += max(-100, min(100, want)) * 0.55 * stopped
                    want *= 0.45
                look += (max(-68, min(68, want)) - look) * curious
            f.at(x, y, z, heading, pose, (0, look))

    def sky(self, line, t, still=False):
        """Birds far away, by day."""
        on = line["place"] not in G.INDOOR and line["time"] in ("day", "sunset") and not still and line["action"] == "place"
        cam = self.world.cam
        fwd = cam.matrix_world.to_3x3() @ Vector((0, 0, -1))
        flat = Vector((fwd.x, fwd.y, 0)).normalized()
        right = Vector((flat.y, -flat.x, 0))
        for i, o in enumerate(self.birds):
            o.hide_render = not on
            if on:
                o.location = cam.location + flat * (38 + 3 * (i % 3)) + right * (-13 + 2.6 * t + 1.5 * i + (i % 2)) + Vector((0, 0, 9.5 + 1.1 * (i % 3) + 0.4 * math.sin(t * 1.7 + i)))
                o.rotation_euler = (0, 0, math.atan2(right.y, right.x) + math.pi / 2)
                o.scale = (0.75, 0.75, 0.75 * 3.2 * math.sin(t * 9 + i * 1.7))


__all__ = ["Life", "standing", "seated", "STEP", "smooth"]
