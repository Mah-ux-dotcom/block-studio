/**
 * Roblox Studio cutscene generator (pure; unit-tested and syntax-checked with luau-compile).
 *
 * Produces one Luau chunk for execute_luau (Studio edit mode, plugin security) that builds,
 * inside workspace.BlockTales_<scene>:
 *  - a blockout set for the location (floor, walls or ground, a few props),
 *  - one R15 rig per character from a HumanoidDescription coloured like the character
 *    (skin, top, trousers) plus a blocky hair piece, standing at its entrance,
 *  - a server Script (actors: walk-ins with the default R15 walk/idle animations, turning to
 *    face each other, speech bubbles timed to the dialogue, wave/point gestures on lines),
 *  - a LocalScript in StarterPlayerScripts (camera: establishing, close-ups, two-shots and a
 *    closing wide, with a slow push-in per shot), both started from one shared server clock.
 * Press Play in Studio and screen-record to get the Roblox-rendered version of the scene.
 *
 * NOT RUN IN ROBLOX STUDIO: only generated, unit-tested and compiled with luau-compile.
 */
import { isNarrator } from "../script";
import { luauString } from "./luau";
import type { Cue } from "./animationPlan";

export interface CutsceneCharacter { name: string; spec?: Record<string, unknown>; }
export interface CutsceneParams {
 sceneName?: string; location?: string; timeOfDay?: string;
 characters: CutsceneCharacter[]; cues: Cue[]; intro?: number; outro?: number;
}

// ---- looks (same colour tables as blender/anim_logic.py, so both renders match)
const SKIN: Record<string, [number, number, number]> = { "very light": [1.0, 0.86, 0.74], light: [0.96, 0.78, 0.64], medium: [0.80, 0.60, 0.44], tan: [0.70, 0.50, 0.33], brown: [0.50, 0.33, 0.21], dark: [0.33, 0.21, 0.13], "very dark": [0.22, 0.14, 0.09] };
const COLORS: Record<string, [number, number, number]> = { red: [0.80, 0.15, 0.15], blue: [0.15, 0.35, 0.80], black: [0.08, 0.08, 0.09], white: [0.92, 0.92, 0.92], grey: [0.5, 0.5, 0.5], gray: [0.5, 0.5, 0.5], green: [0.2, 0.55, 0.25], yellow: [0.95, 0.8, 0.2], pink: [0.95, 0.55, 0.7], purple: [0.5, 0.25, 0.65], orange: [0.95, 0.5, 0.15], brown: [0.40, 0.25, 0.12], navy: [0.08, 0.12, 0.35], beige: [0.85, 0.78, 0.62] };
const HAIR: Record<string, [number, number, number]> = { black: [0.05, 0.04, 0.04], brown: [0.30, 0.17, 0.08], blonde: [0.90, 0.75, 0.40], red: [0.65, 0.18, 0.08], white: [0.9, 0.9, 0.9], grey: [0.55, 0.55, 0.55], gray: [0.55, 0.55, 0.55], blue: [0.15, 0.3, 0.8], pink: [0.95, 0.5, 0.7], green: [0.2, 0.6, 0.3], purple: [0.5, 0.25, 0.65] };
const TOPS = new Set(["jacket", "coat", "hoodie", "shirt", "t-shirt", "tshirt", "sweater", "top", "blouse", "suit", "dress"]);
const BOTTOMS = new Set(["trousers", "pants", "jeans", "shorts", "skirt", "suit"]);

export interface Look { skin: number[]; top: number[]; bottom: number[]; hair: number[]; hairLength: string; shortSleeves: boolean; shorts: boolean; }
export function robloxLook(spec: Record<string, unknown> = {}): Look {
 const hair = (spec.hair || {}) as { color?: string; length?: string };
 const look: Look = { skin: SKIN[String(spec.skinTone || "medium")] || SKIN.medium, top: [0.85, 0.85, 0.85], bottom: [0.20, 0.25, 0.40],
  hair: HAIR[String(hair.color || "black")] || HAIR.black, hairLength: String(hair.length || "short"), shortSleeves: false, shorts: false };
 for (const item of (Array.isArray(spec.clothing) ? spec.clothing : []) as unknown[]) {
  const words = String(item).toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) continue;
  const garment = words[words.length - 1]; const color = words.length > 1 ? COLORS[words[0]] : undefined;
  if (TOPS.has(garment)) {
   look.top = color || look.top;
   if (["t-shirt", "tshirt", "top", "blouse"].includes(garment)) look.shortSleeves = true;
   if (garment === "dress") look.bottom = color || look.top;
  }
  if (BOTTOMS.has(garment) && garment !== "suit") { look.bottom = color || look.bottom; if (garment === "shorts") look.shorts = true; }
 }
 return look;
}

