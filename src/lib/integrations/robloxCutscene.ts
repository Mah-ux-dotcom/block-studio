/**
 * Roblox Studio cutscene generator (pure; unit-tested, compiled with luau-compile and played against a mock engine).
 *
 * Produces one Luau chunk for execute_luau or Studio's command bar (edit mode, plugin security) that builds,
 * inside workspace.BlockTales_<scene>:
 *  - a blockout set for the location,
 *  - the cast as blocky avatars built from plain parts, with drawn faces (robloxAvatar.ts),
 *  - a server Script that keeps the player's own avatar out of the picture and starts the clock,
 *  - a LocalScript that plays the story plan: acting, faces, word captions, voice track and cameras.
 * The plan is storyPlan.ts, the same one the Blender animation uses, so both versions cut and act alike.
 * Nothing here depends on uploaded animations, meshes or images. Scenes of one story stand apart in the
 * place and play one after another. Press Play and record the screen.
 *
 * NOT RUN IN ROBLOX STUDIO: only generated, unit-tested, compiled, and run against a mock of the API.
 */
import { luauString } from "./luau";
import { wordCaptions, type Cue } from "./animationPlan";
import { planStory, type Emotion, type StoryBeat } from "./storyPlan";
import { avatarParts, FACE_MARKS, JOINTS, robloxLook, shirtMarks, type Mark, type V3 } from "./robloxAvatar";
export { robloxLook } from "./robloxAvatar";

export interface CutsceneCharacter { name: string; spec?: Record<string, unknown>; }
export interface CutsceneParams {
 sceneName?: string; location?: string; timeOfDay?: string; characters: CutsceneCharacter[]; cues: Cue[]; intro?: number; outro?: number;
 /** place in the story, from 1: scenes with a lower number play first */ order?: number;
 /** the uploaded dialogue.wav (rbxassetid) and where this scene starts in it */ voiceId?: string; voiceFrom?: number; musicId?: string;
 /** how the scene before ended */ mood?: Emotion;
}

const r3 = (v: number) => Math.round(v * 1000) / 1000 || 0;
const vec = (v: V3) => `Vector3.new(${v.map(r3).join(", ")})`;
const col = (c: number[]) => `Color3.new(${c.map(r3).join(", ")})`;
const add = (a: V3, b: V3): V3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const sub = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const mul = (a: V3, s: number): V3 => [a[0] * s, a[1] * s, a[2] * s];
const size = (a: V3) => Math.hypot(...a);
const norm = (a: V3): V3 => mul(a, 1 / (size(a) || 1));
const lerp = (a: V3, b: V3, k: number): V3 => add(a, mul(sub(b, a), k));

// ---- staging and cameras: blender/roblox_animation.py (stage_beats, story_camera) in studs
const M = 1 / 0.33; // studs in a metre: the shot distances are the Blender ones
const VIEW: V3 = [0, 0, -1], ACROSS: V3 = [-1, 0, 0];
const SPEED: Partial<Record<string, number>> = { walk: 1.5 * M, run: 3.4 * M };
export interface Mark3 { mark: V3; facing: number }
/** Marks side by side across the camera, turned a little towards each other. Facing in degrees, 0 = to the camera. */
export function stageMarks(n: number, z = 0): Mark3[] {
 return Array.from({ length: n }, (_, i) => {
  const x = -(i - (n - 1) / 2) * 5.2;
  return { mark: [r3(x), 0, z + (n > 2 ? Math.abs(x) * 0.3 : 0)] as V3, facing: n < 2 ? 0 : x > 0.1 ? 28 : x < -0.1 ? -28 : 0 };
 });
}
export interface Place { from: V3; to: V3; facing: number; hidden: boolean }
export interface Setup { places: Place[]; travel: V3 }
/** Where everybody is in one beat; walkers cross the picture through the subject's mark, one behind the other. */
export function stageBeat(b: StoryBeat, marks: Mark3[], scales: number[]): Setup {
 const paces = b.acts.map((a, i) => a.hidden ? 0 : (SPEED[a.action] ?? 0) * scales[i]);
 const way = mul(ACROSS, b.side), travel = mul(way, Math.min(24, Math.max(0, ...paces) * (b.end - b.start)));
 const lead = marks[Math.min(b.subject, marks.length - 1)].mark;
 const hugging = b.acts.map((_, i) => i).filter(i => b.acts[i].action === "hug" && !b.acts[i].hidden);
 let behind = 0;
 const places = b.acts.map((a, i): Place => {
  if (!a.hidden && paces[i]) {
   if (i !== b.subject) behind++;
   const at = sub(lead, mul(way, i === b.subject ? 0 : 3.5 * behind));
   return { from: sub(at, mul(travel, 0.5)), to: add(at, mul(travel, 0.5)), facing: way[0] > 0 ? -90 : 90, hidden: false };
  }
  if (hugging.length === 2 && hugging.includes(i)) { // chest to chest, side on to the camera
   const s = marks[i].mark[0] >= marks[hugging.find(k => k !== i)!].mark[0] ? 1 : -1, x = (marks[hugging[0]].mark[0] + marks[hugging[1]].mark[0]) / 2 + s * 0.85;
   return { from: [x, 0, marks[i].mark[2]], to: [x, 0, marks[i].mark[2]], facing: s * 78, hidden: false };
  }
  return { from: marks[i].mark, to: marks[i].mark, facing: marks[i].facing, hidden: !!a.hidden };
 });
 return { places, travel };
}
export interface Shot { from: V3; to: V3; look0: V3; look1: V3; fov: number }
const fovOf = (lens: number) => 2 * Math.atan(18 / lens) * 180 / Math.PI;
/** The camera of one beat, framed for a vertical picture (a wide window simply shows more at the sides). */
export function shotOf(b: StoryBeat, setup: Setup, scales: number[]): Shot {
 const here = b.acts.map((_, i) => i).filter(i => !b.acts[i].hidden); if (!here.length) here.push(0);
 const heads = setup.places.map((p, i): V3 => add(lerp(p.from, p.to, 0.5), [0, (4.6 - (b.acts[i].action === "sit" ? 1.5 : 0)) * scales[i], 0]));
 const s = Math.min(b.subject, heads.length - 1), k = scales[s] * M, side = b.side;
 const middle = mul(here.reduce((a, i) => add(a, heads[i]), [0, 0, 0] as V3), 1 / here.length);
 const spread = Math.max(...here.map(i => Math.abs(heads[i][0] - middle[0])));
 const down = (v: V3, d: number): V3 => [v[0], v[1] - d, v[2]];
 if (b.shot === "establishing" || b.shot === "wide" || b.shot === "two_shot") {
  const two = b.shot === "two_shot", need = (2 * spread + 1.7 * M) / 0.42, reach = two ? need : Math.max(need * 1.2, 5.4 * M);
  const look = down(middle, 0.42 * k), way = norm(add(VIEW, mul(ACROSS, side * (two ? 0.15 : 0.55))));
  const from = add(add(look, mul(way, reach)), [0, two ? 0 : 0.7 * M, 0]);
  return { from, to: lerp(from, look, 0.06), look0: look, look1: look, fov: fovOf(50) };
 }
 const head = heads[s], moving = size(setup.travel) > 0.6, ahead = moving ? norm(setup.travel) : VIEW;
 let look: V3, way: V3, reach: number;
 if (b.shot === "track") {
  look = down(head, 0.55 * k); way = add(VIEW, mul(ACROSS, side * 0.12)); reach = 4.3 * k;
  if (here.length > 1) { look = down(middle, 0.5 * k); reach = Math.max(reach, (2 * spread + 1.0 * M) / 0.42); }
 } else if (b.shot === "full") { look = down(head, 0.62 * k); way = add(add(ahead, mul(VIEW, moving ? 0.55 : 0)), mul(ACROSS, side * 0.45)); reach = 4.4 * k; }
 else if (b.shot === "over" && here.length > 1) {
  const other = heads[here.find(i => i !== s)!], gap: V3 = [other[0] - head[0], 0, other[2] - head[2]];
  look = down(head, 0.12 * M); way = add(norm(gap), mul(VIEW, 0.75)); reach = size(gap) + 0.9 * M;
 } else {
  const face = b.shot === "face";
  look = down(head, (face ? 0.10 : 0.22) * k); way = add(add(mul(ahead, 0.9), mul(VIEW, 0.6)), mul(ACROSS, side * (face ? 0.22 : 0.45))); reach = (face ? 1.9 : 2.7) * k;
 }
 const lift = (b.shot === "full" && b.angle === "low" ? -0.13 : b.angle === "low" ? -0.30 : b.angle === "high" ? 0.42 : 0.02) * reach;
 const from = add(add(look, mul(norm(way), reach)), [0, lift, 0]);
 from[1] = Math.max(from[1], 0.7);
 if (moving) { const half = mul(setup.travel, 0.5); return { from: sub(from, half), to: add(from, half), look0: sub(look, half), look1: add(look, half), fov: fovOf(50) }; }
 return { from, to: lerp(from, look, b.shot === "face" ? 0.09 : 0.05), look0: look, look1: look, fov: fovOf(50) };
}

