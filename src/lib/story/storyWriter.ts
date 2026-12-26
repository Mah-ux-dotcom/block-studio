/**
 * From one sentence to a story: the instructions for a local Ollama model, and the check of what it sends back.
 * Pure; the call itself is in api/story/write.
 */
import { splitStory } from "./storyPlan";

export const GENRES = { adventure: "Adventure", scary: "Scary", funny: "Funny", sad: "Sad, then hopeful", mystery: "Mystery", fantasy: "Gods and magic" } as const;
export const LENGTHS = { short: { label: "Short, about 40 seconds", lines: 12 }, medium: { label: "Medium, about a minute", lines: 18 }, long: { label: "Long, about 2 minutes", lines: 34 } } as const;
/** The shape of the story. */
export const SHAPES = { town: "In this town… (a secret rule, then a twist)", free: "Any way that fits" } as const;
export type Shape = keyof typeof SHAPES;
const SHAPE = `
Build the story in this order:
1. The first line starts with "In this town," and gives one strange rule that everybody there lives with.
2. Two or three very short lines that say how the rule works.
3. Two quick examples of strangers it happened to, one or two lines each. Use "a boy", "a woman", "a shopkeeper" or "an old man".
4. "I'm" with the storyteller's first name and age, and one person they love.
5. Three small odd things about their normal days. They look unimportant.
6. Something goes wrong because of the rule. It is the most exciting part.
7. The twist: the rule was about the storyteller or the person they love all along.
8. Go back to the three odd things, one short line each, and show what they really meant.
9. One last short line that makes the first line mean something new.`;
export type Genre = keyof typeof GENRES; export type Length = keyof typeof LENGTHS;
export interface Written { title: string; hooks: string[]; lines: string[] }

export const WRITER = `You write short narrated story videos for children and teenagers, acted by blocky toy characters.
Rules:
- One narrator tells it in simple spoken English, past tense. Short sentences, 4 to 16 words. One action in each sentence.
- The first line makes people stay: something strange, a secret, a danger or a question. No greeting, no "once upon a time".
- Give the main characters first names. Say where they are, for example at school, in the park, in the woods, in the kitchen, in the temple.
- The pictures can only show people, gods and angels with wings, zombies and one puppy, in ordinary places, a temple, heaven, a bakery or ruins. So no dragons, mermaids, other animals, cars, boats or battles.
- Something goes wrong early. It gets worse. Near the end there is a surprise that makes sense. The last line is short and stays in your head.
- Keep it suitable for a 10 year old: no gore, no romance, no swearing. No real people, brands or characters from films, games or shows.
- Do not write camera notes, headings, numbers or emoji.
Answer with JSON only: {"title": "2 to 6 words", "hooks": ["three other full sentences that could open this story, each 6 to 14 words, like: My shadow came home before I did."], "lines": ["every sentence of the story, one per item"]}`;

export function writerPrompt(idea: string, genre: Genre, length: Length, cast: string[], shape: Shape = "free") {
 const n = LENGTHS[length].lines;
 return `Idea: ${idea}\nKind of story: ${GENRES[genre]}\nLength: ${n} lines, never fewer than ${Math.round(n * 0.8)}.` + (cast.length ? `\nThe main characters are, with exactly these names: ${cast.join("; ")}.` : "") + (shape === "town" ? SHAPE : "");
}

const tidy = (v: unknown) => String(v ?? "").replace(/[\p{Extended_Pictographic}*_#]/gu, "").replace(/^\s*(?:\d+[.)]|-|line \d+:|narrator:)\s*/i, "").replace(/\s+/g, " ").trim();
/** Read the model's answer. Small models wrap or bend the JSON, so take what is usable and say so if nothing is. */
export function readWritten(raw: string, length: Length): Written {
 let o: Record<string, unknown> = {};
 try { o = JSON.parse(raw.slice(raw.indexOf("{"), raw.lastIndexOf("}") + 1)); } catch { throw new Error("The AI's answer could not be read. Press the button again."); }
 const list = (v: unknown): string[] => (Array.isArray(v) ? v : typeof v === "string" ? v.split(/\n+/) : []).map(x => tidy(x && typeof x === "object" ? Object.values(x).find(y => typeof y === "string") : x)).filter(x => /\p{L}/u.test(x));
 const seen = new Set<string>();
 const lines = list(o.lines ?? o.story).flatMap(x => splitStory(x)).map(x => x.trim()).filter(x => { const k = x.toLowerCase(); if (!x || seen.has(k)) return false; seen.add(k); return true; }).slice(0, LENGTHS[length].lines + 10);
 if (lines.length < 5) throw new Error("The AI wrote too little. Press the button again, or give it a longer idea.");
 const hooks = [...new Set([lines[0], ...list(o.hooks)])].filter((x, i) => !i || (x.length <= 160 && x.split(" ").length >= 4)).slice(0, 4);
 return { title: tidy(o.title).replace(/^"|"$/g, "").slice(0, 60) || lines[0].split(" ").slice(0, 5).join(" "), hooks, lines };
}

/** What the writer should know about a saved character. */
export const describe = (c: { name: string; age: string; wings?: number; halo?: boolean; cruel?: boolean }) => c.name + (c.cruel ? ", a cruel god" : (c.wings ?? 0) >= 6 ? ", a good god" : c.wings || c.halo ? ", an angel" : c.age === "kid" ? ", a child" : c.age === "teen" ? ", a teenager" : ", a grown-up");

/** Use another first line; the old one goes. */
export function withHook(text: string, hook: string, hooks: string[]) {
 const rows = text.split("\n"); const first = rows[0]?.trim() ?? "";
 return hooks.includes(first) ? [hook, ...rows.slice(1)].join("\n") : [hook, ...rows].join("\n");
}
