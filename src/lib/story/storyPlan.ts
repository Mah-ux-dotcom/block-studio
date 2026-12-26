/**
 * Turns a written story into a storyboard for the story-video renderer (blender/story_video.py).
 * Pure and client-safe: the Story video page runs it as you type, and every choice can be changed there.
 * It works from words, not understanding, so the result is a first draft for the user to correct.
 */
export const PLACES = { skyview: "Whole town from above", town: "Street", home: "In front of the house", woods: "Woods", bedroom: "Bedroom", living_room: "Living room", kitchen: "Kitchen", classroom: "Classroom", hallway: "School hallway", park: "Park", shop: "Shop", cafe: "Café", office: "Office", rooftop: "Rooftop", tower: "Bell tower", belfry: "Inside the bell tower", wall: "Town wall and the horde", portraits: "Principal's office", lab: "Laboratory", ward: "Hospital ward", radio: "Radio station", temple: "Golden temple", heavens: "Heaven", bakery: "Bakery", cellar: "Cellar", ashes: "Burnt ruins" } as const;
export const TIMES = { day: "Day", sunset: "Sunset", night: "Night", storm: "Storm", snow: "Snow", fog: "Fog", eerie: "Eerie green night", red: "Red sky", ash: "Falling ash" } as const;
export const ACTIONS = { place: "Show the place", stand: "Stand", talk: "Talk", walk: "Walk", run: "Run", wave: "Wave", cheer: "Cheer", laugh: "Laugh", sad: "Look down, sad", cry: "Cry", scared: "Scared", angry: "Angry", point: "Point", look_up: "Look up", hug: "Hug", sleep: "Sleep", jump: "Jump", kneel: "Kneel", hold: "Hold something", zombie: "Zombie walk", ring: "Ring the bell", cut: "Cut the rope", eat: "Eat what they hold", give: "Hand it over", push: "Push it away", sit: "Sit at a desk", tie: "Straighten the tie", fall: "Fall from the sky", throw: "Throw", catch: "Catch" } as const;
export const MOODS = { smile: "Smile", grin: "Big smile", look: "Calm", laugh: "Laughing", sleep: "Asleep", peace: "Peaceful", sad: "Sad", worried: "Worried", cry: "Crying", shock: "Shocked", angry: "Angry", zombie: "Zombie" } as const;
export const PROPS = { ball: "Ball", gift: "Gift", letter: "Letter", phone: "Phone", book: "Book", cake: "Cake", key: "Key", photo: "Photo", spoon: "Spoon", scissors: "Scissors", jaw: "Zombie jaw", fingers: "Zombie fingers", test0: "Test: 0", testF: "Test: F", testFF: "Two tests: F", test91: "Test: 91", test100: "Test: 100", note: "Note: Ask her for help", contract: "Contract", lunchbox: "Lunchbox", syringe: "Needle", cup: "Cup of water", vials: "Tray of medicine", sample: "Blood sample", walkie: "Radio", chair: "Chair", board: "Blackboard", raincloud: "Small rain cloud", light: "Ball of light", halo: "Halo", apron: "Apron", bread: "Bread", plate: "Plate", hammer: "Hammer", wrench: "Wrench", saw: "Saw", shovel: "Shovel", axe: "Axe", torch: "Flashlight", lantern: "Lantern", magnifier: "Magnifying glass", camera: "Camera", umbrella: "Umbrella", alarm: "Alarm clock", handbell: "Hand bell", pencil: "Pencil", broom: "Broom", guitar: "Guitar" } as const;
export const HAIR = { short: "Short", curly: "Curly", spiky: "Spiky", long: "Long", ponytail: "Ponytail", bob: "Bob", bun: "Buns", afro: "Afro", buzz: "Buzz cut", bald: "Bald" } as const;
export const AGES = { kid: "Kid", teen: "Teen", adult: "Adult", giant: "Giant" } as const;
export const EXTRAS = { none: "Nothing", cap: "Cap", bow: "Bow", headphones: "Headphones", officer: "Police cap", moustache: "Moustache", glasses: "Glasses", beard: "Beard", goggles: "Goggles", helmet: "Army helmet", hardhat: "Builder's helmet", beanie: "Woolly hat", hat: "Hat", strawhat: "Straw hat", clown: "Red nose", sun: "Sun crown" } as const;
/** Details on the shirt; the shirt and trouser colours stay as chosen. */
export const OUTFITS = { plain: "Plain", stripes: "Stripes", hoodie: "Hoodie", jacket: "Open jacket", overalls: "Overalls", number: "Sports shirt", star: "Star shirt", shirt: "Shirt with collar", vest: "Vest and tie" } as const;
/** Wings show the rank of an angel or god; every rank has its own kind of wing, and as many wings as its number. */
export const WINGS = { 0: "No wings", 1: "Rank 1: cloud", 2: "Rank 2: butterfly", 3: "Rank 3: moons", 4: "Rank 4: ice", 5: "Rank 5: swords", 6: "Rank 6: feathers (cruel: dragon)" } as const;
/** Effects for a scene. `in`: only works at that place; `people`: needs somebody in the picture. */
export const EFFECTS: Record<string, { label: string; in?: string; people?: boolean }> = {
 embers: { label: "Flying embers" }, fire: { label: "Fire" }, few: { label: "A few floating lights" }, burst: { label: "Burst of light" }, halos: { label: "Hundreds of halos behind them", people: true },
 sunball: { label: "Throws a ball of sun", people: true }, caught: { label: "Catches the ball of sun", people: true }, crack: { label: "Gold cracks off", people: true }, dim: { label: "Halo goes out", people: true },
 souls: { label: "Lights leave the crowd", in: "temple" }, return: { label: "Lights come back to the crowd", in: "temple" }, three: { label: "Three halos in the window", in: "bakery" },
};
/** The effects that can be shown in this scene. */
export const effectsFor = (l: { place: string; who: unknown[] }) => Object.keys(EFFECTS).filter(k => (!EFFECTS[k].in || EFFECTS[k].in === l.place) && (!EFFECTS[k].people || l.who.length > 0));
/** How long a picture stays before the next one. */
export const PACES = { fast: "Fast cuts, like the popular videos", calm: "Calm, longer pictures" } as const;
export const FRAMINGS = ["close", "medium", "wide", "low", "side", "feet", "item"] as const;
/** "Leo:zombie" in `who` is Leo, turned. */
export const VARIANTS = ["zombie", "muddy", "headphones", "suit", "grey", "bitten", "hat", "bare", "god", "apron"] as const;
export const baseName = (n: string) => { const k = n.lastIndexOf(":"); return k > 0 && (VARIANTS as readonly string[]).includes(n.slice(k + 1)) ? n.slice(0, k) : n; };

