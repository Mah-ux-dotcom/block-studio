/**
 * Shot and acting plan for Roblox story videos (pure; unit-tested).
 *
 * One plan drives both productions: the Blender animation reads it as `plan` in anim.json, and the
 * Roblox Studio cutscene gets it as Luau tables, so both cut at the same moments with the same acting.
 *
 * Pacing follows short-form story videos: a new picture every second or two, cut on a word, framed for
 * the feeling (shock goes in close, walking gets a travelling camera, a sad line is seen from above).
 */
import { wordCaptions, type Cue } from "./animationPlan";

export type Emotion = "calm" | "happy" | "laugh" | "shock" | "scared" | "sad" | "cry" | "angry";
export type Action = "idle" | "talk" | "walk" | "run" | "sit" | "wave" | "cheer" | "point" | "look_around" | "cry" | "startle" | "hold" | "jump" | "hug";
export type StoryShot = "establishing" | "wide" | "two_shot" | "full" | "close" | "face" | "track" | "over";
export interface Act { action: Action; emotion: Emotion; /** not in this shot: missing from the story, or left behind */ hidden?: boolean }
export interface StoryBeat {
 start: number; end: number; shot: StoryShot; subject: number; /** who is heard and on screen talking; null for a narrator */
 speaker: number | null; speech: [number, number] | null; text: string; side: 1 | -1; angle: "eye" | "low" | "high"; acts: Act[];
}

