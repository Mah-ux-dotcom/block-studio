/**
 * Reads acting out of a story: who smirks, who crosses their arms, who turns away, and which shot a
 * line deserves. Names come from characters/acting.json, so Blender can stage every one of them.
 */
import { expressionNameFor } from "../integrations/comfyPlan";

export interface Cue { expression?: string; pose?: string; turned?: boolean }

const EXPRESSIONS: [RegExp, string][] = [
 [/\bsmirk(s|ed|ing)?\b|\b(cocky|crooked|sly) (smile|grin)\b|\bgrin(s|ned|ning)?\b/, "smirk"],
 [/\b(laugh|chuckle|giggle)(s|d|ed|ing)?\b/, "laugh"],
 [/\b(smile|smiles|smiled|smiling|softens)\b/, "restrained_smile"],
 [/\b(glare|threaten)(s|d|ed|ing)?\b|\b(menacing(ly)?|cold(ly)? stares?|looms?)\b/, "intimidating"],
 [/\b(shout|yell|scream|snarl|rage)(s|d|ed|ing)?\b|\b(angry|angrily|furious(ly)?|in anger)\b/, "anger"],
 [/\b(shocked|stunned|horrified|gasp(s|ed)?|freezes|in shock|wide-eyed)\b/, "shock"],
 [/\b(frustrated|annoyed|irritated|grits? (his|her|their) teeth)\b/, "frustration"],
 [/\b(disappointed|sighs?|sighed|let down)\b/, "disappointment"],
 [/\b(exhausted|tired(ly)?|weary|wearily|drained|panting)\b/, "exhaustion"],
 [/\b(holds? back|fights? back tears|voice breaks|swallows hard|trembl(es|ing))\b/, "holding_back"],
 [/\b(sad(ly)?|cr(y|ies|ying|ied)|tears|weeps?|heartbroken)\b/, "sadness"],
 [/\b(stoic|expressionless|unmoved|keeps? a straight face)\b/, "restrained"],
];
const POSES: [RegExp, string][] = [
 [/\b(fighting stance|raises? (his|her|their) (fists|guard)|ready to fight|squares? up)\b/, "fighting"],
 [/\b(punch|punches|throws a punch|swings at|strikes)\b/, "punching"],
 [/\b(cross(es|ed|ing)? (his|her|their) arms|arms crossed|folds? (his|her|their) arms)\b/, "arms_crossed"],
 [/\bhands? in (his|her|their) pockets?\b/, "hands_in_pockets"],
 [/\bhands? on (his|her|their) hips?\b/, "hand_on_hip"],
 [/\b(points? at|pointing at)\b/, "pointing"],
 [/\b(walks?|walking|strides?|storms? (in|out|off))\b/, "walking"],
 [/\b(slump(s|ed)?|shoulders (sink|drop)|hangs? (his|her|their) head)\b/, "slumped"],
 [/\b(looks? back|looks? over (his|her|their) shoulder|glances? back)\b/, "looking_back"],
 [/\b(turn(s|ed) (his|her|their) back|turns? away|with (his|her|their) back|seen from behind)\b/, "back_tense"],
];
const TURNED = new Set(["looking_back", "back_tense"]);
const first = (list: [RegExp, string][], text: string) => list.find(([re]) => re.test(text))?.[1];

/** The acting written in one sentence (quotes already removed). */
export function cueIn(sentence: string): Cue {
 const s = sentence.toLowerCase();
 const expression = first(EXPRESSIONS, s), pose = first(POSES, s);
 return { ...(expression ? { expression } : {}), ...(pose ? { pose } : {}), ...(pose && TURNED.has(pose) ? { turned: true } : {}) };
}

/** Who a sentence is about: each clause belongs to the last name before it. */
export function cuesByName(sentence: string, names: string[]): Record<string, Cue> {
 const found: { name: string; at: number }[] = [];
 for (const name of names) for (const m of sentence.matchAll(new RegExp("\\b" + name.replace(/[^A-Za-z0-9 ]/g, "") + "\\b", "gi"))) found.push({ name, at: m.index ?? 0 });
 found.sort((a, b) => a.at - b.at);
 const out: Record<string, Cue> = {};
 found.forEach((f, i) => { const cue = cueIn(sentence.slice(f.at, found[i + 1]?.at)); if (Object.keys(cue).length) out[f.name] = { ...out[f.name], ...cue }; });
 return out;
}

export interface PlannedShot {
 shot: string; target: number | null; yaw: number; angle?: string; expression?: string; pose?: string; turn?: number;
 cast?: Record<string, { expression?: string; pose?: string }>; line?: { speaker: string; text: string };
}

/** Where the camera goes for a line in a comic. The feeling decides first, then variety. */
export function comicShot(k: number, expression: string, people: number): Pick<PlannedShot, "shot" | "yaw" | "angle"> {
 const side = k % 2 ? -1 : 1;
 if (expression === "intimidating" || expression === "anger") return { shot: "close", yaw: 26 * side, angle: "low" };
 if (expression === "sadness" || expression === "disappointment" || expression === "exhaustion") return { shot: "close", yaw: 40 * side, angle: "high" };
 if (expression === "shock") return { shot: "extreme", yaw: 14 * side };
 const cycle: Pick<PlannedShot, "shot" | "yaw" | "angle">[] = [
  { shot: "close", yaw: 34 }, { shot: "close", yaw: -30, angle: "low" }, { shot: people > 1 ? "over" : "medium", yaw: 20 },
  { shot: "close", yaw: -78 }, { shot: "medium", yaw: -28 }, { shot: "extreme", yaw: 24 }];
 return cycle[k % cycle.length];
}

/** Expression for a line: what the story says about the speaker, else what the words suggest. */
export const lineExpression = (cue: Cue | undefined, text: string) => cue?.expression || expressionNameFor(text);