const SETS: Record<string, { floor: string; floorColor: V3; interior: boolean; wall?: string; wallColor?: V3; props: string; }> = {
 bedroom: { floor: "WoodPlanks", floorColor: [0.55, 0.38, 0.24], interior: true, wall: "SmoothPlastic", wallColor: [0.75, 0.8, 0.9], props: "bed" },
 living_room: { floor: "WoodPlanks", floorColor: [0.5, 0.35, 0.22], interior: true, wall: "SmoothPlastic", wallColor: [0.9, 0.85, 0.75], props: "sofa" },
 kitchen: { floor: "Marble", floorColor: [0.9, 0.9, 0.88], interior: true, wall: "SmoothPlastic", wallColor: [0.95, 0.93, 0.85], props: "counter" },
 classroom: { floor: "WoodPlanks", floorColor: [0.6, 0.45, 0.3], interior: true, wall: "SmoothPlastic", wallColor: [0.85, 0.88, 0.75], props: "desks" },
 office: { floor: "Fabric", floorColor: [0.35, 0.38, 0.42], interior: true, wall: "SmoothPlastic", wallColor: [0.9, 0.9, 0.9], props: "desks" },
 cafe: { floor: "WoodPlanks", floorColor: [0.5, 0.33, 0.2], interior: true, wall: "Brick", wallColor: [0.65, 0.35, 0.28], props: "tables" },
 shop: { floor: "SmoothPlastic", floorColor: [0.85, 0.85, 0.85], interior: true, wall: "SmoothPlastic", wallColor: [0.95, 0.95, 0.95], props: "shelves" },
 hallway: { floor: "Marble", floorColor: [0.8, 0.8, 0.78], interior: true, wall: "SmoothPlastic", wallColor: [0.8, 0.85, 0.9], props: "lockers" },
 neighborhood: { floor: "Grass", floorColor: [0.21, 0.63, 0.18], interior: false, props: "houses" },
 street: { floor: "Concrete", floorColor: [0.62, 0.62, 0.62], interior: false, props: "buildings" },
 park: { floor: "Grass", floorColor: [0.3, 0.55, 0.25], interior: false, props: "trees" },
};