export type Place = keyof typeof PLACES; export type Time = keyof typeof TIMES; export type Action = keyof typeof ACTIONS;
export type Mood = keyof typeof MOODS; export type Prop = keyof typeof PROPS;
export interface StoryCharacter { name: string; age: keyof typeof AGES; skin: string; hair: keyof typeof HAIR; hairColour: string; top: string; bottom: string; extra: keyof typeof EXTRAS; outfit?: keyof typeof OUTFITS; sleeves?: "short"; /** wears a tie; is the framed picture in the principal's office */ tie?: boolean; portrait?: boolean;
 /** gods and angels */
 halo?: boolean; wings?: number; cruel?: boolean; cape?: string; eyes?: string }
export interface StoryPet { name: string; fur: string; collar: string }
export interface StoryLine { text: string; who: string[]; pet: boolean; place: Place; time: Time; action: Action; mood: Mood; prop: Prop | null; glow: boolean; memory: boolean;
 /** optional extras, used by hand-made storyboards */
 behind?: string[]; /** the people around; nothing: passers-by, where people would be */ crowd?: boolean | "people" | "kneel" | "rise" | "notice" | "none"; fx?: string[]; /** the storyteller, in the front of a picture of a place */ host?: string; /** whose mouth moves, or "none" */ say?: string; drive?: boolean; drop?: boolean; framing?: typeof FRAMINGS[number]; view?: number; sound?: string; pause?: number }
export interface Story { cast: StoryCharacter[]; pet: StoryPet | null; lines: StoryLine[]; /** the character who tells the story */ narrator?: string; pace?: keyof typeof PACES }

export const MAX_LINES = 80, MAX_CAST = 12, MAX_LINE = 220;