const EMOTIONS: [RegExp, Emotion][] = [
 [/\bsurprise!/, "laugh"],
 [/\b(cr(y|ies|ied|ying)|sobb?(s|ed|ing)?|weep(s|ing)?|wept|tears?|heartbroken|funeral)\b/, "cry"],
 [/\b(laugh(s|ed|ing)?|giggl(e|es|ed|ing)|haha|joke[sd]?|hilarious)\b/, "laugh"],
 [/\b(scream(s|ed|ing)?|gasp(s|ed)?|shock(ed)?|suddenly|froze|freezes|couldn'?t believe|what the|no way|exploded?|crash(ed)?|disappeared|vanished|gone)\b/, "shock"],
 [/\b(scared|afraid|terrified|fear(s|ed)?|dark figure|monster|creepy|hid(es|ing)?|nightmare|danger(ous)?|help)\b/, "scared"],
 [/\b(angry|angrily|furious(ly)?|yell(s|ed|ing)?|shout(s|ed|ing)?|mad at|hates?|hated|how dare|stop it)\b/, "angry"],
 [/\b(sad(ly)?|sorry|miss(ed|es)?|lost|alone|lonely|died|dead|goodbye|never (came|saw|see)|hurt|cold)\b/, "sad"],
 [/\b(happy|happily|smil(e|es|ed|ing)|love[sd]?|excited|best|favou?rite|yay|yeah|great|awesome|fun|birthday|friends?|won|win|thanks?|proud)\b/, "happy"],
];
const ACTIONS: [RegExp, Action][] = [
 [/\b(ran|runs?|running|chas(e|es|ed|ing)|escap(e|es|ed|ing)|rush(es|ed)?|sprint(s|ed)?|hurr(y|ies|ied))\b/, "run"],
 [/\b(walk(s|ed|ing)?|went|goes|going (to|home)|came|arriv(e|es|ed)|follow(s|ed|ing)?|head(s|ed) (to|home|for)|enter(s|ed)?|on (my|his|her|their|the) way)\b/, "walk"],
 [/\b(sat|sits?|sitting|dinner|lunch|breakfast)\b/, "sit"],
 [/\b(wav(e|es|ed|ing)|hello|hi|hey|goodbye|bye)\b/, "wave"],
 [/\bhug(s|ged|ging)?\b/, "hug"],
 [/\b(cheer(s|ed|ing)?|celebrat(e|es|ed|ing)|won|yay|danc(e|es|ed|ing))\b/, "cheer"],
 [/\b(jump(s|ed|ing)?|leap(s|t|ed)?)\b/, "jump"],
 [/\b(point(s|ed|ing)?|look at|over there|that one)\b/, "point"],
 [/\b(look(s|ed|ing)? (for|around)|search(es|ed|ing)?|where (is|are|was|did))\b/, "look_around"],
 [/\b(h[eo]ld(s|ing)?|carr(y|ies|ied)|gave|gives?|picked up|found|box|letter|phone)\b/, "hold"],
];
const first = <T>(list: [RegExp, T][], text: string) => list.find(([re]) => re.test(text))?.[1];

/** What a line feels like. A cry for joy ("I love it!") still reads as happy because words decide first. */
export function emotionOf(text: string): Emotion {
 const s = text.toLowerCase();
 return first(EMOTIONS, s) ?? (/!\s*$/.test(text) ? "happy" : "calm");
}
/** The body language a line asks for; `spoken` lines are talked, narrated ones are acted out. */
export function actionOf(text: string, spoken: boolean): Action {
 const named = first(ACTIONS, text.toLowerCase()), e = emotionOf(text);
 if (named && !((named === "cheer" || named === "hug") && (e === "cry" || e === "sad"))) return named;
 if (e === "cry") return "cry";
 if (e === "shock") return "startle";
 return spoken ? "talk" : "idle";
}

/** Who a narrated line is about: the first name in it, "I" for the first character, else whoever it was before. */
export function subjectOf(text: string, cast: string[], previous: number): number {
 const hits = cast.map((n, i) => ({ i, at: text.search(new RegExp("\\b" + n.replace(/[^A-Za-z0-9 ]/g, "") + "\\b", "i")) })).filter(h => h.at >= 0).sort((a, b) => a.at - b.at);
 if (hits.length) return hits[0].i;
 return /\b(I|[Mm]y|[Mm]e|I'm|I'd|I'll)\b/.test(text) ? 0 : previous;
}

/** Cut points inside one line, on word starts, so no shot is much longer than maxShot. */
export function cutsOnWords(cue: Cue, maxShot: number): number[] {
 const length = cue.end - cue.start, pieces = Math.max(1, Math.round(length / maxShot));
 const starts = wordCaptions([cue]).map(w => w.start).slice(1);
 const cuts: number[] = [];
 for (let k = 1; k < pieces && starts.length; k++) {
  const want = cue.start + (length * k) / pieces;
  const at = starts.reduce((a, b) => Math.abs(b - want) < Math.abs(a - want) ? b : a);
  const last = cuts.at(-1) ?? cue.start;
  if (at - last > 0.6 && cue.end - at > 0.5) cuts.push(at);
 }
 return cuts;
}

const MOVING = new Set<Action>(["walk", "run"]);
function frame(act: Act, piece: number, count: number, people: number): { shot: StoryShot; angle: StoryBeat["angle"] } {
 if (MOVING.has(act.action)) return [{ shot: "track", angle: "eye" }, { shot: "full", angle: "low" }, { shot: "close", angle: "eye" }][piece % 3] as never;
 if (act.emotion === "shock" || act.emotion === "scared") return piece % 2 ? { shot: "full", angle: "high" } : { shot: "face", angle: "eye" };
 if (act.emotion === "cry" || act.emotion === "sad") return piece % 2 ? { shot: "face", angle: "eye" } : { shot: "close", angle: "high" };
 if (act.emotion === "angry") return piece % 2 ? { shot: "face", angle: "eye" } : { shot: "close", angle: "low" };
 if (act.action === "cheer" || act.action === "jump" || act.action === "sit" || act.action === "wave") return piece % 2 ? { shot: "close", angle: "eye" } : { shot: "full", angle: "low" };
 const pair: { shot: StoryShot; angle: StoryBeat["angle"] }[] = [{ shot: "close", angle: "low" }, { shot: "two_shot", angle: "eye" }, { shot: "over", angle: "eye" }, { shot: "full", angle: "low" }, { shot: "face", angle: "eye" }];
 const solo: typeof pair = [{ shot: "close", angle: "low" }, { shot: "full", angle: "eye" }, { shot: "face", angle: "eye" }, { shot: "wide", angle: "low" }];
 const cycle = people > 1 ? pair : solo;
 return cycle[(count + piece) % cycle.length];
}
/** What the others do while one acts: walk along, look on, or share the feeling. */
function supporting(act: Act): Act {
 const emotion: Emotion = act.emotion === "laugh" ? "happy" : act.emotion === "cry" ? "sad" : act.emotion === "angry" ? "scared" : act.emotion;
 return { action: MOVING.has(act.action) || act.action === "sit" || act.action === "hug" ? act.action : act.emotion === "shock" ? "startle" : "idle", emotion };
}

const BACK = /\b(found|finds?|saw|sees?|appear(s|ed)|came back|returned|there (was|stood)|met|meets?)\b/i;
const GONE = /\b(gone|missing|vanished|disappeared|never came( back| home)?|wasn'?t there|taken)\b/i;
const TOGETHER = /\b(they|we|us|both|together|everyone|each other)\b/i;
/** A plain line keeps the last strong feeling: somebody who just lost a friend does not grin while running. */
const LINGERS: Partial<Record<Emotion, Emotion>> = { shock: "scared", scared: "scared", cry: "sad", sad: "sad" };
const named = (name: string, text: string) => new RegExp("\\b" + name.replace(/[^A-Za-z0-9 ]/g, "") + "\\b", "i").test(text);

/** The feeling a plain line inherits after these lines: how one scene ends is how the next one starts. */
export const feelingAfter = (cues: Cue[], cast: string[]) => cues.reduce<Emotion>((now, c) => {
 const e = emotionOf(c.text);
 return e === "calm" && !cast.includes(c.speaker) ? LINGERS[now] ?? "calm" : e;
}, "calm");

export function planStory(cues: Cue[], cast: string[], opts: { intro?: number; outro?: number; maxShot?: number; /** how the scene before ended */ mood?: Emotion } = {}): StoryBeat[] {
 const intro = opts.intro ?? 1.2, outro = opts.outro ?? 1.5, maxShot = opts.maxShot ?? 1.8;
 const rest = (action: Action, emotion: Emotion): Act[] => cast.map(() => ({ action, emotion }));
 const beats: StoryBeat[] = [];
 const base = { speaker: null, speech: null, text: "", side: 1 as const, angle: "eye" as const };
 let feeling: Emotion = LINGERS[opts.mood ?? "calm"] ?? "calm";
 const opening = cues.length && emotionOf(cues[0].text) !== "calm" ? emotionOf(cues[0].text) : feeling;
 if (intro > 0) beats.push({ ...base, start: 0, end: intro, shot: "establishing", subject: 0, acts: rest("walk", opening === "calm" ? "happy" : opening) });
 let subject = 0, count = 0;
 const missing = new Set<number>();
 // a scene that opens on one person keeps the others back until the story brings them in
 const opener = cues[0] && !cast.includes(cues[0].speaker) && !TOGETHER.test(cues[0].text) ? cast.filter(n => named(n, cues[0].text)) : [];
 const waiting = new Set<number>(opener.length ? cast.flatMap((n, k) => opener.includes(n) ? [] : [k]) : []);
 const away = (k: number) => missing.has(k) || waiting.has(k);
 for (const k of waiting) for (const b of beats) b.acts = b.acts.map((a, n) => n === k ? { ...a, hidden: true } : a);
 if (waiting.size && beats[0]) beats[0].subject = cast.indexOf(opener[0]);
 cues.forEach((cue, i) => {
  const speaker = cast.indexOf(cue.speaker), spoken = speaker >= 0;
  subject = spoken ? speaker : subjectOf(cue.text, cast, subject);
  cast.forEach((n, k) => { if (k === speaker || named(n, cue.text)) { waiting.delete(k); if (BACK.test(cue.text)) missing.delete(k); } });
  // "Mia was gone": Mia leaves the picture and we see whoever is left react; she is back when she speaks or acts
  if (!spoken && cast.length - missing.size > 1 && GONE.test(cue.text) && named(cast[subject], cue.text)) {
   missing.add(subject); subject = cast.findIndex((_, k) => !missing.has(k));
  } else if (spoken || named(cast[subject], cue.text)) missing.delete(subject);
  if (away(subject)) subject = Math.max(0, cast.findIndex((_, k) => !away(k)));
  let emotion = emotionOf(cue.text);
  if (emotion === "calm" && !spoken) emotion = LINGERS[feeling] ?? "calm";
  feeling = emotion;
  const act: Act = { action: actionOf(cue.text, spoken), emotion };
  const others = supporting(act), alone = !spoken && MOVING.has(act.action) && !TOGETHER.test(cue.text);
  const acts = cast.map((n, k): Act => k === subject ? act : away(k) || (alone && !named(n, cue.text)) ? { ...others, hidden: true } : others);
  const next = i + 1 < cues.length ? cues[i + 1].start : cue.end + 0.3;
  const cuts = cutsOnWords(cue, maxShot);
  const edges = [i === 0 ? cue.start : beats.at(-1)!.end - intro, ...cuts, next];
  for (let k = 0; k + 1 < edges.length; k++) {
   const people = acts.filter(a => !a.hidden).length;
   const f = people > 1 && act.action === "hug" ? { shot: "two_shot" as const, angle: "eye" as const } : frame(act, k, count, people);
   beats.push({ start: intro + edges[k], end: intro + edges[k + 1], ...f, subject, speaker: spoken ? speaker : null,
    speech: [intro + cue.start, intro + cue.end], text: cue.text, side: (count + k) % 2 ? -1 : 1, acts });
  }
  count += edges.length - 1;
 });
 const end = beats.at(-1)?.end ?? 0, mood = LINGERS[feeling] ?? feeling;
 beats.push({ ...base, start: end, end: end + outro, shot: "wide", subject, acts: rest("idle", mood).map((a, k) => away(k) ? { ...a, hidden: true } : a) });
 return beats.map(b => ({ ...b, start: +b.start.toFixed(3), end: +b.end.toFixed(3), speech: b.speech && [+b.speech[0].toFixed(3), +b.speech[1].toFixed(3)] }));
}

// ---- narration
const INTRODUCES = /^\s*[A-Z][\w' ]{0,40}?\s*(,|\bis\b|\bwas\b)\s*(an?|the)\s.*\b(man|woman|boy|girl|guy|lady|teen|teenager|kid|child|person|student|teacher|adult)\b/;
const INSTRUCTION = /^\s*(make|create|generate|animate|write|give me|i want|please|narrat(e|or|ion)\b|voice ?over\b|style\b|title\b)/i;
/** "said Mia", "he whispered softly": says who spoke, which the picture and the voice already show. */
const SPEECH_TAG = /^\s*((said|says|asked|asks|replied|replies|shouted|shouts|yelled|yells|whispered|whispers|answered|cried|added)\s+[\w' ]{1,24}|[\w']{1,20}\s+(said|says|asked|asks|replied|replies|shouted|shouts|yelled|yells|whispered|whispers|answered|added)(\s+\w+)?)[.,:!?]*\s*$/i;
/** Sentences worth reading aloud: the story itself, not character sheets or requests to the app. */
export function isNarration(sentence: string) {
 const s = sentence.trim();
 return s.split(/\s+/).length >= 2 && !/["“”]/.test(s) && !INTRODUCES.test(s) && !SPEECH_TAG.test(s) && !INSTRUCTION.test(s);
}

/** Whether a voice-over tells the story: always without quoted dialogue or when asked for, never when declined,
 * and otherwise when there is a story around the dialogue rather than a stage direction or two. */
export function wantsNarration(prompt: string) {
 if (/\b(no|without( an?)?) (narrat(or|ion)|voice ?-?over)\b/i.test(prompt)) return false;
 if (/\b(narrat(e|ed|or|ion)|voice ?-?over|tell the story)\b/i.test(prompt) || !/["“”]/.test(prompt)) return true;
 const quotes = prompt.match(/["“][^"“”]+["”]/g) ?? [];
 const told = prompt.replace(/["“][^"“”]+["”]/g, m => /[.!?]["”]$/.test(m) ? '"".' : '""').split(/(?<=[.!?])\s+/).filter(isNarration);
 return told.length >= 3 && told.length >= quotes.length;
}
