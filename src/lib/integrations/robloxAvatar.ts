/**
 * Blocky story avatars for Roblox Studio as plain data (pure; unit-tested): the same proportions, colours,
 * hair and drawn faces as blender/roblox_avatar.py, so the Studio cut and the Blender cut show the same cast.
 *
 * Units are studs, Roblox axes (y up, facing -Z, the character's left is -X). Every part hangs on one limb
 * and is placed relative to that limb's joint; the cutscene script only turns the seven limbs.
 */
export type RGB = [number, number, number];
export type V3 = [number, number, number];
export type Limb = "Root" | "Torso" | "Head" | "LeftArm" | "RightArm" | "LeftLeg" | "RightLeg";

// ---- looks (same tables as blender/anim_logic.py)
export const CLASSIC_SKIN: RGB = [0.98, 0.80, 0.16];
const SKIN: Record<string, RGB> = { fair: [1.0, 0.86, 0.74], olive: [0.74, 0.58, 0.38], "very light": [1.0, 0.86, 0.74], light: [0.96, 0.78, 0.64], medium: [0.80, 0.60, 0.44], tan: [0.72, 0.52, 0.36], brown: [0.52, 0.35, 0.22], dark: [0.36, 0.24, 0.15], deep: [0.25, 0.16, 0.10], "very dark": [0.22, 0.14, 0.09] };
const COLORS: Record<string, RGB> = { red: [0.80, 0.15, 0.15], blue: [0.15, 0.35, 0.80], black: [0.08, 0.08, 0.09], white: [0.93, 0.93, 0.92], grey: [0.5, 0.5, 0.52], gray: [0.5, 0.5, 0.52], green: [0.2, 0.55, 0.25], yellow: [0.95, 0.8, 0.2], pink: [0.95, 0.55, 0.7], purple: [0.45, 0.20, 0.65], orange: [0.95, 0.5, 0.15], brown: [0.40, 0.25, 0.12], navy: [0.08, 0.12, 0.35], beige: [0.85, 0.78, 0.62] };
const HAIR: Record<string, RGB> = { black: [0.05, 0.04, 0.04], brown: [0.30, 0.17, 0.08], blonde: [0.90, 0.75, 0.40], blond: [0.90, 0.75, 0.40], ginger: [0.80, 0.38, 0.12], red: [0.65, 0.18, 0.06], white: [0.92, 0.92, 0.9], silver: [0.78, 0.78, 0.8], grey: [0.55, 0.55, 0.55], gray: [0.55, 0.55, 0.55], blue: [0.15, 0.3, 0.75], pink: [0.95, 0.5, 0.7], green: [0.2, 0.6, 0.3], purple: [0.5, 0.25, 0.7] };
const TOPS = new Set(["jacket", "coat", "hoodie", "shirt", "t-shirt", "tshirt", "sweater", "top", "blouse", "suit", "dress"]);
const BOTTOMS = new Set(["trousers", "pants", "jeans", "shorts", "skirt", "suit"]);

export interface Look { skin: RGB; top: RGB; bottom: RGB; hair: RGB; hairLength: string; hairStyle: string; female: boolean; print: "plain" | "hoodie" | "jacket" | "badge"; shortSleeves: boolean; shorts: boolean; dress: boolean; scale: number; }
export function robloxLook(spec: Record<string, unknown> = {}): Look {
 const hair = (spec.hair || {}) as { color?: string; length?: string; style?: string };
 const text = String(spec.description || "").toLowerCase(), tone = String(spec.skinTone || "medium");
 // nobody asked for a skin tone: the classic toy yellow
 const unsaid = tone === "medium" && !text.includes("skin") && (spec.race ?? "unspecified") === "unspecified";
 const age = Number(spec.age) || 25, height = Number(spec.height) || 1.7;
 const look: Look = { skin: unsaid ? CLASSIC_SKIN : SKIN[tone] || SKIN.medium, top: [0.85, 0.85, 0.85], bottom: [0.10, 0.17, 0.36],
  hair: HAIR[String(hair.color || "black")] || HAIR.black, hairLength: String(hair.length || "short"),
  hairStyle: /buzz cut|crew cut|shaved sides/.test(text) ? "buzz" : String(hair.style || "straight"), female: spec.gender === "female",
  print: "plain", shortSleeves: false, shorts: false, dress: false,
  scale: Math.round((0.68 + 0.32 * Math.max(0, Math.min(1, (age - 5) / 11))) * Math.max(0.9, Math.min(1.12, height / 1.7)) * 1000) / 1000 };
 for (const item of (Array.isArray(spec.clothing) ? spec.clothing : []) as unknown[]) {
  const words = String(item).toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) continue;
  const garment = words[words.length - 1], color = words.length > 1 ? COLORS[words[0]] : undefined;
  if (TOPS.has(garment)) {
   look.top = color || look.top;
   look.print = ["hoodie", "sweater"].includes(garment) ? "hoodie" : ["jacket", "coat", "suit"].includes(garment) ? "jacket" : "badge";
   if (["t-shirt", "tshirt", "top", "blouse"].includes(garment)) look.shortSleeves = true;
   if (garment === "dress") { look.dress = true; look.bottom = color || look.top; }
  }
  if (BOTTOMS.has(garment) && garment !== "suit") { look.bottom = color || look.bottom; if (garment === "shorts") look.shorts = true; if (garment === "skirt") look.dress = true; }
 }
 return look;
}