/** Luau that builds the blockout set into `root`. */
function setLuau(location: string, time: string): string[] {
 const sky = time === "night" ? "Color3.new(0.07, 0.09, 0.22)" : time === "dusk" ? "Color3.new(1, 0.62, 0.4)" : "Color3.new(0.6, 0.82, 1)";
 const s = SETS[location] || SETS.street;
 const L: string[] = [
  "local function block(name, size, pos, color, material, parent)",
  "  local p = Instance.new(\"Part\"); p.Name = name; p.Anchored = true; p.Size = size; p.Position = O + pos",
  "  p.Color = color; p.Material = material or Enum.Material.SmoothPlastic; p.TopSurface = Enum.SurfaceType.Smooth; p.BottomSurface = Enum.SurfaceType.Smooth",
  "  p.Parent = parent or set; return p",
  "end",
  `block("Floor", Vector3.new(${s.interior ? "44, 1, 64" : "360, 1, 160"}), Vector3.new(0, ${s.props === "houses" || s.props === "buildings" ? -0.7 : -0.5}, ${s.interior ? -16 : 20}), ${col(s.floorColor)}, Enum.Material.${s.floor})`,
 ];
 if (s.interior) {
  const w = col(s.wallColor || [0.9, 0.9, 0.9]); const m = `Enum.Material.${s.wall || "SmoothPlastic"}`;
  // open towards the camera; the cast stands at z = 0
  L.push(`block("BackWall", Vector3.new(44, 14, 1), Vector3.new(0, 7, 16.5), ${w}, ${m})`,
   `block("LeftWall", Vector3.new(1, 14, 40), Vector3.new(-22.5, 7, -4), ${w}, ${m}); block("RightWall", Vector3.new(1, 14, 40), Vector3.new(22.5, 7, -4), ${w}, ${m})`,
   `block("Ceiling", Vector3.new(44, 1, 64), Vector3.new(0, 14.5, -16), Color3.new(0.95, 0.94, 0.92))`,
   `block("Skirting", Vector3.new(44, 0.8, 0.3), Vector3.new(0, 0.4, 15.9), Color3.new(0.96, 0.95, 0.93))`,
   "for i = -1, 1, 2 do local lamp = block(\"Lamp\", Vector3.new(3, 0.4, 3), Vector3.new(i * 9, 13.8, 0), Color3.new(1, 0.95, 0.85), Enum.Material.Neon)",
   "  local light = Instance.new(\"PointLight\"); light.Range = 40; light.Brightness = 1.4; light.Color = Color3.new(1, 0.9, 0.75); light.Parent = lamp end",
   "local WHITE, WOOD, DARK = Color3.new(0.95, 0.95, 0.93), Color3.new(0.55, 0.36, 0.2), Color3.new(0.33, 0.2, 0.12)",
   `local function window(x) block("Frame", Vector3.new(7, 6, 0.4), Vector3.new(x, 7.6, 15.9), WHITE); block("Glass", Vector3.new(6.2, 5.2, 0.4), Vector3.new(x, 7.6, 15.8), ${sky})`,
   "  block(\"Bar\", Vector3.new(0.25, 5.2, 0.4), Vector3.new(x, 7.6, 15.7), WHITE); block(\"Bar\", Vector3.new(6.2, 0.25, 0.4), Vector3.new(x, 7.6, 15.7), WHITE)",
   "  for s = -1, 1, 2 do block(\"Curtain\", Vector3.new(1.6, 7.6, 0.5), Vector3.new(x + s * 4.1, 7.2, 15.5), Color3.new(0.8, 0.35, 0.35), Enum.Material.Fabric) end end",
   "local function picture(x, y, w, h, c) block(\"PictureFrame\", Vector3.new(w + 0.5, h + 0.5, 0.2), Vector3.new(x, y, 15.9), DARK); block(\"Picture\", Vector3.new(w, h, 0.2), Vector3.new(x, y, 15.8), c) end",
   "local function chair(x, z, back) block(\"Seat\", Vector3.new(2.4, 0.4, 2.4), Vector3.new(x, 1.8, z), WOOD); block(\"Back\", Vector3.new(2.4, 2.8, 0.4), Vector3.new(x, 3.3, z + back * 1.1), WOOD)",
   "  for a = -1, 1, 2 do for b = -1, 1, 2 do block(\"Leg\", Vector3.new(0.3, 1.7, 0.3), Vector3.new(x + a, 0.85, z + b), DARK) end end end",
   "local function desk(x, z, w, d) block(\"Top\", Vector3.new(w, 0.4, d), Vector3.new(x, 2.9, z), WOOD); for a = -1, 1, 2 do for b = -1, 1, 2 do block(\"Leg\", Vector3.new(0.4, 2.7, 0.4), Vector3.new(x + a * (w / 2 - 0.4), 1.35, z + b * (d / 2 - 0.4)), DARK) end end end",
   "local function shelf(x, z, w, colors) block(\"Case\", Vector3.new(w, 9, 2), Vector3.new(x, 4.5, z), DARK); for r = 0, 3 do block(\"Gap\", Vector3.new(w - 0.6, 1.8, 0.3), Vector3.new(x, 1.4 + r * 2.1, z - 0.95), Color3.new(0.2, 0.12, 0.08))",
   "  for k = 0, math.floor((w - 1) / 0.7) - 1 do block(\"Thing\", Vector3.new(0.5, 1.2 + (k * 7 + r) % 4 * 0.12, 0.5), Vector3.new(x - w / 2 + 0.8 + k * 0.7, 1.2 + r * 2.1, z - 1), Color3.fromHSV((k * 0.17 + r * 0.31) % 1, colors, 0.85)) end end end",
   "local function plant(x, z) block(\"Pot\", Vector3.new(1.6, 1.6, 1.6), Vector3.new(x, 0.8, z), Color3.new(0.85, 0.4, 0.2)); for k = 0, 2 do local leaf = block(\"Leaf\", Vector3.new(2.4, 2.4, 2.4), Vector3.new(x + (k - 1) * 0.7, 2.6 + k % 2 * 0.9, z), Color3.new(0.2, 0.6, 0.25)); leaf.Shape = Enum.PartType.Ball end end");
 }
 const props: Record<string, string[]> = {
  bed: ["block(\"Rug\", Vector3.new(16, 0.1, 10), Vector3.new(0, 0.05, 0), Color3.new(0.75, 0.6, 0.85), Enum.Material.Fabric)", "block(\"BedBase\", Vector3.new(8, 1.6, 12), Vector3.new(-14, 0.8, 9.5), DARK); block(\"Mattress\", Vector3.new(7.6, 1, 11.4), Vector3.new(-14, 2, 9.4), WHITE); block(\"Blanket\", Vector3.new(7.8, 0.6, 7.5), Vector3.new(-14, 2.5, 7.3), Color3.new(0.3, 0.45, 0.85), Enum.Material.Fabric)", "block(\"Pillow\", Vector3.new(5, 0.9, 2.2), Vector3.new(-14, 2.8, 13.8), WHITE); block(\"Headboard\", Vector3.new(8.2, 5, 0.6), Vector3.new(-14, 2.5, 15.6), DARK)", "window(-3); picture(-14, 9.5, 5, 3.4, Color3.new(0.95, 0.75, 0.25)); shelf(6, 15, 7, 0.65)", "desk(16, 13, 9, 4); chair(16, 9.5, -1); block(\"Lamp\", Vector3.new(0.4, 2, 0.4), Vector3.new(19, 4.1, 13.5), WHITE); block(\"Shade\", Vector3.new(1.5, 1.2, 1.5), Vector3.new(19, 5.4, 13.5), Color3.new(1, 0.85, 0.5), Enum.Material.Neon); picture(16, 9, 4, 5, Color3.new(0.3, 0.75, 0.7))"],
  sofa: ["block(\"Rug\", Vector3.new(20, 0.1, 11), Vector3.new(0, 0.05, 1), Color3.new(0.85, 0.75, 0.6), Enum.Material.Fabric)", "block(\"Sofa\", Vector3.new(14, 2.2, 5), Vector3.new(0, 1.1, 11.5), Color3.new(0.25, 0.5, 0.6), Enum.Material.Fabric); block(\"SofaBack\", Vector3.new(14, 3.4, 1.4), Vector3.new(0, 3.2, 14), Color3.new(0.22, 0.45, 0.55), Enum.Material.Fabric)", "for s = -1, 1, 2 do block(\"Arm\", Vector3.new(1.4, 3.2, 5), Vector3.new(s * 7.5, 1.6, 11.5), Color3.new(0.22, 0.45, 0.55), Enum.Material.Fabric); block(\"Cushion\", Vector3.new(2.6, 2.2, 0.9), Vector3.new(s * 4.5, 3.2, 12.8), Color3.new(0.95, 0.7, 0.25), Enum.Material.Fabric) end", "picture(0, 9.6, 9, 4, Color3.new(0.95, 0.55, 0.45)); window(-14); shelf(15, 15, 8, 0.6); plant(-9.8, 13.5); block(\"Stand\", Vector3.new(2, 2, 8), Vector3.new(-20.5, 1, 4), DARK); block(\"TV\", Vector3.new(0.4, 5, 8), Vector3.new(-20.6, 5, 4), Color3.new(0.05, 0.05, 0.07))"],
  counter: ["block(\"Counter\", Vector3.new(30, 3.2, 3), Vector3.new(-4, 1.6, 14.5), Color3.new(0.3, 0.55, 0.6)); block(\"Worktop\", Vector3.new(30.4, 0.4, 3.4), Vector3.new(-4, 3.4, 14.4), WHITE, Enum.Material.Marble)", "for i = 0, 6 do local x = -17 + i * 4.3; block(\"Handle\", Vector3.new(1.4, 0.2, 0.2), Vector3.new(x, 2.6, 12.9), WHITE); if math.abs(x + 3) > 4.4 then block(\"Cupboard\", Vector3.new(4, 3.4, 2), Vector3.new(x, 10.6, 15), Color3.new(0.35, 0.6, 0.65)) end end", "window(-3); block(\"Stove\", Vector3.new(4, 3.7, 3.4), Vector3.new(7, 1.85, 14.4), Color3.new(0.2, 0.2, 0.22)); block(\"Pot\", Vector3.new(1.8, 1.3, 1.8), Vector3.new(7, 4.4, 14.4), Color3.new(0.85, 0.25, 0.2)); block(\"Fridge\", Vector3.new(5, 9, 4), Vector3.new(17, 4.5, 14), Color3.new(0.92, 0.93, 0.95)); block(\"FridgeHandle\", Vector3.new(0.3, 3, 0.3), Vector3.new(15.2, 6, 11.9), DARK)", "desk(-15, 5, 7, 5); chair(-15, 9, 1); plant(20, 4)"],
  desks: ["block(\"BoardFrame\", Vector3.new(21, 7, 0.4), Vector3.new(0, 7.8, 15.9), WOOD); block(\"Board\", Vector3.new(20, 6, 0.4), Vector3.new(0, 7.8, 15.7), Color3.new(0.15, 0.36, 0.27)); for i = -1, 1 do block(\"Chalk\", Vector3.new(4, 0.15, 0.1), Vector3.new(i * 5.5, 8.6 + i * 0.7, 15.45), WHITE) end", "for x = -2, 2 do if x ~= 0 then desk(x * 7.5, 9, 5, 3); chair(x * 7.5, 6, -1) end end", "shelf(18, 15, 6, 0.7); block(\"Clock\", Vector3.new(2, 2, 0.4), Vector3.new(-14, 10.5, 15.8), WHITE); picture(-16, 6.5, 5, 3.6, Color3.new(0.95, 0.8, 0.3))"],
  tables: ["for _, x in ipairs({-16, -9, 9, 16}) do desk(x, 8, 4.5, 4.5); chair(x, 11.4, 1); block(\"Cup\", Vector3.new(0.7, 0.8, 0.7), Vector3.new(x + 1, 3.5, 7.4), WHITE) end", "block(\"Counter\", Vector3.new(18, 3.6, 3), Vector3.new(0, 1.8, 14.5), Color3.new(0.22, 0.4, 0.38)); block(\"Top\", Vector3.new(18.4, 0.4, 3.4), Vector3.new(0, 3.8, 14.4), WOOD); block(\"Machine\", Vector3.new(3, 2.6, 2), Vector3.new(-5, 5.3, 14.6), Color3.new(0.75, 0.2, 0.2))", "picture(3, 9.4, 11, 4, Color3.new(0.13, 0.15, 0.16)); for i = 0, 2 do block(\"Menu\", Vector3.new(7, 0.2, 0.1), Vector3.new(3, 8.4 + i, 15.6), WHITE) end; window(-15); window(16); for i = -1, 1 do block(\"Cord\", Vector3.new(0.1, 3, 0.1), Vector3.new(i * 6, 12.4, 12), DARK); local bulb = block(\"Bulb\", Vector3.new(1.6, 1.6, 1.6), Vector3.new(i * 6, 10.4, 12), Color3.new(1, 0.85, 0.55), Enum.Material.Neon); bulb.Shape = Enum.PartType.Ball end"],
  shelves: ["for _, x in ipairs({-16.5, -8.3, 0, 8.3, 16.5}) do shelf(x, 14.6, 7.6, 0.8) end", "for s = -1, 1, 2 do block(\"Island\", Vector3.new(6, 2.6, 4), Vector3.new(s * 13, 1.3, 6), WHITE); for k = 0, 11 do local sweet = block(\"Sweet\", Vector3.new(1.1, 1.1, 1.1), Vector3.new(s * 13 - 2.2 + k % 4 * 1.45, 3, 4.8 + k // 4 * 1.2), Color3.fromHSV(k * 0.13 % 1, 0.75, 1)); sweet.Shape = Enum.PartType.Ball end end", "block(\"Sign\", Vector3.new(16, 2.2, 0.5), Vector3.new(0, 11.6, 15.6), Color3.new(0.95, 0.35, 0.5), Enum.Material.Neon)"],
  lockers: ["for i = -7, 7 do if math.abs(i - 4) > 1 then block(\"Locker\", Vector3.new(2.7, 8.6, 2), Vector3.new(i * 2.9, 4.3, 15), Color3.fromHSV(0.58, 0.6, i % 2 == 0 and 0.75 or 0.68)); block(\"Vent\", Vector3.new(1.5, 0.15, 0.1), Vector3.new(i * 2.9, 7.4, 13.95), DARK); block(\"Lock\", Vector3.new(0.35, 0.6, 0.2), Vector3.new(i * 2.9 + 0.8, 4.6, 13.9), WHITE) end end", "block(\"Door\", Vector3.new(6, 9.4, 0.5), Vector3.new(11.6, 4.7, 15.8), Color3.new(0.8, 0.45, 0.25)); block(\"DoorGlass\", Vector3.new(2, 3, 0.3), Vector3.new(11.6, 6.6, 15.5), Color3.new(0.65, 0.8, 0.9)); picture(-8, 11.3, 10, 2, Color3.new(0.95, 0.75, 0.25)); plant(20, 13)"],
  buildings: ["block(\"Road\", Vector3.new(160, 0.2, 16), Vector3.new(0, 0.05, -14), Color3.new(0.2, 0.2, 0.22), Enum.Material.Asphalt)",
   "for i = -4, 4 do block(\"Building\", Vector3.new(16, 20 + (i % 3) * 8, 14), Vector3.new(i * 18, 10 + (i % 3) * 4, 26), Color3.fromHSV(((i + 5) * 0.11) % 1, 0.35, 0.8), Enum.Material.Brick) end",
   "for i = -4, 4 do local post = block(\"LampPost\", Vector3.new(0.6, 12, 0.6), Vector3.new(i * 18 + 9, 6, -5), Color3.new(0.15, 0.15, 0.15), Enum.Material.Metal); local l = Instance.new(\"PointLight\"); l.Range = 24; l.Parent = post end"],
  // the same toy suburb as blender/set_locations.py, seen from the road
  houses: ["block(\"Sidewalk\", Vector3.new(360, 0.3, 10), Vector3.new(0, -0.14, 0), Color3.new(0.68, 0.69, 0.71), Enum.Material.Concrete)",
   "for i = -24, 24 do block(\"Joint\", Vector3.new(0.12, 0.02, 10), Vector3.new(i * 7.3, 0.02, 0), Color3.new(0.52, 0.53, 0.55)) end",
   "block(\"Curb\", Vector3.new(360, 0.5, 0.9), Vector3.new(0, -0.18, -5.4), Color3.new(0.87, 0.85, 0.82), Enum.Material.Concrete)",
   "block(\"Road\", Vector3.new(360, 0.2, 24), Vector3.new(0, -0.08, -18), Color3.new(0.2, 0.2, 0.23), Enum.Material.Asphalt)",
   "for i = -15, 15 do block(\"LaneMark\", Vector3.new(6, 0.02, 0.5), Vector3.new(i * 12, 0.04, -18), Color3.new(0.95, 0.82, 0.23)) end",
   "local LOOKS = {{Color3.fromHex(\"f0c65a\"), Color3.fromHex(\"8c2f2a\"), Color3.fromHex(\"1f4fc0\")}, {Color3.fromHex(\"8fae6a\"), Color3.fromHex(\"5b3a22\"), Color3.fromHex(\"e2b53a\")}, {Color3.fromHex(\"8fb7d8\"), Color3.fromHex(\"f4f4f2\"), Color3.fromHex(\"c22f2f\")}, {Color3.fromHex(\"e79aa6\"), Color3.fromHex(\"5a3a78\"), Color3.fromHex(\"f4f4f2\")}, {Color3.fromHex(\"3a3f49\"), Color3.fromHex(\"c22f2f\"), Color3.fromHex(\"1f8f86\")}}",
   "local WHITE, GLASS = Color3.new(0.97, 0.97, 0.96), Color3.new(0.62, 0.78, 0.9)",
   "local function ball(name, size, pos, color) local p = block(name, Vector3.new(size, size, size), pos, color); p.Shape = Enum.PartType.Ball; return p end",
   "local function tree(x, z, h) block(\"Trunk\", Vector3.new(1.2, h, 1.2), Vector3.new(x, h / 2, z), Color3.new(0.42, 0.25, 0.13), Enum.Material.Wood)",
   "  for _, b in ipairs({{0, 2, 0, 8}, {2.9, 0.6, 0.3, 6}, {-2.9, 0.8, -0.3, 6}, {0.3, 0.3, -2.3, 5.4}, {0, 0.6, 1.8, 6}}) do ball(\"Crown\", b[4], Vector3.new(x + b[1], h + b[2], z + b[3]), Color3.new(0.18, 0.6, 0.21)) end end",
   "local function wedge(name, size, cf, color) local p = Instance.new(\"WedgePart\"); p.Name = name; p.Anchored = true; p.Size = size; p.CFrame = CFrame.new(O) * cf; p.Color = color; p.Material = Enum.Material.SmoothPlastic; p.Parent = set end",
   "for i = -2, 2 do local x, look = i * 34, LOOKS[i + 3]",
   "  block(\"House\", Vector3.new(24, 17, 14), Vector3.new(x, 8.5, 21), look[1])",
   "  for y = 1, 10 do block(\"Siding\", Vector3.new(24.1, 0.12, 14.1), Vector3.new(x, y * 1.6, 21), Color3.new(look[1].R * 0.8, look[1].G * 0.8, look[1].B * 0.8)) end",
   "  wedge(\"Roof\", Vector3.new(27, 7, 8.5), CFrame.new(x, 20.5, 16.75), look[2]); wedge(\"Roof\", Vector3.new(27, 7, 8.5), CFrame.new(x, 20.5, 25.25) * CFrame.Angles(0, math.pi, 0), look[2])",
   "  block(\"Door\", Vector3.new(3.4, 6.6, 0.3), Vector3.new(x, 4, 13.9), look[3]); ball(\"Knob\", 0.4, Vector3.new(x + 1.2, 3.8, 13.6), Color3.new(0.95, 0.8, 0.3))",
   "  block(\"Step\", Vector3.new(10, 0.8, 5), Vector3.new(x, 0.4, 11.5), Color3.new(0.85, 0.83, 0.79), Enum.Material.Concrete); block(\"PorchRoof\", Vector3.new(11, 0.6, 5.4), Vector3.new(x, 9, 11.4), WHITE)",
   "  for s = -1, 1, 2 do block(\"Post\", Vector3.new(0.6, 8, 0.6), Vector3.new(x + s * 4.7, 4.8, 9.3), WHITE)",
   "    for _, y in ipairs({5, 13}) do local wx = x + s * 7.6; block(\"Frame\", Vector3.new(4.4, 5, 0.3), Vector3.new(wx, y, 13.9), WHITE); block(\"Glass\", Vector3.new(3.8, 4.4, 0.3), Vector3.new(wx, y, 13.8), GLASS)",
   "      block(\"Bar\", Vector3.new(0.2, 4.4, 0.3), Vector3.new(wx, y, 13.7), WHITE); block(\"Bar\", Vector3.new(3.8, 0.2, 0.3), Vector3.new(wx, y, 13.7), WHITE)",
   "      for k = -1, 1, 2 do block(\"Shutter\", Vector3.new(1.2, 5, 0.3), Vector3.new(wx + k * 2.9, y, 13.8), look[2]) end end",
   "    block(\"Rail\", Vector3.new(11, 0.35, 0.2), Vector3.new(x + s * 8.7, 1.8, 6.5), WHITE) end",
   "  block(\"Path\", Vector3.new(4, 0.12, 9), Vector3.new(x, 0.03, 9), Color3.new(0.85, 0.83, 0.78), Enum.Material.Concrete)",
   "  for j = 0, 11 do local fx = x - 14 + j * 2.545; if math.abs(fx - x) > 2.8 then block(\"Picket\", Vector3.new(0.5, 2.8, 0.25), Vector3.new(fx, 1.4, 6.4), WHITE) end end",
   "  tree(x + 17, 13.5, 8.5); block(\"MailPost\", Vector3.new(0.4, 3, 0.4), Vector3.new(x + 4.1, 1.5, 5.9), Color3.new(0.42, 0.25, 0.13)); block(\"Mailbox\", Vector3.new(1, 1, 1.6), Vector3.new(x + 4.1, 3.4, 5.9), Color3.new(0.17, 0.37, 0.82)) end"],
  trees: ["for i = 1, 14 do local x, z = math.cos(i * 2.4) * (22 + i * 2), 16 + math.abs(math.sin(i * 2.4)) * (12 + i)",
   "  block(\"Trunk\", Vector3.new(1.4, 8, 1.4), Vector3.new(x, 4, z), Color3.new(0.4, 0.27, 0.15), Enum.Material.Wood)",
   "  local leaves = block(\"Leaves\", Vector3.new(8, 8, 8), Vector3.new(x, 10, z), Color3.new(0.2, 0.5, 0.2), Enum.Material.Grass); leaves.Shape = Enum.PartType.Ball end",
   "block(\"Path\", Vector3.new(8, 0.2, 160), Vector3.new(0, 0.05, 20), Color3.new(0.75, 0.68, 0.55), Enum.Material.Sand)",
   "block(\"Bench\", Vector3.new(8, 1, 2.5), Vector3.new(10, 2, 8), Color3.new(0.45, 0.3, 0.18), Enum.Material.Wood)"],
 };
 return [...L, ...(props[s.props] || [])];
}

