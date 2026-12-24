/**
 * Who a character is, in landmarks. Every trait runs -1..1 (0 = the average comic face) and feeds both
 * sides of the pipeline: Blender moulds the 3D face and hair from it (build_logic.face_targets) and the
 * redraw prompt names the traits that stand out. Words in the description decide; whatever is not
 * described is drawn from the character's id, so two characters never fall back to one shared face and a
 * character keeps theirs forever.
 */
import type { CharacterSpec } from "./characterSpec";

export const FACE_TRAITS = ["jaw", "chin", "faceLength", "cheekbones", "eyeTilt", "eyeSize", "eyeSpacing", "browThickness", "browArch", "noseBridge", "noseLength", "noseWidth", "lips"] as const;
export type FaceTrait = typeof FACE_TRAITS[number];
export interface FaceProfile { traits: Record<FaceTrait, number>; hairCut: string | null }
type Person = Pick<CharacterSpec, "id" | "gender" | "hair"> & { description?: string; age?: number; face?: FaceProfile };

/** Words a writer would use -> the trait they mean. */
const WORDS: [RegExp, FaceTrait, number][] = [
 [/\b(square|strong|broad|heavy|wide) jaw(line)?\b/, "jaw", 0.9], [/\b(slim|narrow|soft|slender|delicate) (jaw(line)?|face)\b/, "jaw", -0.8],
 [/\b(pointed|sharp) chin\b/, "chin", 0.8], [/\b(weak|small|round) chin\b/, "chin", -0.7],
 [/\b(long|narrow) face\b/, "faceLength", 0.8], [/\b(round|short|baby) face\b/, "faceLength", -0.8],
 [/\b(high|sharp|prominent) cheekbones?\b|\b(gaunt|hollow cheeks)\b/, "cheekbones", 0.9], [/\b(full|chubby|soft) cheeks\b/, "cheekbones", -0.8],
 [/\b(upturned|cat|fox|sharp) eyes\b|\bfox-?eyed\b/, "eyeTilt", 0.9], [/\b(droopy|downturned|gentle|sleepy|puppy) eyes\b/, "eyeTilt", -0.9],
 [/\b(big|large|wide|round) eyes\b/, "eyeSize", 0.9], [/\b(narrow|small|hooded|slit) eyes\b/, "eyeSize", -0.9],
 [/\bwide-?set eyes\b/, "eyeSpacing", 0.8], [/\bclose-?set eyes\b/, "eyeSpacing", -0.8],
 [/\b(thick|bushy|heavy) (eye)?brows\b/, "browThickness", 0.9], [/\b(thin|fine) (eye)?brows\b/, "browThickness", -0.9],
 [/\barched (eye)?brows\b/, "browArch", 0.9], [/\b(straight|flat) (eye)?brows\b/, "browArch", -0.8],
 [/\b(aquiline|hooked|roman|strong|broken) nose\b/, "noseBridge", 0.9], [/\b(button|snub|upturned) nose\b/, "noseBridge", -0.9],
 [/\blong nose\b/, "noseLength", 0.8], [/\b(short|small|button) nose\b/, "noseLength", -0.8],
 [/\b(wide|broad|flat) nose\b/, "noseWidth", 0.8], [/\b(narrow|thin) nose\b/, "noseWidth", -0.8],
 [/\bfull lips\b/, "lips", 0.9], [/\bthin lips\b/, "lips", -0.9],
];

/** Short cuts the MakeHuman hair pack can build, and how a prompt names them. */
export const HAIR_CUTS: Record<string, { words: RegExp; tags: string }> = {
 quiff: { words: /\b(quiff|spiky|swept[- ]up|undercut)\b/, tags: "quiff, hair swept up from the forehead, short sides" },
 fringe: { words: /\b(fringe|bangs|bowl cut)\b/, tags: "bangs over forehead, layered messy hair" },
 side: { words: /\b(side[- ]part(ed|ing)?|curtain|over one eye)\b/, tags: "side-parted hair, long bangs falling beside one eye" },
 slick: { words: /\b(slick(ed)?[- ]back|combed back|pomade)\b/, tags: "slicked-back hair, exposed forehead, a few loose strands" },
 crop: { words: /\b(buzz ?cut|crew cut|cropped|very short)\b/, tags: "buzz cut, very short cropped hair, exposed forehead" },
};
// by chance only cuts that show both eyes and a natural hairline: slick and crop bare the forehead, side covers an eye
const PICKABLE = ["quiff", "fringe"];

function randomFrom(seed: string) {
 let h = 2166136261;
 for (const c of seed) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); }
 return () => { h += 0x6d2b79f5; let t = h; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

export function faceProfile(spec: Person): FaceProfile {
 if (spec.face?.traits) return spec.face;
 const text = (spec.description || "").toLowerCase();
 const next = randomFrom(spec.id || text);
 const traits = {} as Record<FaceTrait, number>;
 // clearly one way or the other: a trait near 0 would be the shared average again
 for (const t of FACE_TRAITS) { const v = next() * 2 - 1; traits[t] = Math.round(Math.sign(v || 1) * (0.25 + 0.6 * Math.abs(v)) * 100) / 100; }
 if (spec.gender === "female") { traits.jaw = Math.min(traits.jaw, 0.1); traits.browThickness = Math.min(traits.browThickness, 0.2); traits.eyeSize = Math.max(traits.eyeSize, 0.1); }
 for (const [re, trait, v] of WORDS) if (re.test(text)) traits[trait] = v;
 let hairCut: string | null = null;
 const pick = PICKABLE[Math.floor(next() * PICKABLE.length)];
 if (spec.hair?.length === "short" && (spec.hair.style || "straight") === "straight" && spec.gender !== "female")
  hairCut = Object.keys(HAIR_CUTS).find(k => HAIR_CUTS[k].words.test(text)) || pick;
 return { traits, hairCut };
}

const NAMES: Record<FaceTrait, [string, string]> = { // [strongly negative, strongly positive]
 jaw: ["slender jaw", "broad square jaw"], chin: ["rounded chin", "pointed chin"], faceLength: ["short face", "long face"],
 cheekbones: ["smooth cheeks", "high cheekbones, hollow cheeks"], eyeTilt: ["tareme, drooping eyes", "tsurime, upturned eyes"],
 eyeSize: ["(narrow eyes:1.25)", "large expressive eyes"], eyeSpacing: ["", ""], browThickness: ["thin eyebrows", "thick eyebrows"],
 browArch: ["straight eyebrows", "arched eyebrows"], noseBridge: ["small soft nose", "aquiline nose, strong nose bridge"],
 noseLength: ["short nose", "long nose"], noseWidth: ["narrow nose", "wide nose"], lips: ["thin lips", "full lips"],
};

/** The four traits that stand out most (more would blur each other), plus the haircut. */
export function faceTags(spec: Person): string {
 const { traits, hairCut } = faceProfile(spec);
 const strong = FACE_TRAITS.filter(t => NAMES[t][traits[t] > 0 ? 1 : 0]).sort((a, b) => Math.abs(traits[b]) - Math.abs(traits[a])).slice(0, 4);
 const tags = strong.map(t => NAMES[t][traits[t] > 0 ? 1 : 0]);
 if (hairCut) tags.push(HAIR_CUTS[hairCut]?.tags || "");
 return tags.filter(Boolean).join(", ");
}