// ---- body
/** Joints in studs from the ground between the feet. */
export const JOINTS: Record<Limb, V3> = { Root: [0, 2, 0], Torso: [0, 2.4, 0], Head: [0, 4, 0], LeftArm: [-1.5, 3.9, 0], RightArm: [1.5, 3.9, 0], LeftLeg: [-0.5, 2, 0], RightLeg: [0.5, 2, 0] };
export interface PartSpec { name: string; limb: Limb; size: V3; at: V3; color: RGB; round?: boolean; glow?: boolean }
const shade = (c: RGB, k: number) => c.map(v => Math.max(0, Math.min(1, v * k))) as RGB;
const seedOf = (name: string) => [...name].reduce((s, c, i) => s + c.charCodeAt(0) * (i + 3), 0);

/** Rounded lumps of hair: centre and radii in head sizes from the head's centre. */
export function hairBlobs(look: Look, seed: number): { c: V3; r: V3 }[] {
 if (look.hairLength === "bald" || look.hairStyle === "buzz") return [];
 let s = seed * 9301 + 49297;
 const rnd = (a: number, b: number) => { s = (s * 1103515245 + 12345) % 2147483648; return a + (b - a) * (s / 2147483648); };
 const cap: { c: V3; r: V3 }[] = [{ c: [0, 0.27, 0.05], r: [0.57, 0.36, 0.56] }, { c: [0, 0.08, 0.24], r: [0.55, 0.44, 0.40] }];
 const tufts = [-1, 1].map(k => ({ c: [k * 0.5, 0.18, -0.06] as V3, r: [0.10, 0.20, 0.24] as V3 }));
 if (look.hairLength === "short" && !look.female) {
  const curly = look.hairStyle === "curly", w = curly ? 0.2 : 0.17;
  const fringe = [-0.4, -0.2, 0, 0.2, 0.4].map(x => ({ c: [x, 0.41 + rnd(-0.02, 0.05), -0.40 + Math.abs(x) * 0.12] as V3, r: [w, w * 0.8, w * 0.95] as V3 }));
  const crown = Array.from({ length: curly ? 12 : 7 }, () => ({ c: [rnd(-0.35, 0.35), 0.54 + rnd(-0.03, 0.04), rnd(-0.2, 0.35)] as V3, r: [0.23, 0.15, 0.23] as V3 }));
  return [...cap, ...tufts, ...fringe, ...crown];
 }
 const drop = ({ short: 0.55, medium: 0.95, long: 1.55 } as Record<string, number>)[look.hairLength] ?? 0.95;
 const bangs = [{ c: [0.2, 0.39, -0.40] as V3, r: [0.38, 0.17, 0.17] as V3 }, { c: [-0.28, 0.40, -0.38] as V3, r: [0.30, 0.15, 0.17] as V3 }];
 if (look.hairStyle === "ponytail") return [...cap, ...bangs, ...tufts, { c: [0, 0.12, 0.62], r: [0.17, 0.2, 0.17] }, { c: [0, -0.25, 0.72], r: [0.15, 0.42, 0.15] }];
 return [...cap, ...bangs, { c: [0, 0.32 - drop / 2, 0.42], r: [0.54, drop / 2 + 0.12, 0.22] },
  ...[-1, 1].map(k => ({ c: [k * 0.55, 0.26 - drop * 0.34, 0.06] as V3, r: [0.13, drop * 0.36 + 0.1, 0.36] as V3 }))];
}