/** The player side of a cutscene: one clock drives acting, faces, captions, voice and camera. Reads PLAN. */
const PLAYER = `
local RunService, Players, Lighting = game:GetService("RunService"), game:GetService("Players"), game:GetService("Lighting")
local folder = workspace:WaitForChild(PLAN.folder)
local O = folder:GetAttribute("Origin")
local cast = {}
for i, c in ipairs(PLAN.cast) do
  local model = folder:WaitForChild(c.name)
  local actor = {scale = c.scale, parts = {}, offsets = {}, limbs = {}, faces = {}, held = nil, shown = ""}
  while #model:GetChildren() < model:GetAttribute("Parts") do task.wait() end
  for _, part in ipairs(model:GetChildren()) do
    table.insert(actor.parts, part); table.insert(actor.offsets, part:GetAttribute("Offset")); table.insert(actor.limbs, part:GetAttribute("Limb"))
    if part.Name == "Held" then actor.held = part end
    if part.Name == "Face" then for _, group in ipairs(part:WaitForChild("Drawn"):GetChildren()) do actor.faces[group.Name] = group end end
  end
  cast[i] = actor
end

local function swing(t, hz, phase) return math.sin(t * 2 * math.pi * hz + (phase or 0)) end
-- the same body language as the Blender version (anim_logic.body_pose): degrees and studs
local function bodyPose(action, emotion, t, since, phase)
  local breath = swing(t, 0.3, phase)
  local p = {la = 3 * breath, ra = -3 * breath, ll = 0, rl = 0, las = 3, ras = 3, lean = 0, nod = 0, turn = 0, up = 0}
  if action == "walk" or action == "run" then
    local walk = action == "walk"
    local hz, amp = walk and 1.9 or 2.9, walk and 40 or 66
    local s = swing(t, hz, phase)
    p.ll, p.rl, p.la, p.ra, p.lean = amp * s, -amp * s, -amp * 1.05 * s, amp * 1.05 * s, walk and 2 or 11
    p.up = 0.14 * math.abs(swing(t, hz, phase + math.pi / 2))
  elseif action == "sit" then p.ll, p.rl, p.la, p.ra, p.up = 90, 90, 16 + 4 * breath, 16 - 4 * breath, -1.5
  elseif action == "talk" then
    local g = 0.5 + 0.5 * swing(t, 0.8, phase)
    p.ra, p.la, p.ras, p.las, p.nod = 10 + 34 * g, 6 + 18 * (1 - g), 10 + 12 * g, 8, 3 * swing(t, 1.6, phase)
  elseif action == "wave" then p.ra, p.ras = 170, 16 + 20 * swing(t, 2.2)
  elseif action == "cheer" or action == "jump" then
    p.la, p.ra, p.las, p.ras = 165 + 10 * swing(t, 3), 165 - 10 * swing(t, 3), 12, 12
    p.up = (action == "cheer" and 0.7 or 1.3) * math.abs(swing(t, 1.5))
  elseif action == "hug" then
    p.la, p.las, p.ras, p.lean, p.up = 74 + 3 * swing(t, 0.8, phase), -7, -7, 5, 0.05 * math.abs(swing(t, 0.8))
    p.ra = p.la
  elseif action == "point" then p.ra, p.lean = 88 + 3 * swing(t, 1.2), 4
  elseif action == "hold" then p.la, p.ra, p.nod = 64 + 2 * breath, 64 + 2 * breath, 12
  elseif action == "look_around" then p.turn, p.la, p.ra = 38 * swing(t, 0.45, phase), 6, -6
  elseif action == "cry" then p.nod, p.lean, p.la, p.ra = 14 + 2 * swing(t, 3.2), 8 + 1.5 * swing(t, 3.2), 22, 22
  elseif action == "startle" then
    p.la, p.ra, p.las, p.ras, p.lean = 30, 30, 28, 28, -7
    p.up = since < 0.35 and 0.9 * math.sin(math.pi * math.min(1, since / 0.35)) or 0
  end
  if emotion == "laugh" and action ~= "walk" and action ~= "run" then
    p.nod, p.up = -9 + 4 * swing(t, 3.4), p.up + 0.07 * math.abs(swing(t, 3.4))
  elseif emotion == "sad" and (action == "idle" or action == "talk" or action == "walk") then p.nod += 13
  elseif emotion == "scared" then
    p.turn += 1.6 * swing(t, 9)
    p.las = math.max(p.las, 9); p.ras = p.las
  end
  return p
end

local FACES = {calm = {"dot", "smile", "talk"}, happy = {"dot", "grin", "laugh"}, laugh = {"joy", "laugh", "grin"}, shock = {"wide", "o", "gasp", "up", "sweat"},
  scared = {"wide", "wobble", "o", "worried", "sweat"}, sad = {"dot", "frown", "talk", "worried"}, cry = {"shut", "wail", "wobble", "worried", "tears"}, angry = {"dot", "frown", "talk", "angry"}}
local function drawFace(actor, emotion, speaking, t, seed)
  local f = FACES[emotion] or FACES.calm
  local eyes, mouth = f[1], f[2]
  if eyes == "dot" and (t + seed * 0.37) % (3 + (seed % 7) * 0.3) < 0.12 then eyes = "shut" end
  if speaking and (0.5 + 0.5 * math.sin(t * 2 * math.pi * 7 + seed) * math.sin(t * 2 * math.pi * 1.3 + seed * 2)) * 1.4 > 0.45 then mouth = f[3] end
  local key = eyes .. mouth .. emotion
  if key == actor.shown then return end
  actor.shown = key
  local on = {["eyes_" .. eyes] = true, ["mouth_" .. mouth] = true}
  if f[4] then on["brows_" .. f[4]] = true end
  if f[5] then on[f[5]] = true end
  for name, group in pairs(actor.faces) do group.Visible = on[name] == true end
end

local J, rad, A = PLAN.joints, math.rad, CFrame.Angles
local function place(actor, p, position, facing)
  local s = actor.scale
  local function joint(from, to) return CFrame.new((J[to] - J[from]) * s) end
  local at = {}
  at.Root = CFrame.new(position + (J.Root + Vector3.new(0, p.up, 0)) * s) * A(0, rad(facing), 0)
  at.Torso = at.Root * joint("Root", "Torso") * A(-rad(p.lean), 0, 0)
  at.Head = at.Torso * joint("Torso", "Head") * A(0, rad(p.turn), 0) * A(-rad(p.nod), 0, 0)
  at.LeftArm = at.Torso * joint("Torso", "LeftArm") * A(0, 0, -rad(p.las)) * A(rad(p.la), 0, 0)
  at.RightArm = at.Torso * joint("Torso", "RightArm") * A(0, 0, rad(p.ras)) * A(rad(p.ra), 0, 0)
  at.LeftLeg = at.Root * joint("Root", "LeftLeg") * A(rad(p.ll), 0, 0)
  at.RightLeg = at.Root * joint("Root", "RightLeg") * A(rad(p.rl), 0, 0)
  local frames = table.create(#actor.parts)
  for i, limb in ipairs(actor.limbs) do frames[i] = at[limb] * actor.offsets[i] end
  workspace:BulkMoveTo(actor.parts, frames, Enum.BulkMoveMode.FireCFrameChanged)
end

local gui = Instance.new("ScreenGui")
gui.Name = PLAN.folder; gui.IgnoreGuiInset = true; gui.ResetOnSpawn = false; gui.Enabled = false
local label = Instance.new("TextLabel")
label.BackgroundTransparency = 1; label.AnchorPoint = Vector2.new(0.5, 0.5); label.Position = UDim2.fromScale(0.5, 0.6); label.Size = UDim2.fromScale(1, 0.065)
label.Font = Enum.Font.GothamBlack; label.TextScaled = true; label.TextColor3 = Color3.new(1, 1, 1); label.Text = ""; label.Parent = gui
local stroke = Instance.new("UIStroke"); stroke.Thickness = 5; stroke.Color = Color3.new(0, 0, 0); stroke.Parent = label
gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")

while workspace:GetAttribute("BlockTalesStart") == nil do workspace:GetAttributeChangedSignal("BlockTalesStart"):Wait() end
-- scenes with a lower number play first, one after the other
local t0, last = workspace:GetAttribute("BlockTalesStart"), true
for _, other in ipairs(workspace:GetChildren()) do
  local order = other:GetAttribute("BlockTalesOrder")
  if order and order < folder:GetAttribute("BlockTalesOrder") then t0 += other:GetAttribute("Seconds") end
  if order and order > folder:GetAttribute("BlockTalesOrder") then last = false end
end
local function sound(name, looped, volume)
  local id = tostring(folder:GetAttribute(name) or ""):match("%d+")
  if not id then return nil end
  local s = Instance.new("Sound")
  s.SoundId = "rbxassetid://" .. id; s.Looped = looped; s.Volume = volume; s.Parent = gui
  return s
end
local voice, music = sound("VoiceId", false, 1), sound("MusicId", true, 0.18)

local beat, word, begun = 1, 1, false
local camera = workspace.CurrentCamera
local connection
connection = RunService.RenderStepped:Connect(function()
  local t = workspace:GetServerTimeNow() - t0
  if t < 0 then return end
  if not begun then
    begun = true
    gui.Enabled = true; camera.CameraType = Enum.CameraType.Scriptable; Lighting.ClockTime = PLAN.clock
    if music then music:Play() end
  end
  if voice and t >= PLAN.intro then
    voice.TimePosition = PLAN.voiceFrom + t - PLAN.intro; voice:Play(); voice = nil
  end
  while beat < #PLAN.beats and t >= PLAN.beats[beat].t1 do beat += 1 end
  local b = PLAN.beats[beat]
  local k = math.clamp((t - b.t0) / math.max(0.01, b.t1 - b.t0), 0, 1)
  for i, actor in ipairs(cast) do
    local a = b.acts[i]
    if a.hidden then place(actor, bodyPose("idle", "calm", t, 0, 0), O + Vector3.new(0, -500, 0), 0)
    else
      place(actor, bodyPose(a.action, a.emotion, t, math.max(0, t - (b.s0 or b.t0)), (i - 1) * 1.3), O + a.from:Lerp(a.to, k), a.facing)
      drawFace(actor, a.emotion, b.speaker == i and t >= b.s0 and t < b.s1, t, (i - 1) * 5 + 1)
      if actor.held then actor.held.Transparency = a.action == "hold" and 0 or 1 end
    end
  end
  camera.FieldOfView = b.fov
  camera.CFrame = CFrame.lookAt(O + b.from:Lerp(b.to, k), O + b.look0:Lerp(b.look1, k))
  while word < #PLAN.words and t >= PLAN.words[word][2] do word += 1 end
  local w = PLAN.words[word]
  label.Text = w and t >= w[1] and t < w[2] and w[3] or ""
  if t >= b.t1 and beat == #PLAN.beats then
    connection:Disconnect(); label.Text = ""
    if music then music:Stop() end
    if last then print("BlockTales: the story has finished.") else gui.Enabled = false end
  end
end)
`;