// ---- beats (same rules as blender/anim_logic.plan_beats)
export interface Beat { start: number; end: number; shot: "establishing" | "close" | "two_shot" | "wide"; subject: number | null; speaker: number | null; text: string; speech?: [number, number]; }
export function planBeats(cues: Cue[], cast: string[], intro = 3, outro = 2): Beat[] {
 // an opening voice-over: its establishing shot runs from the first frame
 const opensNarrated = cues.length > 0 && isNarrator(cues[0].speaker);
 const beats: Beat[] = opensNarrated ? [] : [{ start: 0, end: intro, shot: "establishing", subject: null, speaker: null, text: "" }];
 let t = opensNarrated ? 0 : intro; let previous: string | null = null;
 cues.forEach((c, i) => {
  const start = intro + c.start, end = intro + c.end;
  const next = i + 1 < cues.length ? intro + cues[i + 1].start : end + 0.4;
  const known = cast.indexOf(c.speaker);
  const narrated = isNarrator(c.speaker);
  const subject = narrated ? i % Math.max(1, cast.length) : Math.max(0, known);
  const planned = narrated ? (i === 0 ? "establishing" : cast.length > 1 && i + 1 < cues.length ? "two_shot" : "close")
   : cast.length > 1 && (i % 3 === 2 || (previous !== null && previous !== c.speaker && end - start > 3.5)) ? "two_shot" : "close";
  // never the same two-shot twice in a row
  const shot = planned === "two_shot" && beats.length && beats[beats.length - 1].shot === "two_shot" ? "close" : planned;
  beats.push({ start: beats.length ? Math.max(t, start - 0.15) : 0, end: next, shot, subject, speaker: known >= 0 ? known : null, text: c.text, speech: [start, end] });
  t = next; previous = c.speaker;
 });
 const last = beats[beats.length - 1].end;
 beats.push({ start: last, end: last + outro, shot: "wide", subject: null, speaker: null, text: "" });
 return beats;
}

