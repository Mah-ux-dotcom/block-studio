/**
 * Directions written in a prompt, read so the plan does what it says (no language model, instant):
 *  shots   "close-up of Kai", "wide shot", "medium shot on Mara", "full body"
 *  angles  "from above", "high angle", "bird's-eye", "from below", "low angle"
 *  moods   "Mara smiles", "Kai says angrily", "she blushes", "shocked", "in tears"
 * Every cue found is reported in the director's notes, so the plan can be checked before it runs.
 */
export type ShotKind = "close" | "medium" | "wide";
export type Angle = "eye" | "high" | "low";
export type Mood = "smiling" | "laughing" | "angry" | "sad" | "crying" | "blushing" | "surprised" | "nervous" | "serious" | "scared";

const SHOT: [ShotKind, RegExp][] = [
 ["close", /\b(?:extreme\s+)?close[\s-]?ups?\b|\bcloseups?\b|\bclose\s+shot\b|\bportrait\s+shot\b|\bface\s+shot\b/i],
 ["medium", /\b(?:medium|mid)[\s-]?shots?\b|\bwaist[\s-]up\b|\bupper\s+body\s+shot\b|\bcowboy\s+shot\b/i],
 ["wide", /\b(?:wide|long|full|establishing|two)[\s-]?shots?\b|\bfull[\s-]body\b|\bwide\s+view\b/i],
];
const ANGLE: [Angle, RegExp][] = [
 ["high", /\bfrom\s+above\b|\bhigh[\s-]angle\b|\bbird'?s[\s-]eye\b|\btop[\s-]down\b|\blooking\s+down\s+(?:at|on)\b/i],
 ["low", /\bfrom\s+below\b|\blow[\s-]angle\b|\bworm'?s[\s-]eye\b|\blooking\s+up\s+at\b/i],
];
const MOOD: [Mood, RegExp][] = [
 ["crying", /\b(?:cry|cries|crying|cried|sobs?|sobbing|in\s+tears|tearful(?:ly)?)\b/i],
 ["laughing", /\b(?:laugh|laughs|laughing|laughed|giggles?|giggling)\b/i],
 ["blushing", /\b(?:blush|blushes|blushing|blushed|shy|shyly|embarrassed|flustered)\b/i],
 ["angry", /\b(?:angry|angrily|furious(?:ly)?|glares?|glaring|mad|annoyed|snaps?|snapped|scowls?)\b/i],
 ["surprised", /\b(?:surprised|shocked|gasps?|gasping|stunned|amazed|startled)\b/i],
 ["scared", /\b(?:scared|afraid|terrified|frightened|fearful(?:ly)?)\b/i],
 ["sad", /\b(?:sad|sadly|upset|heartbroken|gloomy|downcast)\b/i],
 ["nervous", /\b(?:nervous(?:ly)?|anxious(?:ly)?|worried|hesitant(?:ly)?|awkward(?:ly)?)\b/i],
 ["smiling", /\b(?:smile|smiles|smiling|smiled|smirks?|smirking|grins?|grinning|happy|happily|cheerful(?:ly)?|beams?|beaming)\b/i],
 ["serious", /\b(?:serious(?:ly)?|stern(?:ly)?|calm(?:ly)?|cold(?:ly)?|blank(?:ly)?|expressionless|flatly|quiet(?:ly)?)\b/i],
];

export function shotCue(text: string): ShotKind | null { for (const [k, re] of SHOT) if (re.test(text)) return k; return null; }
export function angleCue(text: string): Angle | null { for (const [k, re] of ANGLE) if (re.test(text)) return k; return null; }
export function moodCue(text: string): Mood | null { for (const [k, re] of MOOD) if (re.test(text)) return k; return null; }

/** Who a direction is about: "close-up of/on Kai", "Kai's face", else the first name mentioned. */
export function targetCue(text: string, names: string[]): string | null {
 const esc = (n: string) => n.replace(/[^A-Za-z0-9 ]/g, "");
 for (const n of names) if (new RegExp("\\b(?:of|on|at)\\s+" + esc(n) + "\\b", "i").test(text) || new RegExp("\\b" + esc(n) + "'s\\s+face\\b", "i").test(text)) return n;
 let first: { n: string; at: number } | null = null;
 for (const n of names) {
  const m = new RegExp("\\b" + esc(n) + "\\b", "i").exec(text);
  if (m && (!first || m.index < first.at)) first = { n, at: m.index };
 }
 return first?.n ?? null;
}

/** Everything a sentence says about the camera and faces (quoted speech is not read for cues). */
export function readCues(sentence: string, names: string[]) {
 const plain = sentence.replace(/["“][^"”]*["”]/g, " ");
 return { shot: shotCue(plain), angle: angleCue(plain), mood: moodCue(plain), target: targetCue(plain, names),
  together: /\b(both|together|the two|two[\s-]shot|everyone)\b/i.test(plain) };
}