/** Every part of one avatar, already at its own size. */
export function avatarParts(name: string, look: Look): PartSpec[] {
 const parts: PartSpec[] = [];
 const cuff = shade(look.top, 0.8), white: RGB = [0.94, 0.94, 0.93], sole: RGB = [0.1, 0.1, 0.12], stripe: RGB = [0.86, 0.16, 0.2];
 // `at` is given from the ground and stored from the limb's joint
 const add = (n: string, limb: Limb, size: V3, at: V3, color: RGB, more: Partial<PartSpec> = {}) => parts.push({ name: n, limb, color, ...more,
  size: size.map(v => v * look.scale) as V3, at: at.map((v, i) => (v - JOINTS[limb][i]) * look.scale) as V3 });
 add("Hips", "Root", [1.99, 0.42, 0.99], [0, 2.2, 0], look.bottom);
 add("Chest", "Torso", [1.98, 1.6, 0.98], [0, 3.2, 0], look.top);
 add("Face", "Head", [1.2, 1.2, 1.2], [0, 4.6, 0], look.skin);
 for (const [side, x] of [["Left", -1], ["Right", 1]] as const) {
  const arm = (side + "Arm") as Limb, leg = (side + "Leg") as Limb;
  add(side + "Sleeve", arm, [0.98, look.shortSleeves ? 1 : 1.75, 0.98], [x * 1.5, look.shortSleeves ? 3.4 : 3.025, 0], look.top);
  add(side + "Cuff", arm, [1.01, 0.14, 1.01], [x * 1.5, look.shortSleeves ? 2.98 : 2.24, 0], cuff);
  add(side + "Hand", arm, [0.97, look.shortSleeves ? 1.05 : 0.3, 0.97], [x * 1.5, look.shortSleeves ? 2.375 : 2.0, 0], look.skin);
  add(side + "Trouser", leg, [0.98, look.shorts ? 1 : 1.75, 0.98], [x * 0.5, look.shorts ? 1.5 : 1.125, 0], look.bottom);
  if (look.shorts) add(side + "Shin", leg, [0.97, 0.75, 0.97], [x * 0.5, 0.625, 0], look.skin);
  add(side + "Shoe", leg, [1, 0.25, 1], [x * 0.5, 0.125, 0], white);
  add(side + "Sole", leg, [1.02, 0.07, 1.02], [x * 0.5, 0.035, 0], sole);
  add(side + "Stripe", leg, [1.02, 0.05, 1.02], [x * 0.5, 0.21, 0], stripe);
 }
 if (look.dress) add("Skirt", "Root", [2.5, 1.2, 1.5], [0, 1.75, 0], look.bottom);
 const H = 1.2, onHead = (c: V3): V3 => [c[0] * H, 4.6 + c[1] * H, c[2] * H];
 if (look.hairLength !== "bald") add("HairBase", "Head", [1.045 * H, 0.46 * H, 1.02 * H], onHead([0, 0.30, 0.045]), look.hair);
 if (look.hairLength !== "bald") add("HairFront", "Head", [1.045 * H, (look.hairStyle === "buzz" ? 0.12 : 0.24) * H, 0.1 * H], onHead([0, look.hairStyle === "buzz" ? 0.47 : 0.41, -0.475]), look.hair);
 const blobs = hairBlobs(look, seedOf(name));
 for (const b of blobs) add("Hair", "Head", b.r.map(v => v * 2 * H) as V3, onHead(b.c), look.hair, { round: true });
 if (blobs.length && look.female) for (const [x, w] of [[-0.43, 0.13], [-0.17, 0.13], [-0.30, 0.05]]) add("Bow", "Head", [w * 2 * H, 0.18 * H, 0.12 * H], onHead([x, 0.62, -0.18]), [0.95, 0.25, 0.6], { round: true });
 add("Held", "Torso", [1.1, 0.8, 0.8], [0, 3.1, -2.05], [1, 0.85, 0.3], { glow: true });
 return parts;
}