type V3 = [number, number, number];
const r3 = (v: number) => Math.round(v * 1000) / 1000;
const vec = (v: V3) => `Vector3.new(${v.map(r3).join(", ")})`;
const col = (c: number[]) => `Color3.new(${c.map(r3).join(", ")})`;
const add = (a: V3, b: V3): V3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const sub = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const mul = (a: V3, s: number): V3 => [a[0] * s, a[1] * s, a[2] * s];
const norm = (a: V3): V3 => { const l = Math.hypot(...a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
const lerp = (a: V3, b: V3, k: number): V3 => add(a, mul(sub(b, a), k));

/** Marks on a line across the camera (camera looks along +Z from negative Z), 7 studs apart. */
export function stageMarks(n: number): { mark: V3; entrance: V3 }[] {
 return Array.from({ length: n }, (_, i) => {
  const x = (i - (n - 1) / 2) * 7;
  const z = n > 2 ? Math.abs(x) * 0.35 : 0;
  const side = x <= 0 ? -1 : 1;
  return { mark: [x, 0, z] as V3, entrance: [x + side * 14, 0, z + 4] as V3 };
 });
}

/** Camera (from, to, lookAt) per beat, in studs. Heads are ~4.6 studs above the floor. */
export function beatCameras(beats: Beat[], marks: V3[]) {
 const HEAD = 4.6;
 const heads = marks.map(m => add(m, [0, HEAD, 0]));
 const centre: V3 = heads.length ? mul(heads.reduce((a, b) => add(a, b), [0, 0, 0] as V3), 1 / heads.length) : [0, HEAD, 0];
 const towardCam: V3 = [0, 0, -1];
 return beats.map(b => {
  let from: V3, look: V3, fov: number;
  if (b.shot === "establishing") { from = add(centre, [12, 5, -26]); look = add(centre, [0, -1.2, 0]); fov = 50; }
  else if (b.shot === "wide") { from = add(centre, [-12, 4, -24]); look = add(centre, [0, -1.2, 0]); fov = 50; }
  else if (b.shot === "two_shot" || heads.length < 2) { from = add(centre, [0, 0.6, -13]); look = add(centre, [0, -0.8, 0]); fov = 45; }
  else {
   const s = b.subject ?? 0; const subject = heads[s]; const listener = heads[(s + 1) % heads.length];
   const toListener = norm([listener[0] - subject[0], 0, listener[2] - subject[2]]);
   const d = norm(add(mul(toListener, 1.0), towardCam));
   from = add(subject, add(mul(d, 7), [0, -0.2, 0])); look = add(subject, [0, -0.5, 0]); fov = 40;
  }
  return { start: b.start, end: b.end, from, to: lerp(from, look, 0.08), look, fov };
 });
}

const SETS: Record<string, { floor: string; floorColor: V3; interior: boolean; wall?: string; wallColor?: V3; props: string }> = {
 bedroom: { floor: "WoodPlanks", floorColor: [0.55, 0.38, 0.24], interior: true, wall: "SmoothPlastic", wallColor: [0.75, 0.8, 0.9], props: "bed" },
 living_room: { floor: "WoodPlanks", floorColor: [0.5, 0.35, 0.22], interior: true, wall: "SmoothPlastic", wallColor: [0.9, 0.85, 0.75], props: "sofa" },
 kitchen: { floor: "Marble", floorColor: [0.9, 0.9, 0.88], interior: true, wall: "SmoothPlastic", wallColor: [0.95, 0.93, 0.85], props: "counter" },
 classroom: { floor: "WoodPlanks", floorColor: [0.6, 0.45, 0.3], interior: true, wall: "SmoothPlastic", wallColor: [0.85, 0.88, 0.75], props: "desks" },
 office: { floor: "Fabric", floorColor: [0.35, 0.38, 0.42], interior: true, wall: "SmoothPlastic", wallColor: [0.9, 0.9, 0.9], props: "desks" },
 cafe: { floor: "WoodPlanks", floorColor: [0.5, 0.33, 0.2], interior: true, wall: "Brick", wallColor: [0.65, 0.35, 0.28], props: "tables" },
 shop: { floor: "SmoothPlastic", floorColor: [0.85, 0.85, 0.85], interior: true, wall: "SmoothPlastic", wallColor: [0.95, 0.95, 0.95], props: "shelves" },
 hallway: { floor: "Marble", floorColor: [0.8, 0.8, 0.78], interior: true, wall: "SmoothPlastic", wallColor: [0.8, 0.85, 0.9], props: "lockers" },
 alley: { floor: "Cobblestone", floorColor: [0.5, 0.49, 0.46], interior: false, props: "alley" },
 street: { floor: "Concrete", floorColor: [0.62, 0.62, 0.62], interior: false, props: "buildings" },
 park: { floor: "Grass", floorColor: [0.3, 0.55, 0.25], interior: false, props: "trees" },
};

/** Luau that builds the blockout set into `root`. */
function setLuau(location: string): string[] {
 const s = SETS[location] || SETS.street;
 const L: string[] = [
  "local function block(name, size, pos, color, material, parent)",
  "  local p = Instance.new(\"Part\"); p.Name = name; p.Anchored = true; p.Size = size; p.Position = pos",
  "  p.Color = color; p.Material = material or Enum.Material.SmoothPlastic; p.TopSurface = Enum.SurfaceType.Smooth; p.BottomSurface = Enum.SurfaceType.Smooth",
  "  p.Parent = parent or set; return p",
  "end",
  `block("Floor", Vector3.new(${s.interior ? "60, 1, 44" : "160, 1, 160"}), Vector3.new(0, -0.5, ${s.interior ? 6 : 20}), ${col(s.floorColor)}, Enum.Material.${s.floor})`,
 ];
 if (s.interior) {
  const w = col(s.wallColor || [0.9, 0.9, 0.9]); const m = `Enum.Material.${s.wall || "SmoothPlastic"}`;
  L.push(`block("BackWall", Vector3.new(60, 16, 1), Vector3.new(0, 8, 28), ${w}, ${m})`,
   `block("LeftWall", Vector3.new(1, 16, 44), Vector3.new(-30, 8, 6), ${w}, ${m})`,
   `block("RightWall", Vector3.new(1, 16, 44), Vector3.new(30, 8, 6), ${w}, ${m})`,
   `block("Ceiling", Vector3.new(60, 1, 44), Vector3.new(0, 16.5, 6), Color3.new(0.95, 0.95, 0.95))`,
   "for i = -1, 1 do local lamp = block(\"Lamp\", Vector3.new(3, 0.4, 3), Vector3.new(i * 16, 16, 8), Color3.new(1, 0.95, 0.85), Enum.Material.Neon)",
   "  local light = Instance.new(\"PointLight\"); light.Range = 30; light.Brightness = 1.2; light.Parent = lamp end",
   `block("Window", Vector3.new(14, 7, 0.4), Vector3.new(-12, 8, 27.4), Color3.new(0.6, 0.8, 1), Enum.Material.Glass).Transparency = 0.4`);
 }
 const props: Record<string, string[]> = {
  bed: ["block(\"Bed\", Vector3.new(8, 2, 12), Vector3.new(-20, 1, 20), Color3.new(0.3, 0.4, 0.7))", "block(\"Pillow\", Vector3.new(6, 1, 2), Vector3.new(-20, 2.5, 25), Color3.new(1, 1, 1))", "block(\"Desk\", Vector3.new(8, 3, 4), Vector3.new(18, 1.5, 25), Color3.new(0.45, 0.3, 0.2), Enum.Material.Wood)"],
  sofa: ["block(\"Sofa\", Vector3.new(14, 3, 5), Vector3.new(0, 1.5, 22), Color3.new(0.35, 0.4, 0.5), Enum.Material.Fabric)", "block(\"SofaBack\", Vector3.new(14, 3, 1.5), Vector3.new(0, 4, 24.5), Color3.new(0.35, 0.4, 0.5), Enum.Material.Fabric)", "block(\"TV\", Vector3.new(0.5, 6, 10), Vector3.new(-29, 6, 10), Color3.new(0.05, 0.05, 0.05))"],
  counter: ["block(\"Counter\", Vector3.new(40, 3.6, 3), Vector3.new(0, 1.8, 26), Color3.new(0.3, 0.35, 0.4))", "block(\"Fridge\", Vector3.new(4, 9, 4), Vector3.new(24, 4.5, 25), Color3.new(0.85, 0.85, 0.85), Enum.Material.Metal)"],
  desks: ["for x = -2, 2 do for z = 1, 2 do block(\"Desk\", Vector3.new(4, 2.6, 3), Vector3.new(x * 9, 1.3, 8 + z * 7), Color3.new(0.55, 0.4, 0.25), Enum.Material.Wood) end end", "block(\"Board\", Vector3.new(24, 7, 0.4), Vector3.new(0, 8, 27.4), Color3.new(0.15, 0.3, 0.2))"],
  tables: ["for i = -2, 2 do local t = block(\"Table\", Vector3.new(4, 0.3, 4), Vector3.new(i * 10, 3, 16), Color3.new(0.4, 0.27, 0.16), Enum.Material.Wood); block(\"Leg\", Vector3.new(0.5, 3, 0.5), Vector3.new(i * 10, 1.5, 16), Color3.new(0.1, 0.1, 0.1), Enum.Material.Metal) end", "block(\"Counter\", Vector3.new(26, 3.6, 3), Vector3.new(6, 1.8, 25), Color3.new(0.22, 0.28, 0.3))"],
  shelves: ["for i = -2, 2 do block(\"Shelf\", Vector3.new(2, 7, 18), Vector3.new(i * 10, 3.5, 16), Color3.new(0.8, 0.8, 0.82), Enum.Material.Metal) end"],
  lockers: ["for i = -10, 10 do block(\"Locker\", Vector3.new(2.6, 8, 2), Vector3.new(i * 2.7, 4, 26.5), Color3.new(0.2, 0.35, 0.6), Enum.Material.Metal) end"],
  buildings: ["block(\"Road\", Vector3.new(160, 0.2, 16), Vector3.new(0, 0.05, -14), Color3.new(0.2, 0.2, 0.22), Enum.Material.Asphalt)",
   "for i = -4, 4 do block(\"Building\", Vector3.new(16, 20 + (i % 3) * 8, 14), Vector3.new(i * 18, 10 + (i % 3) * 4, 26), Color3.fromHSV(((i + 5) * 0.11) % 1, 0.35, 0.8), Enum.Material.Brick) end",
   "for i = -4, 4 do local post = block(\"LampPost\", Vector3.new(0.6, 12, 0.6), Vector3.new(i * 18 + 9, 6, -5), Color3.new(0.15, 0.15, 0.15), Enum.Material.Metal); local l = Instance.new(\"PointLight\"); l.Range = 24; l.Parent = post end"],
  alley: ["block(\"WallBack\", Vector3.new(70, 30, 2), Vector3.new(0, 15, 28), Color3.new(0.5, 0.28, 0.2), Enum.Material.Brick)",
   "for _, s in ipairs({-1, 1}) do block(\"Building\", Vector3.new(4, 36, 40), Vector3.new(s * 32, 18, 10), Color3.new(0.45, 0.3, 0.24), Enum.Material.Brick) end",
   "block(\"Dumpster\", Vector3.new(9, 5, 5), Vector3.new(-20, 2.5, 23), Color3.new(0.22, 0.42, 0.34), Enum.Material.Metal)",
   "for i = 0, 2 do block(\"Crate\", Vector3.new(3, 3, 3), Vector3.new(20 + (i % 2) * 3.4, 1.5 + math.floor(i / 2) * 3, 24), Color3.new(0.6, 0.45, 0.28), Enum.Material.WoodPlanks) end"],
  trees: ["for i = 1, 14 do local x, z = math.cos(i * 2.4) * (22 + i * 2), 18 + math.sin(i * 2.4) * (12 + i)",
   "  block(\"Trunk\", Vector3.new(1.4, 8, 1.4), Vector3.new(x, 4, z), Color3.new(0.4, 0.27, 0.15), Enum.Material.Wood)",
   "  local leaves = block(\"Leaves\", Vector3.new(8, 8, 8), Vector3.new(x, 10, z), Color3.new(0.2, 0.5, 0.2), Enum.Material.Grass); leaves.Shape = Enum.PartType.Ball end",
   "block(\"Path\", Vector3.new(8, 0.2, 160), Vector3.new(0, 0.05, 20), Color3.new(0.75, 0.68, 0.55), Enum.Material.Sand)",
   "block(\"Bench\", Vector3.new(8, 1, 2.5), Vector3.new(10, 2, 8), Color3.new(0.45, 0.3, 0.18), Enum.Material.Wood)"],
 };
 return [...L, ...(props[s.props] || [])];
}

/** Default R15 animations Roblox publishes for every game (the stock Animate script's ids). */
export const R15_ANIMATIONS = { idle: "rbxassetid://507766666", walk: "rbxassetid://507777826", wave: "rbxassetid://507770239", point: "rbxassetid://507770453" };

/** Server Script: walk-ins, facing, gestures and speech bubbles, on the shared clock. */
function actorScript(scene: string, names: string[], marks: { mark: V3; entrance: V3 }[], beats: Beat[], intro: number) {
 const walks = names.map((n, i) => `{name = ${luauString(n)}, from = ${vec(add(marks[i].entrance, [0, 3, 0]))}, to = ${vec(add(marks[i].mark, [0, 3, 0]))}, at = ${r3(0.2 + 0.3 * i)}}`);
 const lines = beats.filter(b => b.speech).map((b, k) => `{speaker = ${b.speaker === null ? "nil" : luauString(names[b.speaker])}, text = ${luauString(b.text.slice(0, 300))}, t0 = ${r3(b.speech![0])}, t1 = ${r3(b.speech![1])}, gesture = ${luauString(k % 4 === 1 ? "point" : k % 4 === 3 ? "wave" : "")}}`);
 return [
  "-- BlockTales cutscene actors (generated). Starts when the first player joins.",
  `local folder = workspace:WaitForChild(${luauString("BlockTales_" + scene)})`,
  "local Players = game:GetService(\"Players\")",
  `local ANIMS = {idle = ${luauString(R15_ANIMATIONS.idle)}, walk = ${luauString(R15_ANIMATIONS.walk)}, wave = ${luauString(R15_ANIMATIONS.wave)}, point = ${luauString(R15_ANIMATIONS.point)}}`,
  `local WALKS = {${walks.join(", ")}}`,
  `local LINES = {${lines.join(",\n  ")}}`,
  `local INTRO = ${r3(intro)}`,
  "local actors = {}",
  "for _, w in ipairs(WALKS) do",
  "  local rig = folder:WaitForChild(w.name)",
  "  local hum = rig:FindFirstChildOfClass(\"Humanoid\")",
  "  local animator = hum and (hum:FindFirstChildOfClass(\"Animator\") or Instance.new(\"Animator\", hum))",
  "  local tracks = {}",
  "  if animator then",
  "    for key, id in pairs(ANIMS) do local a = Instance.new(\"Animation\"); a.AnimationId = id",
  "      local ok, track = pcall(function() return animator:LoadAnimation(a) end); if ok then tracks[key] = track end end",
  "  end",
  "  for _, part in ipairs(rig:GetDescendants()) do if part:IsA(\"BasePart\") then part.Anchored = false end end",
  "  rig:PivotTo(CFrame.lookAt(w.from, w.to))",
  "  if rig.PrimaryPart then rig.PrimaryPart:SetNetworkOwner(nil) end",
  "  actors[w.name] = {rig = rig, hum = hum, tracks = tracks, walk = w}",
  "end",
  "local function bubble(rig, text, seconds)",
  "  local head = rig:FindFirstChild(\"Head\"); if not head then return end",
  "  local old = head:FindFirstChild(\"BlockTalesBubble\"); if old then old:Destroy() end",
  "  local gui = Instance.new(\"BillboardGui\"); gui.Name = \"BlockTalesBubble\"; gui.Size = UDim2.fromOffset(260, 70)",
  "  gui.StudsOffset = Vector3.new(0, 3, 0); gui.AlwaysOnTop = true; gui.MaxDistance = 120",
  "  local label = Instance.new(\"TextLabel\"); label.Size = UDim2.fromScale(1, 1); label.BackgroundColor3 = Color3.new(1, 1, 1)",
  "  label.TextColor3 = Color3.new(0.05, 0.05, 0.05); label.TextWrapped = true; label.TextScaled = true; label.Font = Enum.Font.GothamBold",
  "  label.Text = text; label.Parent = gui",
  "  local corner = Instance.new(\"UICorner\"); corner.CornerRadius = UDim.new(0, 14); corner.Parent = label",
  "  local pad = Instance.new(\"UIPadding\"); pad.PaddingLeft = UDim.new(0, 10); pad.PaddingRight = UDim.new(0, 10); pad.Parent = label",
  "  gui.Parent = head",
  "  task.delay(seconds, function() if gui.Parent then gui:Destroy() end end)",
  "end",
  "local function faceEachOther()",
  "  local list = {}; for _, a in pairs(actors) do table.insert(list, a) end",
  "  if #list < 2 then return end",
  "  local centre = Vector3.zero; for _, a in ipairs(list) do centre += a.walk.to end; centre /= #list",
  "  for _, a in ipairs(list) do",
  "    local look = Vector3.new(centre.X, a.walk.to.Y, centre.Z)",
  "    if (look - a.walk.to).Magnitude > 0.1 then a.rig:PivotTo(CFrame.lookAt(a.rig:GetPivot().Position, look - Vector3.new(0, 0, 3))) end",
  "  end",
  "end",
  "local function run(t0)",
  "  local function at(t) local wait = t0 + t - workspace:GetServerTimeNow(); if wait > 0 then task.wait(wait) end end",
  "  for _, a in pairs(actors) do",
  "    task.spawn(function()",
  "      at(a.walk.at)",
  "      if a.tracks.walk then a.tracks.walk:Play() end",
  "      if a.hum then a.hum:MoveTo(a.walk.to); a.hum.MoveToFinished:Wait() end",
  "      if a.tracks.walk then a.tracks.walk:Stop(0.2) end",
  "      if a.tracks.idle then a.tracks.idle:Play(0.2) end",
  "    end)",
  "  end",
  "  task.spawn(function() at(INTRO - 0.3); faceEachOther() end)",
  "  for _, line in ipairs(LINES) do",
  "    task.spawn(function()",
  "      at(line.t0)",
  "      local a = line.speaker and actors[line.speaker]",
  "      if a then",
  "        bubble(a.rig, line.text, math.max(1.2, line.t1 - line.t0 + 0.4))",
  "        local g = line.gesture ~= \"\" and a.tracks[line.gesture]",
  "        if g then g:Play(0.2) end",
  "      end",
  "    end)",
  "  end",
  "end",
  "local function start()",
  "  local t0 = workspace:GetServerTimeNow() + 2",
  "  folder:SetAttribute(\"StartTime\", t0)",
  "  run(t0)",
  "end",
  "if #Players:GetPlayers() > 0 then start() else Players.PlayerAdded:Once(start) end",
 ].join("\n");
}

/** LocalScript: scripted camera cuts with a slow push-in per shot, on the shared clock. */
function cameraScript(scene: string, cams: ReturnType<typeof beatCameras>) {
 const shots = cams.map(c => `{t0 = ${r3(c.start)}, t1 = ${r3(c.end)}, from = ${vec(c.from)}, to = ${vec(c.to)}, look = ${vec(c.look)}, fov = ${c.fov}}`);
 return [
  "-- BlockTales cutscene camera (generated).",
  `local folder = workspace:WaitForChild(${luauString("BlockTales_" + scene)})`,
  "local RunService = game:GetService(\"RunService\")",
  `local SHOTS = {${shots.join(",\n  ")}}`,
  "local camera = workspace.CurrentCamera",
  "while folder:GetAttribute(\"StartTime\") == nil do folder:GetAttributeChangedSignal(\"StartTime\"):Wait() end",
  "local t0 = folder:GetAttribute(\"StartTime\")",
  "camera.CameraType = Enum.CameraType.Scriptable",
  "local finished = false",
  "local conn",
  "conn = RunService.RenderStepped:Connect(function()",
  "  local t = workspace:GetServerTimeNow() - t0",
  "  if t < 0 then t = 0 end",
  "  local shot = SHOTS[#SHOTS]",
  "  for _, s in ipairs(SHOTS) do if t >= s.t0 and t < s.t1 then shot = s break end end",
  "  local k = math.clamp((t - shot.t0) / math.max(0.01, shot.t1 - shot.t0), 0, 1)",
  "  camera.FieldOfView = shot.fov",
  "  camera.CFrame = CFrame.lookAt(shot.from:Lerp(shot.to, k), shot.look)",
  "  if t > SHOTS[#SHOTS].t1 + 1 and not finished then",
  "    finished = true; conn:Disconnect(); camera.CameraType = Enum.CameraType.Custom",
  "  end",
  "end)",
 ].join("\n");
}

/** The whole setup chunk for execute_luau. Re-running replaces the scene's previous build. */
export function cutsceneLuau(p: CutsceneParams) {
 const scene = (String(p.sceneName || "Scene1").replace(/[^\w \-]/g, "").trim().slice(0, 50)) || "Scene1";
 const intro = p.intro ?? 3, outro = p.outro ?? 2;
 const names = p.characters.slice(0, 8).map((c, i) => (String(c.name).replace(/[^\w \-]/g, "").trim().slice(0, 40)) || "Character" + (i + 1));
 const beats = planBeats(p.cues, names, intro, outro);
 const marks = stageMarks(names.length);
 const cams = beatCameras(beats, marks.map(m => m.mark));
 const clock = { day: 13, dusk: 18.2, night: 21 }[String(p.timeOfDay || "day")] ?? 13;
 const rigs = p.characters.slice(0, 8).map((c, i) => {
  const look = robloxLook(c.spec || {});
  const arms = look.shortSleeves ? look.skin : look.top;
  const hairLong = look.hairLength === "long" ? 1 : look.hairLength === "medium" ? 0.5 : 0;
  return [
   `do local d = Instance.new("HumanoidDescription")`,
   `  d.HeadColor = ${col(look.skin)}; d.TorsoColor = ${col(look.top)}; d.LeftArmColor = ${col(arms)}; d.RightArmColor = ${col(arms)}`,
   `  d.LeftLegColor = ${col(look.bottom)}; d.RightLegColor = ${col(look.bottom)}`,
   `  local rig = makeRig(d, ${luauString(names[i])}, ${vec(add(marks[i].entrance, [0, 3, 0]))}, ${vec(add(marks[i].mark, [0, 3, 0]))})`,
   look.hairLength === "bald" ? "" : `  hair(rig, ${col(look.hair)}, ${hairLong})`,
   "end",
  ].filter(Boolean).join("\n");
 });
 const out = [
  "-- Generated by BlockTales Studio (roblox.buildCutscene). Review before running.",
  "-- Builds the set, the actors and the cutscene scripts; press Play and record the screen.",
  "local Players = game:GetService(\"Players\")",
  "local Lighting = game:GetService(\"Lighting\")",
  "local StarterPlayer = game:GetService(\"StarterPlayer\")",
  "local ServerScriptService = game:GetService(\"ServerScriptService\")",
  `local NAME = ${luauString("BlockTales_" + scene)}`,
  "local old = workspace:FindFirstChild(NAME); if old then old:Destroy() end",
  "local root = Instance.new(\"Folder\"); root.Name = NAME; root.Parent = workspace",
  "local set = Instance.new(\"Model\"); set.Name = \"Set\"; set.Parent = root",
  "local report = {}",
  `Lighting.ClockTime = ${clock}`,
  ...setLuau(String(p.location || "street")),
  "local function makeRig(desc, name, from, to)",
  "  local ok, rig = pcall(function() return Players:CreateHumanoidModelFromDescription(desc, Enum.HumanoidRigType.R15) end)",
  "  if not ok or not rig then table.insert(report, \"could not create rig \" .. name .. \": \" .. tostring(rig)); return nil end",
  "  rig.Name = name; rig.Parent = root",
  "  rig:PivotTo(CFrame.lookAt(from, to))",
  "  for _, part in ipairs(rig:GetDescendants()) do if part:IsA(\"BasePart\") then part.Anchored = true end end",
  "  table.insert(report, \"created \" .. name)",
  "  return rig",
  "end",
  "local function hair(rig, color, long)",
  "  if not rig then return end",
  "  local head = rig:FindFirstChild(\"Head\"); if not head then return end",
  "  local function piece(size, offset)",
  "    local p = Instance.new(\"Part\"); p.Name = \"BlockTalesHair\"; p.Size = size; p.Color = color; p.Material = Enum.Material.SmoothPlastic",
  "    p.CanCollide = false; p.Massless = true; p.Anchored = false; p.CFrame = head.CFrame * CFrame.new(offset)",
  "    local w = Instance.new(\"WeldConstraint\"); w.Part0 = head; w.Part1 = p; w.Parent = p; p.Parent = rig",
  "  end",
  "  local s = head.Size",
  "  piece(Vector3.new(s.X * 1.08, s.Y * 0.36, s.Z * 1.08), Vector3.new(0, s.Y * 0.36, 0))",
  "  piece(Vector3.new(s.X * 1.08, s.Y * 0.75, s.Z * 0.3), Vector3.new(0, s.Y * 0.08, s.Z * 0.42))",
  "  if long > 0 then piece(Vector3.new(s.X * 1.1, s.Y * (0.9 + long), s.Z * 0.3), Vector3.new(0, s.Y * (0.3 - (0.9 + long) / 2), s.Z * 0.45)) end",
  "end",
  ...rigs,
  "local function script(class, name, parent, source)",
  "  local old = parent:FindFirstChild(name); if old then old:Destroy() end",
  "  local s = Instance.new(class); s.Name = name; s.Source = source; s.Parent = parent",
  "end",
  `script("Script", ${luauString("BlockTalesActors_" + scene)}, ServerScriptService, ${luauString(actorScript(scene, names, marks, beats, intro))})`,
  `script("LocalScript", ${luauString("BlockTalesCamera_" + scene)}, StarterPlayer:WaitForChild("StarterPlayerScripts"), ${luauString(cameraScript(scene, cams))})`,
  `table.insert(report, ${luauString(beats.length + " shots, " + p.cues.length + " lines, " + (beats[beats.length - 1].end).toFixed(1) + " s")})`,
  "return table.concat(report, \"; \")",
 ];
 return out.join("\n");
}
