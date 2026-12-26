/** Title, caption and hashtags for posting a finished story video. Worked out from its words; pure. */
import type { Story } from "./storyPlan";

const TOPICS: [RegExp, string[]][] = [
 [/\bzombies?|undead|horde\b/i, ["zombie", "zombiestory"]], [/\b(gods?|goddess|angels?|heaven|halo|temple)\b/i, ["fantasy", "mythology"]],
 [/\b(ghost|monster|haunted|scared|scream|creepy|dark)\b/i, ["scarystory", "horror"]], [/\b(school|teacher|class|homework|bully)\b/i, ["school", "schoolstory"]],
 [/\b(dog|puppy|cat|kitten|pet)\b/i, ["dog", "pets"]], [/\b(mom|mum|dad|brother|sister|grandma|grandpa|family)\b/i, ["family"]], [/\b(friends?)\b/i, ["friendship"]],
 [/\b(cried|tears|died|alone|goodbye|missed)\b/i, ["sadstory", "emotional"]], [/\b(secret|mystery|strange|missing|clue)\b/i, ["mystery"]], [/\b(laugh|funny|joke)/i, ["funny"]],
];
export interface Post { title: string; caption: string; hashtags: string[] }
export function postKit(story: Pick<Story, "lines">, title = ""): Post {
 const all = story.lines.map(l => l.text).join(" "); const first = story.lines[0]?.text ?? "";
 const name = title.trim() || first.replace(/[^\p{L}\p{N}' ]/gu, "").split(" ").slice(0, 6).join(" ");
 const topics = TOPICS.map(([re, tags]) => ({ tags, n: (all.match(new RegExp(re.source, "gi")) || []).length })).filter(x => x.n).sort((a, b) => b.n - a.n).slice(0, 2).flatMap(x => x.tags);
 // the ending is not given away: the caption is the first line and a question
 const ask = /\b(gods?|goddess|angels?|halo)\b/i.test(all) ? "What would you be the god of?" : /\b(zombie|monster|ghost|scared|horde)/i.test(all) ? "Would you have made it out?" : /\b(secret|mystery|strange|missing)\b/i.test(all) ? "Did you see the ending coming?" : "What would you have done?";
 return { title: name, caption: (first.length > 110 ? first.slice(0, first.lastIndexOf(" ", 107)) + "…" : first) + " " + ask, hashtags: [...new Set(["roblox", "robloxstory", "robloxanimation", ...topics, "storytime"])].slice(0, 9) };
}
export const postText = (p: Post) => p.caption + "\n\n" + p.hashtags.map(h => "#" + h).join(" ");
/** The most striking line for the cover: a strong feeling with somebody in it, not from the last quarter. */
export function coverLine(story: Pick<Story, "lines">) {
 const end = Math.max(1, Math.ceil(story.lines.length * 0.75)); let best = 0, top = -1;
 story.lines.slice(0, end).forEach((l, i) => { const v = (l.who.length ? 3 : 0) + (({ shock: 3, angry: 3, cry: 2, zombie: 3, grin: 1, laugh: 1 } as Record<string, number>)[l.mood] ?? 0) + (l.fx?.length || l.glow ? 2 : 0); if (v > top) { top = v; best = i; } });
 return best;
}