// ---- drawn faces and shirt prints: round-cornered frames on a SurfaceGui
/** One mark: centre and size as fractions of the canvas, degrees, colour; `cut` keeps only its top or bottom half; `text` is a glyph. */
export interface Mark { x: number; y: number; w: number; h: number; rot: number; color: RGB; cut?: "top" | "bottom"; text?: string; square?: boolean }
const INK: RGB = [0.035, 0.03, 0.03], WHITE: RGB = [1, 1, 1], RED: RGB = [0.86, 0.16, 0.2], TEAR: RGB = [0.35, 0.72, 1];
// drawn in head sizes from the middle, z up, like the Blender decals
const spot = (cx: number, cz: number, rx: number, rz: number, color: RGB, cut?: Mark["cut"]): Mark => ({ x: 0.5 + cx, y: 0.5 - cz, w: rx * 2, h: rz * 2, rot: 0, color, ...(cut ? { cut } : {}) });
const line = (pts: [number, number][], w: number, color: RGB): Mark[] => pts.slice(1).map(([x1, z1], i) => {
 const [x0, z0] = pts[i], dx = x1 - x0, dy = z0 - z1;
 return { x: 0.5 + (x0 + x1) / 2, y: 0.5 - (z0 + z1) / 2, w: Math.hypot(dx, dy) + w, h: w, rot: Math.atan2(dy, dx) * 180 / Math.PI, color };
});
const arc = (cx: number, cz: number, rx: number, rz: number, a0: number, a1: number, w: number) => line(Array.from({ length: 8 }, (_, i) => {
 const a = (a0 + (a1 - a0) * i / 7) * Math.PI / 180; return [cx + rx * Math.cos(a), cz + rz * Math.sin(a)] as [number, number];
}), w, INK);
const both = (f: (s: number) => Mark[]) => [-1, 1].flatMap(f);
const EX = 0.19, EZ = 0.06;
export const FACE_MARKS: Record<string, Mark[]> = {
 eyes_dot: both(s => [spot(s * EX, EZ, 0.052, 0.088, INK), spot(s * EX + 0.016, EZ + 0.035, 0.018, 0.024, WHITE)]),
 eyes_wide: both(s => [spot(s * EX, EZ + 0.01, 0.098, 0.115, INK), spot(s * EX, EZ + 0.01, 0.08, 0.097, WHITE), spot(s * EX, EZ + 0.01, 0.026, 0.032, INK)]),
 eyes_joy: both(s => arc(s * EX, EZ - 0.03, 0.075, 0.085, 15, 165, 0.032)),
 eyes_shut: both(s => arc(s * EX, EZ + 0.03, 0.075, 0.05, 200, 340, 0.03)),
 brows_up: both(s => arc(s * EX, 0.2, 0.08, 0.05, 30, 150, 0.026)),
 brows_worried: both(s => line([[s * 0.10, 0.25], [s * 0.18, 0.23], [s * 0.27, 0.185]], 0.03, INK)),
 brows_angry: both(s => line([[s * 0.08, 0.15], [s * 0.18, 0.19], [s * 0.28, 0.24]], 0.042, INK)),
 mouth_smile: arc(0, -0.12, 0.13, 0.09, 200, 340, 0.028),
 mouth_grin: [spot(0, -0.13, 0.165, 0.135, INK, "bottom"), spot(0, -0.143, 0.14, 0.10, WHITE, "bottom")],
 mouth_laugh: [spot(0, -0.13, 0.15, 0.17, INK, "bottom"), spot(0, -0.255, 0.085, 0.035, RED), { x: 0.5, y: 0.648, w: 0.22, h: 0.035, rot: 0, color: WHITE, square: true }],
 mouth_talk: [spot(0, -0.19, 0.08, 0.055, INK), spot(0, -0.215, 0.045, 0.022, RED)],
 mouth_o: [spot(0, -0.21, 0.052, 0.068, INK)],
 mouth_gasp: [spot(0, -0.21, 0.08, 0.10, INK), spot(0, -0.26, 0.05, 0.035, RED)],
 mouth_frown: arc(0, -0.27, 0.11, 0.08, 25, 155, 0.028),
 mouth_wobble: line([[-0.13, -0.22], [-0.08, -0.19], [-0.03, -0.22], [0.03, -0.19], [0.08, -0.22], [0.13, -0.19]], 0.028, INK),
 mouth_wail: [spot(0, -0.29, 0.13, 0.13, INK, "top"), spot(0, -0.265, 0.07, 0.022, RED)],
 tears: both(s => line([[s * EX, 0], [s * EX, -0.17], [s * (EX + 0.01), -0.33]], 0.045, TEAR)),
 sweat: [spot(0.31, 0.19, 0.026, 0.042, TEAR)],
};
/** The chest: 2 x 1.6 studs. */
export function shirtMarks(name: string, look: Look): Mark[] {
 const dark = shade(look.top, 0.62), accent: RGB = look.top.reduce((a, b) => a + b) / 3 > 0.55 ? [0.88, 0.2, 0.24] : [0.98, 0.82, 0.2];
 const neck: Mark = { x: 0.5, y: 0, w: 0.42, h: 0.32, rot: 0, color: dark, cut: "bottom" };
 const bar = (x: number, y: number, w: number, h: number, color: RGB): Mark => ({ x, y, w, h, rot: 0, color, square: true });
 if (look.print === "hoodie") return [neck, bar(0.5, 0.73, 0.46, 0.31, dark), bar(0.42, 0.29, 0.025, 0.28, WHITE), bar(0.58, 0.28, 0.025, 0.25, WHITE)];
 if (look.print === "jacket") return [bar(0.5, 0.18, 0.13, 0.36, WHITE), bar(0.5, 0.67, 0.025, 0.62, dark), bar(0.21, 0.74, 0.22, 0.04, dark), bar(0.79, 0.74, 0.22, 0.04, dark)];
 if (look.print !== "badge") return [neck];
 const art = ["star", "heart", "stripes", "bolt"][seedOf(name) % 4];
 if (art === "stripes") return [0.81, 0.575, 0.34].map(y => bar(0.5, y, 0.98, 0.11, accent)).concat(neck);
 return [neck, { x: 0.5, y: 0.56, w: 0.6, h: 0.75, rot: 0, color: accent, text: art === "heart" ? "\u2665" : art === "bolt" ? "\u26A1" : "\u2605" }];
}
