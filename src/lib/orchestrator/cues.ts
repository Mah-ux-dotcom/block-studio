/**
 * Directions written in a prompt, read so the plan does what it says (no language model, instant):
 *  shots   "close-up of Kai", "wide shot", "medium shot on Mara", "full body"
 *  angles  "from above", "high angle", "overhead", "bird's-eye", "from below", "low angle", "worm's-eye"
 *  poses   "hands raised", "claps", "reaches for", "arms crossed", "fists up"
 *  camera  "Jake's POV" (through a character's eyes), "speed lines" / "blur" (motion)
 *  moods   "Mara smiles", "Kai says angrily", "she blushes", "shocked", "in tears"
 * Every cue found is reported in the director's notes, so the plan can be checked before it runs.
 */
export type ShotKind = "close" | "medium" | "wide";
export type Angle = "eye" | "high" | "low" | "overhead" | "worm";
export type Pose = "arms_raised" | "fist_raised" | "clap" | "reach" | "arms_crossed" | "guard";
export type Mood = "smiling" | "laughing" | "angry" | "sad" | "crying" | "blushing" | "surprised" | "nervous" | "serious" | "scared";

const SHOT: [ShotKind, RegExp][] = [
 ["close", /\b(?:extreme\s+)?close[\s-]?ups?\b|\bcloseups?\b|\bclose\s+shot\b|\bportrait\s+shot\b|\bface\s+shot\b/i],
 ["medium", /\b(?:medium|mid)[\s-]?shots?\b|\bwaist[\s-]up\b|\bupper\s+body\s+shot\b|\bcowboy\s+shot\b/i],
 ["wide", /\b(?:wide|long|full|establishing|two)[\s-]?shots?\b|\bfull[\s-]body\b|\bwide\s+view\b/i],
];
const ANGLE: [Angle, RegExp][] = [
 ["overhead", /\boverhead\b|\bbird'?s[\s-]eye\b|\btop[\s-]down\b|\bdirectly\s+above\b|\bstraight\s+down\b/i],
 ["worm", /\bworm'?s[\s-]eye\b|\bextreme(?:ly)?\s+low\b|\bfrom\s+the\s+(?:ground|floor)\b/i],
 ["high", /\bfrom\s+above\b|\bhigh[\s-]angle\b|\blooking\s+down\s+(?:at|on)\b/i],
 ["low", /\bfrom\s+below\b|\blow[\s-]angle\b|\blooking\s+up\s+at\b/i],
];
const POSE: [Pose, RegExp][] = [
 ["clap", /\bclap(?:s|ped|ping)?\b|\bhands?\s+(?:clapped|pressed|slammed|smashed)\s+together\b|\bpalms?\s+together\b/i],
 ["reach", /\breach(?:es|ing)?\s+(?:for|out|toward)|\bhands?\s+closing\s+in\b|\bgrab(?:s|bing)?\s+(?:at|for)\b|\blunges?\b|\bhands?\s+(?:coming|thrust)\s+(?:at|toward)/i],
 ["fist_raised", /\bfists?\s+(?:raised|in\s+the\s+air|pumped)\b|\braises?\s+(?:a|his|her|one)\s+fist\b/i],
 ["arms_raised", /\b(?:hands|arms)\s+(?:raised|up|in\s+the\s+air|lifted)\b|\braises?\s+(?:their|his|her|both)\s+(?:hands|arms)\b|\bcheer(?:s|ing)?\b/i],
 ["arms_crossed", /\barms?\s+(?:crossed|folded)\b|\b(?:crosses|folds)\s+(?:his|her|their)\s+arms\b/i],
 ["guard", /\bfists?\s+up\b|\bfighting\s+stance\b|\bguard\s+up\b|\bputs?\s+up\s+(?:his|her|their)\s+fists\b/i],
];
const MOOD: [Mood, RegExp][] = [
 ["crying", /\b(?:cry|cries|crying|cried|sobs?|sobbing|in\s+tears|tearful(?:ly)?)\b/i],
 ["laughing", /\b(?:laugh|laughs|laughing|laughed|giggles?|giggling)\b/i],
 ["blushing", /\b(?:blush|blushes|blushing|blushed|shy|shyly|embarrassed|flustered)\b/i],
 ["angry", /\b(?:angry|angrily|furious(?:ly)?|glares?|glaring|mad|annoyed|snaps?|snapped|scowls?)\b/i],
 ["surprised", /\b(?:surprised|shocked|gasps?|gasping|stunned|amazed|startled|confused|puzzled|bewildered|baffled)\b/i],
 ["scared", /\b(?:scared|afraid|terrified|frightened|fearful(?:ly)?)\b/i],
 ["sad", /\b(?:sad|sadly|upset|heartbroken|gloomy|downcast)\b/i],
 ["nervous", /\b(?:nervous(?:ly)?|anxious(?:ly)?|worried|hesitant(?:ly)?|awkward(?:ly)?)\b/i],
 ["smiling", /\b(?:smile|smiles|smiling|smiled|smirks?|smirking|grins?|grinning|happy|happily|cheerful(?:ly)?|beams?|beaming|confident(?:ly)?|cocky|smug(?:ly)?)\b/i],
 ["serious", /\b(?:serious(?:ly)?|stern(?:ly)?|calm(?:ly)?|cold(?:ly)?|blank(?:ly)?|expressionless|flatly|quiet(?:ly)?)\b/i],
];

export function shotCue(text: string): ShotKind | null { for (const [k, re] of SHOT) if (re.test(text)) return k; return null; }
export function angleCue(text: string): Angle | null { for (const [k, re] of ANGLE) if (re.test(text)) return k; return null; }
export function poseCue(text: string): Pose | null { for (const [k, re] of POSE) if (re.test(text)) return k; return null; }
/** "Jake's POV", "POV of Jake", "through Jake's eyes": the panel is seen from that character. */
export function povCue(text: string, names: string[]): string | null {
 const esc = (n: string) => n.replace(/[^A-Za-z0-9 ]/g, "");
 for (const n of names) if (new RegExp("\\b" + esc(n) + "'s\\s+(?:pov|point\\s+of\\s+view|eyes|view)\\b|\\b(?:pov|point\\s+of\\s+view)\\s+(?:of|from)\\s+" + esc(n) + "\\b", "i").test(text)) return n;
 return null;
}
/** Characters a panel says are not there: "Jake absent", "no sign of Jake", "where Jake should be". */
export function absentCue(text: string, names: string[]): string[] {
 const esc = (n: string) => n.replace(/[^A-Za-z0-9 ]/g, "");
 return names.filter(n => new RegExp("\\b" + esc(n) + "\\s+(?:is\\s+)?(?:absent|gone|nowhere|missing|vanished|not\\s+(?:there|in\\s+(?:the\\s+)?(?:frame|shot|panel)))\\b|"
  + "\\b(?:no\\s+sign\\s+of|without|no)\\s+" + esc(n) + "\\b|\\bwhere\\s+" + esc(n) + "\\s+(?:should\\s+be|was|stood)\\b", "i").test(text));
}
/** Speed lines and blur: a fast-motion panel. */
export function motionCue(text: string): boolean { return /\bspeed[\s-]lines\b|\bmotion\s+blur\b|\bblur(?:s|red|ry)?\b|\bwhoosh\b|\bin\s+a\s+flash\b/i.test(text); }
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
  together: /\b(both|together|the two|two[\s-]shot|everyone)\b/i.test(plain) && !/\bhands?\s+(?:clapped|pressed|slammed|smashed)\s+together\b|\bpalms?\s+together\b/i.test(plain),
  pose: poseCue(plain), pov: povCue(plain, names), motion: motionCue(plain), absent: absentCue(plain, names) };
}