/** Server Script: no player avatars in the picture, then one shared start time for every scene. */
const starterScript = `-- BlockTales cutscene start (generated).
local Players = game:GetService("Players")
Players.CharacterAutoLoads = false
local function clear(player)
  if player.Character then player.Character:Destroy() end
  player.CharacterAdded:Connect(function(character) task.defer(function() character:Destroy() end) end)
end
for _, player in ipairs(Players:GetPlayers()) do clear(player) end
Players.PlayerAdded:Connect(clear)
if #Players:GetPlayers() == 0 then Players.PlayerAdded:Wait() end
if workspace:GetAttribute("BlockTalesStart") == nil then workspace:SetAttribute("BlockTalesStart", workspace:GetServerTimeNow() + 4) end
`;

const cleanName = (s: unknown, fallback: string, n: number) => String(s ?? "").replace(/[^\w \-]/g, "").trim().slice(0, n) || fallback;
const markLuau = (m: Mark) => `{${[m.x, m.y, m.w, m.h, m.rot].map(r3).join(", ")}, ${col(m.color)}, ${m.cut ? luauString(m.cut) : "nil"}, ${m.text ? luauString(m.text) : "nil"}, ${m.square ? "true" : "nil"}}`;

/** Everything the player script needs, as a Luau table. */
export function planLuau(p: CutsceneParams, names: string[], folder: string) {
 const intro = p.intro ?? 1.2, outro = p.outro ?? 1.5;
 const plan = planStory(p.cues, p.characters.slice(0, 8).map(c => c.name), { intro, outro, mood: p.mood });
 const scales = p.characters.slice(0, 8).map(c => robloxLook(c.spec || {}).scale);
 const marks = stageMarks(names.length);
 const beats = plan.map(b => {
  const setup = stageBeat(b, marks, scales), shot = shotOf(b, setup, scales);
  const acts = b.acts.map((a, i) => { const q = setup.places[i]; return `{action = "${a.action}", emotion = "${a.emotion}", from = ${vec(q.from)}, to = ${vec(q.to)}, facing = ${r3(q.facing)}${q.hidden ? ", hidden = true" : ""}}`; });
  return `{t0 = ${b.start}, t1 = ${b.end}, ${b.speech ? `s0 = ${b.speech[0]}, s1 = ${b.speech[1]}, ` : ""}${b.speaker === null ? "" : `speaker = ${b.speaker + 1}, `}from = ${vec(shot.from)}, to = ${vec(shot.to)}, look0 = ${vec(shot.look0)}, look1 = ${vec(shot.look1)}, fov = ${r3(shot.fov)},\n  acts = {${acts.join(", ")}}}`;
 });
 const words = wordCaptions(p.cues).map(w => `{${r3(intro + w.start)}, ${r3(intro + w.end)}, ${luauString(w.text.slice(0, 60))}}`);
 const clock = ({ day: 15, dusk: 17.8, night: 21 } as Record<string, number>)[String(p.timeOfDay || "day")] ?? 15;
 const luau = [`local PLAN = {folder = ${luauString(folder)}, intro = ${r3(intro)}, voiceFrom = ${r3(p.voiceFrom ?? 0)}, clock = ${clock},`,
  ` joints = {${Object.entries(JOINTS).map(([k, v]) => `${k} = ${vec(v)}`).join(", ")}},`,
  ` cast = {${names.map((n, i) => `{name = ${luauString(n)}, scale = ${scales[i]}}`).join(", ")}},`,
  ` words = {${words.join(", ")}},`, ` beats = {${beats.join(",\n ")}}}`].join("\n");
 return { luau, seconds: plan.at(-1)!.end, shots: plan.length, clock };
}