// ---------------------------------------------------------------- text
/** One line per sentence; very long sentences are cut at a comma so the picture keeps changing. */
export function splitStory(text: string): string[] {
 const out: string[] = [];
 for (const row of text.replace(/[“”]/g, '"').replace(/[‘’]/g, "'").split(/\r?\n/)) {
  const sentences = row.replace(/\s+/g, " ").trim().replace(/\b(Mr|Mrs|Ms|Dr|St)\./g, "$1").match(/[^.!?…]+(?:[.!?…]+["')]*|$)/g) || [];
  for (const s of sentences.map(x => x.trim()).filter(x => /[\p{L}\p{N}]/u.test(x))) {
   let rest = s;
   while (rest.length > 130) {
    const cut = rest.slice(40, 130).lastIndexOf(", ");
    const at = cut >= 0 ? 40 + cut + 1 : rest.slice(0, 130).lastIndexOf(" ");
    if (at <= 0) break;
    out.push(rest.slice(0, at).trim()); rest = rest.slice(at).trim();
   }
   out.push(rest.slice(0, MAX_LINE));
  }
 }
 return out;
}

// ---------------------------------------------------------------- characters
const ROLES: Record<string, { name: string; age: StoryCharacter["age"]; hair: StoryCharacter["hair"] }> = {
 mom: { name: "Mom", age: "adult", hair: "long" }, mum: { name: "Mom", age: "adult", hair: "long" }, mother: { name: "Mom", age: "adult", hair: "long" }, mama: { name: "Mom", age: "adult", hair: "long" },
 dad: { name: "Dad", age: "adult", hair: "short" }, father: { name: "Dad", age: "adult", hair: "short" }, papa: { name: "Dad", age: "adult", hair: "short" },
 brother: { name: "Brother", age: "kid", hair: "curly" }, sister: { name: "Sister", age: "kid", hair: "long" },
 grandma: { name: "Grandma", age: "adult", hair: "bun" }, grandmother: { name: "Grandma", age: "adult", hair: "bun" }, grandpa: { name: "Grandpa", age: "adult", hair: "short" }, grandfather: { name: "Grandpa", age: "adult", hair: "short" },
 friend: { name: "Friend", age: "kid", hair: "curly" }, teacher: { name: "Teacher", age: "adult", hair: "long" }, bully: { name: "Bully", age: "teen", hair: "short" }, neighbor: { name: "Neighbor", age: "adult", hair: "short" }, neighbour: { name: "Neighbor", age: "adult", hair: "short" },
 stranger: { name: "Stranger", age: "adult", hair: "short" }, doctor: { name: "Doctor", age: "adult", hair: "long" },
};
const FAMILY = new Set(["Mom", "Dad", "Brother", "Sister", "Grandma", "Grandpa"]);
const NOT_NAMES = new Set(("I A An The And But Or So Then When While Where What Why Who How If Because Until After Before Now Once One Every Everyone Everybody Nobody Somebody Someone Something Nothing Everything Never Always Maybe Just Only Even Still That This These Those There Here He She It We They You His Her Its Our Their My Your In On At To From For With Without Of By As Not No Yes Oh Okay Please Thank Thanks Sorry Hello Hi Hey Wait Stop Go Come Look Let Don't Can't Won't Didn't Suddenly Finally Later Today Tomorrow Yesterday Tonight Morning Night Day Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March April May June July August September October November December Christmas Easter Halloween Roblox God Mr Mrs Ms Dr School Street Town City Park House Home America English All Some Many Most Two Three Four Five Six Seven Eight Nine Ten Nine Next Last First Kids Children People Inside Outside Down Up Out Far Away Straight Instead Slowly Quickly Years Weeks Days Hours Mom Mum Dad Mama Papa Mother Father Grandma Grandpa Grandmother Grandfather Brother Sister Teacher Doctor").split(" "));
const PET_WORD = /\b(dog|puppy|pup|cat|kitten|kitty)\b/i;
const SKINS = ["#f7cfa8", "#8d5a3a", "#e3b088", "#5f3c28", "#ffd9bd", "#b97f56"], TOPS = ["#2a9d5c", "#8e4fd0", "#e0492f", "#2f6fdb", "#e8b71a", "#e86aa6", "#1fa3a3", "#f0801f"];
const BOTTOMS = ["#35507a", "#efe6d8", "#3a3d47", "#5b4a86", "#6b4a32"], HAIRS = ["#4d2a14", "#15101a", "#8a4a20", "#d9a441", "#241813", "#a33b1e"];

const escapeRe = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
export function newCharacter(name: string, i: number, base: Partial<StoryCharacter> = {}): StoryCharacter {
 return { name, age: "kid", skin: SKINS[i % SKINS.length], hair: (["curly", "ponytail", "short", "long", "spiky", "bob"] as const)[i % 6], hairColour: HAIRS[i % HAIRS.length], top: TOPS[i % TOPS.length], bottom: BOTTOMS[i % BOTTOMS.length], extra: "none", outfit: (["hoodie", "stripes", "jacket", "star", "overalls", "shirt", "number", "vest", "plain"] as const)[i % 9], ...base };
}

/** "In this town, ...": stories that open with a rule everybody lives by. The lines before the storyteller comes in show strangers. */
const RULE = /^\W*in (?:this|our|my) (?:\w+ )?(?:town|city|village|world|place|neighbou?rhood|kingdom)\b/i;
const TELLER_IN = /^\W*(?:I'm|I am|My name|I was|I (?:have|had|live|lived)|My )/;
export function openingLines(lines: string[]): number { if (!RULE.test(lines[0] ?? "")) return 0; const k = lines.findIndex((l, i) => i > 0 && TELLER_IN.test(l)); return Math.min(k < 0 ? 4 : k, 14); }
const STRANGERS = ["Townsperson 1", "Townsperson 2", "Townsperson 3"];
const EXTRA_PEOPLE: [RegExp, string, Partial<StoryCharacter>][] = [[/\bold man\b/i, "Old man", { age: "adult", hair: "bald", extra: "moustache" }], [/\bold (?:woman|lady)\b/i, "Old woman", { age: "adult", hair: "bun", hairColour: "#d8d8dc" }], [/\bboy\b/i, "Boy", { hair: "spiky" }], [/\bgirl\b/i, "Girl", { hair: "ponytail" }], [/\b(?:shopkeeper|baker)\b/i, "Shopkeeper", { age: "adult", hair: "short", extra: "moustache" }], [/\bman\b/i, "Man", { age: "adult", hair: "short" }], [/\b(?:woman|lady)\b/i, "Woman", { age: "adult", hair: "bob" }], [/\bworker\b/i, "Worker", { age: "adult", hair: "buzz", extra: "helmet" }]];

/** The storyteller's own name: "My name is Theo", "I'm Theo, and I'm ten". */
export const tellerName = (text: string) => {
 const said = text.replace(/[‘’]/g, "'").replace(/[“”]/g, '"').replace(/"[^"]*"/g, " ");
 const n = /\b[Mm]y name(?:'s| is| was) ([A-Z][a-z]{1,14})\b/.exec(said)?.[1] ?? /\bI(?:'m| am) ([A-Z][a-z]{1,14})(?=[.,!]| and\b)/.exec(said)?.[1];
 return n && !NOT_NAMES.has(n) ? n : null;
};

export function findCast(text: string): { cast: StoryCharacter[]; pet: StoryPet | null } {
 const found: { name: string; at: number; base: Partial<StoryCharacter> }[] = [];
 const add = (name: string, at: number, base: Partial<StoryCharacter> = {}) => { const f = found.find(x => x.name === name); if (f) f.at = Math.min(f.at, at); else found.push({ name, at, base }); };
 // the pet first, so its name is not taken for a person
 let pet: StoryPet | null = null; const named = new Map<string, string>();
 const pm = PET_WORD.exec(text);
 if (pm) {
  const near = /\b(?:dog|puppy|pup|cat|kitten|kitty)\b,?\s+(?:is\s+|was\s+)?(?:named\s+|called\s+)?([A-Z][a-z]+)/.exec(text) || /\b([A-Z][a-z]+),?\s+(?:(?:is|was)\s+)?(?:my|his|her|their|our|the|a)\s+(?:\w+\s+)?(?:dog|puppy|pup|cat|kitten|kitty)\b/.exec(text);
  pet = { name: near && !NOT_NAMES.has(near[1]) ? near[1] : pm[1][0].toUpperCase() + pm[1].slice(1).toLowerCase(), fur: "#edb266", collar: "#2673f2" };
 }
 const spoken = text.replace(/"[^"]*"/g, m => " ".repeat(m.length)); // "I" inside a quote is somebody else
 const me = /\b(?:I|I'm|I'd|I've|I'll)\b/.exec(spoken); const self = tellerName(text); if (me) add(self ?? "Me", me.index);
 for (const m of text.matchAll(/\b([A-Z][a-z]{1,14})\b/g)) {
  const w = m[1]; if (NOT_NAMES.has(w) || w === pet?.name) continue;
  const before = text.slice(0, m.index).trimEnd(); const starts = !before || /[.!?:"\n]$/.test(before) || /\n\s*$/.test(text.slice(0, m.index));
  // a capital at the start of a sentence proves nothing unless the word acts like a person or is capital elsewhere too
  const acts = new RegExp("\\b" + w + "(?:'s\\b|,|\\s+(?:was|is|had|has|said|asked|ran|walked|went|got|chased|found|loved|lived|looked|saw|never|always|just|and|didn't|couldn't|wanted|took|held|smiled|cried|told|knew|felt|sat|stood|woke|heard|opened|gave|whispered|shouted|followed)\\b)").test(text);
  const inside = new RegExp("[a-z,;]\\s+" + w + "\\b").test(text);
  const place = new RegExp("\\b(?:in|at|near)\\s+" + w + "\\b").test(text) || new RegExp("\\b" + w + "\\s+(?:Street|Road|Avenue|City|Town|School|Park|Lake|Island)\\b").test(text);
  if (starts && !new RegExp("\\b" + w + "\\b").test(text.replace(/"[^"]*"/g, " "))) continue; // "Stop, or else!": only ever said out loud, at the start
  if ((starts ? acts || inside : true) && !place) add(w, m.index!);
 }
 for (const m of text.matchAll(/\b(?:([Mm]y|[Hh]is|[Hh]er|[Tt]heir|[Oo]ur|[Tt]he|[Aa]n?)\s+)?(?:(?:little|big|older|younger|best|twin|baby|old|new|strange)\s+)*([A-Za-z][a-z]+)(?:,?\s+([A-Z][a-z]+)\b)?/g)) {
  const word = m[2].toLowerCase(); if (!Object.prototype.hasOwnProperty.call(ROLES, word)) continue;
  const role = ROLES[word];
  if (/\b[A-Z][a-z]+ (?:is|was|became) $/.test(text.slice(0, m.index))) continue; // "Sam was my best friend" is still Sam
  const own = m[3] && found.some(f => f.name === m[3]) ? m[3] : null; // "my brother Sam": one person, called Sam
  if (own) { named.set(role.name, own); const f = found.find(x => x.name === own)!; f.base = { age: role.age, hair: role.hair, ...f.base }; f.at = Math.min(f.at, m.index!); }
  else if (!named.has(role.name)) add(role.name, m.index!, { age: role.age, hair: role.hair });
 }
 const drop = new Set(named.keys());
 const kept = found.filter(f => !drop.has(f.name)).sort((a, b) => a.at - b.at).slice(0, MAX_CAST);
 const cast = kept.map((f, i) => newCharacter(f.name, i, f.base));
 // a family shares its skin and hair colour: relatives, and the person they are related to
 const kin = (n: string) => FAMILY.has(n) || [...named].some(([role, own]) => own === n && FAMILY.has(role));
 const relatives = cast.filter(c => kin(c.name));
 if (relatives.length) {
  const m = /\b([Mm]y|[Oo]ur|[Hh]is|[Hh]er|[Tt]heir)\s+(?:\w+\s+)?(?:brother|sister|mom|mum|mother|mama|dad|father|papa|grandma|grandmother|grandpa|grandfather)\b/.exec(text);
  const related = m && /^(my|our)$/i.test(m[1]) ? cast.find(c => c.name === (self ?? "Me")) : cast.find(c => c.name !== (self ?? "Me") && !kin(c.name));
  const base = related || relatives[0];
  for (const c of relatives) { c.skin = base.skin; c.hairColour = base.hairColour; }
 }
 // strangers for the opening
 const rows = splitStory(text), opening = rows.slice(0, openingLines(rows));
 const more = (name: string, base: Partial<StoryCharacter>) => { if (cast.length < MAX_CAST && !cast.some(c => c.name === name)) cast.push(newCharacter(name, cast.length + 2, base)); };
 if (opening.length) {
  let said = opening.join("\n"); for (const [re, name, base] of EXTRA_PEOPLE) if (re.test(said)) { more(name, base); said = said.replace(new RegExp(re.source, "gi"), " "); }
  // other people in every story, but always the same ones for the same story
  let luck = 7; for (const ch of text) luck = (luck * 31 + ch.charCodeAt(0)) >>> 0;
  const deal = <T,>(cards: readonly T[]) => { luck = (Math.imul(luck, 1664525) + 1013904223) >>> 0; return cards[(luck >>> 8) % cards.length]; };
  STRANGERS.forEach((n, i) => {
   const [hairs, extras] = ([[["bob", "long", "ponytail", "bun"], ["none", "strawhat", "glasses", "bow"]], [["curly", "spiky", "short", "afro"], ["cap", "headphones", "beanie", "none"]], [["buzz", "short", "bald", "afro"], ["beard", "hat", "moustache", "glasses"]]] as const)[i];
   more(n, { age: i === 1 ? "kid" : "adult", hair: deal<StoryCharacter["hair"]>(hairs), extra: deal<StoryCharacter["extra"]>(extras), skin: deal(SKINS), hairColour: deal(HAIRS), top: TOPS[(luck + i * 3) % TOPS.length], bottom: deal(BOTTOMS), outfit: deal(Object.keys(OUTFITS) as (keyof typeof OUTFITS)[]) });
  });
 }
 return { cast, pet };
}

// ---------------------------------------------------------------- reading a line
const first = <T,>(rules: [RegExp, T][], s: string): T | null => { for (const [re, v] of rules) if (re.test(s)) return v; return null; };
const PLACE_RULES: [RegExp, Place][] = [
 [/\b(heavens?|in the clouds)\b/i, "heavens"], [/\b(temple|shrine)\b/i, "temple"], [/\bbakery\b/i, "bakery"], [/\b(cellar|basement)\b/i, "cellar"], [/\b(ruins|burnt? down|only ash(?:es)?)\b/i, "ashes"],
 [/\b(rooftop|on the roof)\b/i, "rooftop"], [/\b(bell ?tower|clock ?tower|the tower)\b/i, "tower"], [/\b(bed|bedroom|asleep|fell asleep|pillow|under the covers|his room|her room|my room)\b/i, "bedroom"], [/\b(woods|forest|trees|jungle|camp(?:ing)?)\b/i, "woods"],
 [/\b(kitchen|breakfast|dinner|cook(?:ing|ed)?|fridge)\b/i, "kitchen"], [/\b(classroom|class|teacher|homework|lesson|exam)\b/i, "classroom"], [/\b(hallway|lockers?|school)\b/i, "hallway"],
 [/\b(living room|couch|sofa|tv|television)\b/i, "living_room"], [/\b(playground|park|bench|picnic)\b/i, "park"], [/\b(store|shop|shopkeeper|supermarket|mall)\b/i, "shop"], [/\b(caf[eé]|coffee|restaurant|diner)\b/i, "cafe"], [/\b(office|hospital|police station)\b/i, "office"],
 [/\b((?:front |the )door|doorstep|porch|front yard|knock(?:ed|s)?|came home|got home|way home|went home|all the way home|the house|our house|my house|his house|her house|doorbell)\b/i, "home"], [/\b(street|road|town|sidewalk|city|outside|neighbou?rhood|truck|bus|streetlights?)\b/i, "town"],
];
const TIME_RULES: [RegExp, Time][] = [
 [/\b(sky (?:turned|went|was|is) red|red sky)\b/i, "red"], [/\b(storm(?:s|y)?|thunder|lightning|rain(?:s|ed|ing|y)?|pouring)\b/i, "storm"], [/\b(snow(?:s|ed|ing|y)?|blizzard|christmas)\b/i, "snow"], [/\b(fog|foggy|mist|misty)\b/i, "fog"],
 [/\b(morning|next day|noon|afternoon|sunny|sunshine|sun (?:was|is) shining|daylight|after school)\b/i, "day"], [/\b(sunset|evening|sun went down|dusk)\b/i, "sunset"], [/\b(night|nights|midnight|tonight|moon|stars|asleep|went dark|in the dark|bedtime)\b/i, "night"],
];
const ACTION_RULES: [RegExp, Action, Mood | null][] = [
 [/\b(sleep|sleeping|asleep|slept|dream(?:s|ed|ing|t)?)\b/i, "sleep", "sleep"], [/\b(hug(?:s|ged|ging)?|held (?:him|her|me|them) (?:tight|close)|in (?:his|her|my) arms)\b/i, "hug", null],
 [/\b(cry|cries|cried|crying|tears|sobb(?:ed|ing)|wept)\b/i, "cry", "cry"], [/\b(laugh(?:s|ed|ing)?|giggl(?:e|ed|ing)|made fun)\b/i, "laugh", "laugh"],
 [/\b(scream(?:s|ed|ing)?|scared|terrified|afraid|frightened|shaking|trembl(?:ed|ing)|froze)\b/i, "scared", "shock"], [/\b(angry|mad|furious|yell(?:s|ed|ing)?|hated?|argu(?:ed|ing)|fight(?:ing)?|fought|slammed)\b/i, "angry", "angry"],
 [/\b(ran|run|runs|running|chas(?:e|ed|ing)|rushed|raced|escap(?:e|ed))\b/i, "run", null], [/\b(cheer(?:s|ed|ing)?|won|celebrat(?:e|ed|ing)|hooray|party|danc(?:e|ed|ing))\b/i, "cheer", "grin"],
 [/\b(jump(?:s|ed|ing)?|leapt)\b/i, "jump", null], [/\bplay(?:s|ed|ing)?\b/i, "cheer", "grin"], [/\bwait(?:s|ed|ing)?\b/i, "stand", "worried"], [/\b(wav(?:e|ed|es|ing)|goodbye|said hello|said hi)\b/i, "wave", "smile"], [/\b(knelt|kneel(?:s|ed|ing)?|on (?:his|her|my) knees|pray(?:ed|ing)?|begged)\b/i, "kneel", null],
 [/\b(point(?:s|ed|ing)?)\b/i, "point", null], [/\b(looked up|looks up|in the sky|up at|stars)\b/i, "look_up", null],
 [/\b(sa(?:y|ys|id)|ask(?:s|ed)?|told|tells|whisper(?:s|ed)?|shout(?:s|ed)?|answered|replied|talk(?:s|ed|ing)?|called)\b/i, "talk", null], [/\b(walk(?:s|ed|ing)?|followed|went|came|wander(?:ed|ing)?|left)\b/i, "walk", null],
 [/\b(sad|alone|lonely|missed|miss|sorry|died|gone|lost|broke(?:n)?|hurt)\b/i, "sad", "sad"],
];
const MOOD_RULES: [RegExp, Mood][] = [
 [/\b(cried|crying|tears|sobb)/i, "cry"], [/\b(scared|terrified|scream|suddenly|shock(?:ed)?|couldn't believe|impossible|ghost|monster)\b/i, "shock"], [/\b(worried|lost|alone|nervous|help|please|couldn't find|danger|storm|dark)\b/i, "worried"],
 [/\b(sad|died|missed|miss|sorry|lonely|goodbye|broke(?:n)?|hurt|gone)\b/i, "sad"], [/\b(angry|mad|furious|hate)\b/i, "angry"], [/\b(laugh|funny|joke)/i, "laugh"], [/\b(won|best day|amazing|surprise|birthday|excited|yay|love[ds]?)\b/i, "grin"], [/\b(happy|smil(?:e|ed|ing)|friends?|home|safe|together|proud|thank)\b/i, "smile"],
];
const ZOMBIE = /\b(zombies?|undead|horde|groan(?:s|ed|ing)?|moan(?:s|ed|ing)?)\b/i;
const PROP_RULES: [RegExp, Prop][] = [[/\b(gift|present)\b/i, "gift"], [/\b(letter|note|envelope)\b/i, "letter"], [/\b(phone|text message)\b/i, "phone"], [/\b(book|diary|notebook)\b/i, "book"], [/\b(cake|cupcake)\b/i, "cake"], [/\bkeys?\b/i, "key"], [/\b(photo|photograph|picture)\b/i, "photo"], [/\bball\b/i, "ball"], [/\bhammer\b/i, "hammer"], [/\b(wrench|spanner)\b/i, "wrench"], [/\bhandsaw\b/i, "saw"], [/\b(shovel|spade)\b/i, "shovel"], [/\baxe?\b/i, "axe"], [/\b(flashlight|torch)\b/i, "torch"], [/\blantern\b/i, "lantern"], [/\bmagnifying glass\b/i, "magnifier"], [/\bcamera\b/i, "camera"], [/\bumbrella\b/i, "umbrella"], [/\balarm clock\b/i, "alarm"], [/\b(?:hand|little|small) ?bell\b/i, "handbell"], [/\bpencil\b/i, "pencil"], [/\bbroom\b/i, "broom"], [/\bguitar\b/i, "guitar"], [/\bscissors\b/i, "scissors"], [/\blunch ?box\b/i, "lunchbox"], [/\b(mug|cup)\b/i, "cup"]];
const GLOW = /\b(magic(?:al)?|glow(?:s|ed|ing)?|angel|ghost|shining|shone|miracle|golden light|wish(?:es)?)\b/i;
/** Passers-by always have their own lives and come by themselves (bystanders in story_logic.py). Only words that explain it change that:
 * people come together, people stop and look, or nobody is there. "Everybody knows" alone is no reason for a crowd. */
const ALL = "(?:every(?:one|body)|(?:the )?(?:whole|entire) (?:town|city|street|school|class)|(?:the )?(?:people|townspeople|neighbou?rs|students|kids|strangers))";
const NOT_THERE = /\b(alone|deserted|abandoned|empty (?:street|streets|town|road|hallway|corridor|park|classroom|school|shop|store|caf[eé]|office)|(?:street|streets|town|road|hallway|corridor|park|classroom|school|shop|store|caf[eé]|office) (?:was|were|is|are|looked) (?:completely |totally )?empty|(?:nobody|no one|no-one) (?:else )?(?:was|is) (?:there|around|outside|here|left)|every(?:one|body) (?:was|had|has|is) (?:gone|left|vanished|disappeared|asleep))\b/i;
const GATHER = new RegExp("\\b(?:crowds?\\b|gather(?:s|ed)?\\b|hundreds of people|" + ALL + " (?:\\w+ )?(?:came|comes?|cheer(?:s|ed)|clap(?:s|ped)|surround(?:s|ed)|celebrat(?:es|ed)|watch(?:es|ed)))", "i");
const NOTICE = new RegExp("\\b" + ALL + " (?:\\w+ )?(?:star(?:es?|ed)|look(?:s|ed)?|turn(?:s|ed)?|stop(?:s|ped)?|gasp(?:s|ed)?|laugh(?:s|ed)?|point(?:s|ed)?|hears?|heard|freez(?:es)?|froze|knows?|knew)\\b", "i");
export const PUBLIC: readonly Place[] = ["town", "home", "park", "tower", "hallway", "classroom", "cafe", "shop", "office", "bakery"];
/** Where a crowd has room to come together. */
export const SQUARES: readonly Place[] = ["town", "park", "tower"];
export const AROUND = { auto: "People go about their day", notice: "People stop and look", people: "A crowd gathers around", none: "Nobody else around" } as const;
/** What the words say about the people around, or null when they say nothing. */
export function around(text: string, place: Place): "people" | "notice" | "none" | null {
 if (!PUBLIC.includes(place)) return null;
 return NOT_THERE.test(text) ? "none" : GATHER.test(text) && SQUARES.includes(place) ? "people" : NOTICE.test(text) || GATHER.test(text) ? "notice" : null;
}
const MEMORY = /\b(years ago|used to|i remember|remembered when|when (?:i|he|she|we) (?:was|were) (?:little|young|a kid|kids))\b/i;

const RAN = "(?:ran|run|runs|chas(?:e|es|ed)|rush(?:es|ed)|rac(?:es|ed)|sprint(?:s|ed)|bolt(?:s|ed)|dash(?:es|ed))";
/** "The dog ran out, and Sam ran after him": two runners at two moments, so two pictures. */
export function splitChase(line: string): string[] {
 const m = new RegExp("^(.*\\b" + RAN + "\\b.*?,)\\s+((?:and|so|but|then)\\b.*\\b(?:" + RAN + " after|chas(?:e|es|ed)|followed)\\b.*)$", "i").exec(line);
 return m && !/"/.test(line) ? [m[1], m[2]] : [line];
}

/** The whole storyboard: who, where, when, doing what, for every sentence. */
export function planStory(text: string, known?: { cast: StoryCharacter[]; pet: StoryPet | null }): Story {
 const { cast, pet } = known || findCast(text);
 const self = tellerName(text); const isMe = (n: string) => n === "Me" || n === self;
 const roleOf = (name: string) => [...Object.entries(ROLES).filter(([, r]) => r.name === name).map(([w]) => w), ...(name === "Shopkeeper" ? ["baker"] : name === "Worker" ? ["worker"] : name === "Woman" ? ["lady"] : name === "Old woman" ? ["old lady"] : [])];
 // "my brother Sam": the word brother means Sam later on
 const alias = new Map<string, string>();
 for (const [w] of Object.entries(ROLES)) { const m = new RegExp("\\b" + w + ",?\\s+([A-Z][a-z]+)\\b").exec(text); if (m && cast.some(c => c.name === m[1])) alias.set(w, m[1]); }
 let place: Place = "town", time: Time = "day", last: string[] = [], lastPet = false;
 const rows = splitStory(text).flatMap(splitChase), opening = openingLines(rows), strangers = STRANGERS.filter(n => cast.some(c => c.name === n)); let turn = 0;
 /** Before the storyteller comes in: the whole town, then a different stranger in each picture. */
 const openingLine = (l: StoryLine, i: number): StoryLine => {
  if (i >= opening) return RULE.test(l.text) && !l.who.length && !l.pet ? { ...l, place: "skyview", action: "place" } : l;
  if (i === 0) return { ...l, place: "skyview", who: [], pet: false, action: "place", prop: null, behind: undefined };
  if (l.who.length || l.pet || (l.action === "place" && l.place !== "town") || !strangers.length) return l;
  const all = /\b(everyone|everybody|nobody|people|whole town|they|we)\b/i.test(l.text), k = turn++;
  return { ...l, who: all ? strangers : [strangers[k % strangers.length]], action: l.action === "place" ? (["walk", "look_up", "stand"] as const)[k % 3] : l.action };
 };
 const lines = rows.map((raw, i): StoryLine => {
  const script = /^([A-Z][\w ]{0,20}):\s*(.+)$/.exec(raw); // "Leo: Where are you?"
  const speaker = script && cast.find(c => c.name.toLowerCase() === script[1].trim().toLowerCase())?.name;
  const s = speaker ? script![2] : raw;
  place = first(PLACE_RULES, s) ?? place; time = first(TIME_RULES, s) ?? (i === 0 ? "day" : time);
  const named = cast.map(c => {
   if (c.name === speaker) return { n: c.name, at: -1 };
   const words = isMe(c.name) ? "I|I'm|I'd|I've|I'll|me|we|We|us" + (c.name === "Me" ? "" : "|" + escapeRe(c.name)) : [escapeRe(c.name), ...roleOf(c.name), ...[...alias].filter(([, n]) => n === c.name).map(([w]) => w)].join("|");
   const m = new RegExp("\\b(?:" + words + ")\\b", isMe(c.name) ? "" : "i").exec(isMe(c.name) ? s.replace(/"[^"]*"/g, " ") : s);
   return m ? { n: c.name, at: m.index } : null;
  }).filter((x): x is { n: string; at: number } => !!x).sort((a, b) => a.at - b.at).map(x => x.n);
  const others = last.filter(n => !isMe(n) && !named.includes(n));
  let who = named;
  if (/\b(he|she|him|her|his)\b/i.test(s) && !named.some(n => !isMe(n)) && others.length) who = /^\W*(?:I|we)\b/i.test(s) ? [...named, others[0]] : [others[0], ...named];
  else if (/\b(they|them|we|us)\b/i.test(s) && others.length) who = [...named, ...others];
  const petHere = !!pet && (new RegExp("\\b(?:" + escapeRe(pet.name) + "|dog|puppy|pup|cat|kitten|kitty)\\b", "i").test(s) || (lastPet && (/\b(it|they|them|both|together)\b/i.test(s) || new RegExp("\\b(?:" + RAN + " after|chas(?:e|es|ed)|followed)\\s+(?:him|her)\\b", "i").test(s))));
  let hit: [Action, Mood | null] | null = null;
  for (const [re, a, m] of ACTION_RULES) if (re.test(s)) { hit = [a, m]; break; }
  if (/"/.test(s) || speaker) hit = hit && ["cry", "angry", "scared", "laugh"].includes(hit[0]) ? hit : ["talk", null];
  // nobody named: scenery at the start or for a sentence about the place, otherwise stay with the last person
  const scenery = i === 0 || first(PLACE_RULES, s) !== null || first(TIME_RULES, s) !== null;
  if (!who.length && !petHere && !(scenery && !hit) && last.length && i > 0) who = last.slice(0, 1);
  const prop = first(PROP_RULES, s);
  let action: Action = hit?.[0] ?? (prop && who.length ? "hold" : "stand");
  if (action === "sleep") place = first(PLACE_RULES, s) ?? "bedroom";
  if (!who.length && !petHere) action = "place";
  const mood: Mood = hit?.[1] ?? first(MOOD_RULES, s) ?? (action === "sad" ? "sad" : action === "hug" ? "peace" : action === "wave" || action === "cheer" ? "smile" : time === "storm" || time === "fog" ? "worried" : "look");
  // carried, not standing next to them
  if (petHere && who.length && !/"/.test(s) && /\b(hold(?:s|ing)?|held|carr(?:y|ies|ied|ying)|in (?:his|her|my|their) arms)\b/i.test(s)) { action = "hold"; who = who.slice(0, 1); }
  // who runs from whom: the one who is chased is in front
  let behind: string[] = [];
  const chase = action === "run" ? /\b(?:(was|were|got|being)\s+)?(?:chas(?:es?|ed|ing)|ran after|runs? after|running after)\b/i.exec(s) : null;
  if (chase && who.length > 1) {
   const at = (n: string) => { const m = new RegExp("\\b(?:" + (isMe(n) ? "I|me|we|us" : [escapeRe(n), ...roleOf(n)].join("|")) + ")\\b", isMe(n) ? "" : "i").exec(s); return m ? m.index : -1; };
   const before = who.filter(n => at(n) >= 0 && at(n) < chase.index), after = who.filter(n => !before.includes(n));
   if (before.length && after.length) { who = chase[1] ? before : after; behind = chase[1] ? after : before; }
  }
  if (who.length) last = [...who, ...behind]; lastPet = petHere;
  if (ZOMBIE.test(s) && !/"/.test(s)) { // the people in this line are shown as zombies, with more of them behind
   const turned = (who.length ? who : cast.map(c => c.name)).filter(n => !isMe(n)).slice(0, 3).map(n => n + ":zombie");
   return { text: s, who: turned, pet: petHere, place, time: time === "day" ? "sunset" : time, action: turned.length ? "zombie" : "place", mood: "zombie", prop: null, glow: false, memory: false, crowd: true, sound: "groan:2" };
  }
  const crowd = around(s, place);
  return { text: s, who: who.slice(0, 3), pet: petHere, place, time, action, mood, prop: prop && who.length ? prop : null, glow: GLOW.test(s), memory: MEMORY.test(s), ...(behind.length ? { behind } : {}), ...(crowd && !behind.length && (action !== "run" || crowd === "none") ? { crowd } : {}) };
 }).map(openingLine);
 return { cast, pet, lines: lines.slice(0, MAX_LINES), ...(self && cast.some(c => c.name === self) ? { narrator: self } : {}) };
}

/** Check a storyboard that came over the wire. Throws with a message the user can act on. */
export function cleanStory(raw: unknown): Story {
 const o = (raw && typeof raw === "object" ? raw : {}) as Record<string, unknown>;
 const pick = <T extends object>(set: T, v: unknown, fallback: keyof T) => (typeof v === "string" && Object.prototype.hasOwnProperty.call(set, v) ? v : fallback) as keyof T;
 const colour = (v: unknown, f: string) => typeof v === "string" && /^#[0-9a-f]{6}$/i.test(v) ? v : f;
 const cast = (Array.isArray(o.cast) ? o.cast : []).slice(0, MAX_CAST).map((c: Record<string, unknown>, i) => {
  const d = newCharacter(String(c?.name ?? "").trim().slice(0, 30), i);
  return { name: d.name, age: pick(AGES, c?.age, "kid"), hair: pick(HAIR, c?.hair, d.hair), extra: pick(EXTRAS, c?.extra, "none"), outfit: pick(OUTFITS, c?.outfit, "plain"), ...(c?.sleeves === "short" ? { sleeves: "short" } : {}), skin: colour(c?.skin, d.skin), hairColour: colour(c?.hairColour, d.hairColour), top: colour(c?.top, d.top), bottom: colour(c?.bottom, d.bottom), ...(c?.tie === true ? { tie: true } : {}), ...(c?.portrait === true ? { portrait: true } : {}),
   ...(c?.halo === true ? { halo: true } : {}), ...(Number.isInteger(c?.wings) && (c.wings as number) > 0 ? { wings: Math.min(6, c.wings as number) } : {}), ...(c?.cruel === true ? { cruel: true } : {}), ...(colour(c?.cape, "") ? { cape: c.cape as string } : {}), ...(colour(c?.eyes, "") ? { eyes: c.eyes as string } : {}) } as StoryCharacter;
 });
 if (cast.some(c => !c.name)) throw new Error("Every character needs a name.");
 if (new Set(cast.map(c => c.name)).size !== cast.length) throw new Error("Two characters have the same name.");
 const p = o.pet as Record<string, unknown> | null | undefined;
 const pet = p && typeof p === "object" ? { name: String(p.name ?? "Pet").slice(0, 30), fur: colour(p.fur, "#edb266"), collar: colour(p.collar, "#2673f2") } : null;
 const rows = Array.isArray(o.lines) ? o.lines as Record<string, unknown>[] : [];
 if (!rows.length) throw new Error("Write a story first: it has no lines.");
 if (rows.length > MAX_LINES) throw new Error("A story video can have at most " + MAX_LINES + " lines.");
 const lines = rows.map((l, i): StoryLine => {
  const text = String(l?.text ?? "").replace(/\s+/g, " ").trim();
  if (!/[\p{L}\p{N}]/u.test(text)) throw new Error("Line " + (i + 1) + " is empty.");
  if (text.length > 600) throw new Error("Line " + (i + 1) + " is too long.");
  const who = [...new Set((Array.isArray(l.who) ? l.who : []).map(String))].filter(n => cast.some(c => c.name === baseName(n))).slice(0, 3);
  const extra: Partial<StoryLine> = {};
  const behind = [...new Set((Array.isArray(l.behind) ? l.behind : []).map(String))].filter(n => cast.some(c => c.name === baseName(n)) && !who.includes(n)).slice(0, 3);
  if (behind.length) extra.behind = behind;
  if (l.crowd === true || l.crowd === "people" || l.crowd === "kneel" || l.crowd === "rise" || l.crowd === "notice" || l.crowd === "none") extra.crowd = l.crowd;
  if (typeof l.host === "string" && cast.some(c => c.name === baseName(l.host as string)) && !who.includes(l.host)) extra.host = l.host;
  if (typeof l.say === "string" && (l.say === "none" || cast.some(c => c.name === baseName(l.say as string)))) extra.say = l.say;
  if (l.drive === true) extra.drive = true;
  if (l.drop === true) extra.drop = true;
  if ((FRAMINGS as readonly unknown[]).includes(l.framing)) extra.framing = l.framing as StoryLine["framing"];
  if (Number.isInteger(l.view) && (l.view as number) > 0 && (l.view as number) < 10) extra.view = l.view as number;
  if (typeof l.sound === "string" && /^(bell|groan|snip)(:\d)?$/.test(l.sound)) extra.sound = l.sound;
  if (typeof l.pause === "number" && l.pause > 0) extra.pause = Math.min(3, l.pause);
  const prop = typeof l.prop === "string" && Object.prototype.hasOwnProperty.call(PROPS, l.prop) ? l.prop as Prop : null;
  const place = pick(PLACES, l.place, "town"); const possible = effectsFor({ place, who });
  const fx = [...new Set((Array.isArray(l.fx) ? l.fx : []).map(String))].filter(x => possible.includes(x));
  if (fx.length) extra.fx = fx;
  return { text, who, pet: !!l.pet && !!pet, place, time: pick(TIMES, l.time, "day"), action: pick(ACTIONS, l.action, "stand"), mood: pick(MOODS, l.mood, "look"), prop, glow: l.glow === true, memory: l.memory === true, ...extra };
 });
 const narrator = typeof o.narrator === "string" && cast.some(c => c.name === o.narrator) ? { narrator: o.narrator } : {};
 return { cast, pet, lines, ...narrator, ...(o.pace === "fast" || o.pace === "calm" ? { pace: o.pace } : {}) };
}

/** Seconds of video, before any voice exists. */
export const guessSeconds = (lines: { text: string }[]) => lines.reduce((t, l) => t + Math.max(1.2, l.text.length / 14) + 0.35, 2.3);