/** The whole setup chunk for execute_luau. Re-running replaces the scene's previous build. */
export function cutsceneLuau(p: CutsceneParams) {
 const scene = cleanName(p.sceneName, "Scene1", 50), folder = "BlockTales_" + scene;
 const names = p.characters.slice(0, 8).map((c, i) => cleanName(c.name, "Character" + (i + 1), 40));
 const order = Math.max(1, Math.round(p.order ?? (Number(scene.match(/\d+/)?.[0]) || 1)));
 const plan = planLuau(p, names, folder), assetId = (v?: string) => String(v ?? "").match(/\d+/)?.[0] ?? "";
 const actors = p.characters.slice(0, 8).map((c, i) => {
  const look = robloxLook(c.spec || {});
  const parts = avatarParts(names[i], look).map(q => `{"${q.name}", "${q.limb}", ${vec(q.size)}, ${vec(q.at)}, ${col(q.color)}, ${q.round ? "true" : "false"}, ${q.glow ? "true" : "false"}}`);
  return `avatar(${luauString(names[i])}, ${look.scale}, ${vec([i * 6, 0, -40])}, {${parts.join(",\n ")}},\n {${shirtMarks(names[i], look).map(markLuau).join(", ")}})`;
 });
 return [
  "-- Generated by BlockTales Studio (roblox.buildCutscene). Review before running.",
  "-- Builds the set, the actors and the cutscene scripts; press Play and record the screen.",
  "local Lighting = game:GetService(\"Lighting\")",
  "local StarterPlayer = game:GetService(\"StarterPlayer\")",
  "local ServerScriptService = game:GetService(\"ServerScriptService\")",
  `local NAME = ${luauString(folder)}`,
  `local O = Vector3.new(${(order - 1) * 600}, 1, 0) -- each scene stands on its own spot, just above any baseplate`,
  "local old = workspace:FindFirstChild(NAME)",
  "local voiceId, musicId = old and old:GetAttribute(\"VoiceId\"), old and old:GetAttribute(\"MusicId\")",
  "if old then old:Destroy() end",
  "local root = Instance.new(\"Model\"); root.Name = NAME; root.Parent = workspace",
  "pcall(function() root.ModelStreamingMode = Enum.ModelStreamingMode.Persistent end)",
  `root:SetAttribute("Origin", O); root:SetAttribute("BlockTalesOrder", ${order}); root:SetAttribute("Seconds", ${r3(plan.seconds)})`,
  `root:SetAttribute("VoiceId", ${assetId(p.voiceId) ? luauString(assetId(p.voiceId)) : "voiceId or \"\""}); root:SetAttribute("MusicId", ${assetId(p.musicId) ? luauString(assetId(p.musicId)) : "musicId or \"\""})`,
  "local set = Instance.new(\"Model\"); set.Name = \"Set\"; set.Parent = root",
  `Lighting.ClockTime = ${plan.clock}; Lighting.Brightness = 2.6; Lighting.GlobalShadows = true`,
  "Lighting.OutdoorAmbient = Color3.new(0.5, 0.52, 0.6); Lighting.Ambient = Color3.new(0.42, 0.4, 0.42)",
  "local grade = Lighting:FindFirstChild(\"BlockTalesGrade\") or Instance.new(\"ColorCorrectionEffect\")",
  "grade.Name = \"BlockTalesGrade\"; grade.Saturation = 0.18; grade.Contrast = 0.1; grade.TintColor = Color3.new(1, 0.97, 0.9); grade.Parent = Lighting",
  ...setLuau(String(p.location || "street"), String(p.timeOfDay || "day")),
  "-- faces and shirts are drawn with frames, so nothing has to be uploaded",
  "local function draw(parent, marks, px, py)",
  "  for i, m in ipairs(marks) do",
  "    local x, y, w, h = m[1] * px, m[2] * py, m[3] * px, m[4] * py",
  "    local shape = Instance.new(m[8] and \"TextLabel\" or \"Frame\"); shape.BorderSizePixel = 0; shape.ZIndex = i; shape.Name = \"Mark\"",
  "    shape.AnchorPoint = Vector2.new(0.5, 0.5); shape.Size = UDim2.fromOffset(w, h); shape.Rotation = m[5]; shape.BackgroundColor3 = m[6]",
  "    if m[8] then shape.BackgroundTransparency = 1; shape.Text = m[8]; shape.TextColor3 = m[6]; shape.TextScaled = true; shape.Font = Enum.Font.GothamBlack",
  "    elseif not m[9] then local round = Instance.new(\"UICorner\"); round.CornerRadius = UDim.new(1, 0); round.Parent = shape end",
  "    if m[7] then -- only the top or the bottom half: a clipping box around the full shape",
  "      local box = Instance.new(\"Frame\"); box.Name = \"Cut\"; box.BackgroundTransparency = 1; box.BorderSizePixel = 0; box.ClipsDescendants = true; box.ZIndex = i",
  "      box.Size = UDim2.fromOffset(w, h / 2); box.Position = UDim2.fromOffset(x - w / 2, m[7] == \"top\" and y - h / 2 or y)",
  "      shape.Position = UDim2.fromOffset(w / 2, m[7] == \"top\" and h / 2 or 0); shape.Parent = box; box.Parent = parent",
  "    else shape.Position = UDim2.fromOffset(x, y); shape.Parent = parent end",
  "  end",
  "end",
  "local function canvas(part, name, px, py)",
  "  local gui = Instance.new(\"SurfaceGui\"); gui.Name = name; gui.Face = Enum.NormalId.Front; gui.SizingMode = Enum.SurfaceGuiSizingMode.FixedSize",
  "  gui.CanvasSize = Vector2.new(px, py); gui.LightInfluence = 1; gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling; gui.Parent = part; return gui",
  "end",
  `local FACES = {${Object.entries(FACE_MARKS).map(([k, v]) => `${k} = {${v.map(markLuau).join(", ")}}`).join(",\n ")}}`,
  `local JOINTS = {${Object.entries(JOINTS).map(([k, v]) => `${k} = ${vec(v)}`).join(", ")}}`,
  "local function avatar(name, scale, at, parts, shirt)",
  "  local model = Instance.new(\"Model\"); model.Name = name; model:SetAttribute(\"Parts\", #parts)",
  "  for _, q in ipairs(parts) do",
  "    local p = Instance.new(\"Part\"); p.Name = q[1]; p.Anchored = true; p.CanCollide = false; p.CanQuery = false; p.CanTouch = false",
  "    p.Size = q[3]; p.Color = q[5]; p.Material = q[7] and Enum.Material.Neon or Enum.Material.SmoothPlastic; p.TopSurface = Enum.SurfaceType.Smooth; p.BottomSurface = Enum.SurfaceType.Smooth",
  "    if q[7] then p.Transparency = 1 end",
  "    if q[6] then local mesh = Instance.new(\"SpecialMesh\"); mesh.MeshType = Enum.MeshType.Sphere; mesh.Parent = p end",
  "    p:SetAttribute(\"Limb\", q[2]); p:SetAttribute(\"Offset\", CFrame.new(q[4])); p.CFrame = CFrame.new(O + at + JOINTS[q[2]] * scale + q[4])",
  "    if q[1] == \"Face\" then",
  "      local gui = canvas(p, \"Drawn\", 600, 600)",
  "      for key, marks in pairs(FACES) do",
  "        local group = Instance.new(\"Frame\"); group.Name = key; group.BackgroundTransparency = 1; group.Size = UDim2.fromScale(1, 1)",
  "        group.Visible = key == \"eyes_dot\" or key == \"mouth_smile\"; group.ZIndex = key:sub(1, 4) == \"eyes\" and 1 or 2; draw(group, marks, 600, 600); group.Parent = gui",
  "      end",
  "    elseif q[1] == \"Chest\" then draw(canvas(p, \"Print\", 500, 400), shirt, 500, 400) end",
  "    p.Parent = model",
  "  end",
  "  model.Parent = root",
  "end",
  ...actors,
  "local function script(class, name, parent, source)",
  "  local previous = parent:FindFirstChild(name); if previous then previous:Destroy() end",
  "  local s = Instance.new(class); s.Name = name; s.Source = source; s.Parent = parent",
  "end",
  `script("Script", "BlockTalesStart", ServerScriptService, ${luauString(starterScript)})`,
  `script("LocalScript", ${luauString("BlockTalesPlay_" + scene)}, StarterPlayer:WaitForChild("StarterPlayerScripts"), ${luauString("-- BlockTales cutscene (generated).\n" + plan.luau + PLAYER)})`,
  "-- scripts of the older two-script version of this scene",
  `for _, s in pairs({ServerScriptService:FindFirstChild(${luauString("BlockTalesActors_" + scene)}), StarterPlayer.StarterPlayerScripts:FindFirstChild(${luauString("BlockTalesCamera_" + scene)})}) do s:Destroy() end`,
  `return ${luauString(`Built ${folder}: ${names.join(", ")}; ${plan.shots} shots, ${p.cues.length} lines, ${plan.seconds.toFixed(1)} s. Press Play to watch it.`)}`,
 ].join("\n");
}
