/** Our own ready-made stories, characters and advice for the video maker. All original. */
import { findCast, newCharacter, planStory, type StoryCharacter, type StoryLine } from "./storyPlan";
import type { Genre } from "./storyWriter";

export interface Starter { id: string; title: string; genre: Genre; text: string;
 /** looks, and people the words do not name */
 cast?: Record<string, Partial<StoryCharacter>>;
 /** by line number, from 1: what the words alone cannot tell */
 scenes?: Record<number, Partial<StoryLine>> }
export const STARTERS: Starter[] = [
 { id: "bell", title: "The Bell That Hears Lies", genre: "mystery", text: `In this town, a bell rings every time somebody lies.
You can't trick it.
You can't hide from it.
One lie, and everybody knows.
Last week, a boy said he did his homework.
The bell rang.
A shopkeeper said the bread was fresh.
The bell rang again.
I'm Milo, and I'm ten.
My mom has never told a lie.
Every night she says, "Dad is coming home soon."
And the bell stays quiet.
So I believed her.
I waited at the door in the rain.
I waited at the door in the snow.
I saved him a seat at every dinner.
Three years went by.
Then a kid at school said, "Your dad is never coming back!"
And the bell rang so loud that the windows shook.
That night, I climbed the tower.
I wanted to know who rings the bell.
A man was holding the rope.
"Dad?"
He said, "Somebody has to stay up here and listen."
"If I leave, the bell stops forever."
Then I understood.
My mom did lie, every single night.
He heard her every time.
And he could never ring it.
So I cut the rope.
In the morning, Mom opened the door.
In this town, people can lie again.
But my mom doesn't have to.`,
  cast: { Milo: { hair: "curly", top: "#e0492f", skin: "#e3b088", hairColour: "#4d2a14" }, Mom: { hair: "long", top: "#e86aa6", skin: "#e3b088", hairColour: "#4d2a14" }, Dad: { hair: "short", top: "#2f6fdb", bottom: "#3a3d47", extra: "glasses", skin: "#e3b088", hairColour: "#4d2a14" }, Rook: { age: "teen", hair: "spiky", top: "#e8b71a" }, Teacher: { age: "adult", hair: "bob", top: "#8e4fd0", extra: "glasses" } },
  scenes: { 2: { mood: "grin" }, 3: { action: "scared", mood: "worried" }, 4: { action: "point", mood: "shock" }, 5: { who: ["Boy", "Teacher"], say: "Boy", mood: "grin", action: "talk" }, 6: { place: "belfry", who: [], action: "place", sound: "bell" }, 7: { place: "bakery", action: "hold", prop: "bread", mood: "grin" }, 8: { place: "tower", who: [], action: "place", view: 1, sound: "bell" },
   9: { place: "home", action: "wave", mood: "smile" }, 10: { place: "kitchen", who: ["Milo", "Mom"], action: "hug", mood: "peace" }, 11: { place: "bedroom", who: ["Mom", "Milo"], time: "night", action: "talk", say: "Mom", mood: "smile" }, 12: { place: "tower", who: [], time: "night", action: "place" }, 13: { place: "bedroom", who: ["Milo"], time: "night", action: "look_up", mood: "smile" }, 14: { mood: "worried", framing: "wide" }, 15: { mood: "sad", action: "sad", framing: "medium" }, 16: { place: "kitchen", time: "night", who: ["Milo", "Mom"], action: "stand", mood: "sad" }, 17: { place: "skyview", who: [], time: "sunset", action: "place", view: 2 },
   18: { place: "hallway", time: "day", who: ["Rook", "Milo"], action: "laugh", say: "Rook", mood: "laugh" }, 19: { place: "belfry", who: [], time: "storm", action: "place", view: 1, sound: "bell:2" }, 20: { place: "tower", who: ["Milo"], action: "run", mood: "worried" }, 21: { place: "belfry", who: ["Milo"], action: "look_up", mood: "worried" }, 22: { place: "belfry", who: ["Dad"], action: "ring", mood: "sad" }, 23: { place: "belfry", who: ["Milo"], action: "stand", mood: "shock", framing: "close", say: "Milo" }, 24: { place: "belfry", who: ["Dad", "Milo"], action: "talk", say: "Dad", mood: "sad" }, 25: { place: "belfry", who: ["Dad"], action: "talk", say: "Dad", mood: "sad", framing: "close" },
   26: { place: "belfry", who: ["Milo"], mood: "shock", framing: "close" }, 27: { place: "bedroom", who: ["Mom"], time: "night", action: "cry", mood: "cry", memory: true, say: "none" }, 28: { place: "belfry", who: ["Dad"], time: "night", action: "sad", mood: "sad", memory: true, framing: "close" }, 29: { place: "belfry", who: ["Dad"], action: "cry", mood: "cry", framing: "side" }, 30: { place: "belfry", who: ["Milo"], action: "cut", prop: "scissors", mood: "angry", framing: "medium" }, 31: { place: "home", who: ["Mom", "Dad"], action: "hug", mood: "peace" }, 32: { place: "skyview", action: "place", view: 1 }, 33: { place: "home", who: ["Dad", "Milo", "Mom"], action: "stand", mood: "grin", framing: "medium" } } },
 { id: "knock", title: "The Third Knock", genre: "scary", text: `Our house has one rule: never open the door on the third knock.
My name is Theo, and I broke that rule.
That night, there was a storm.
I heard one knock at the front door.
Then I heard two knocks.
Dad shouted from the kitchen, "Theo, do not move!"
But then I heard my sister Nora crying outside.
I ran to the door.
Nora stood in the rain, and she was smiling.
Then a voice whispered behind me, "Theo, who is that?"
I turned around.
Nora was standing in the living room.
I slammed the door, and I hugged my real sister.
In the morning, there was a letter on the porch.
It said, "Thank you for opening. We will try the window next."`,
  cast: { Theo: { hair: "short", top: "#e0492f" }, Nora: { hair: "long", top: "#e8b71a" }, Dad: { extra: "glasses" } },
  scenes: { 1: { time: "night" }, 2: { who: ["Theo"], time: "night", mood: "worried", action: "talk" }, 4: { who: ["Theo"], place: "living_room", action: "stand", mood: "shock" }, 5: { place: "living_room", action: "scared", mood: "shock" }, 7: { place: "home", who: ["Nora"] }, 8: { place: "living_room" }, 9: { mood: "grin", framing: "close" }, 10: { who: ["Theo"], action: "scared", mood: "shock", say: "none" }, 11: { mood: "shock" }, 12: { place: "living_room", action: "cry", mood: "worried" }, 13: { place: "living_room" }, 15: { action: "hold", prop: "letter", mood: "worried", say: "none" }, 16: { action: "scared", mood: "shock", framing: "close", say: "none" } } },
 { id: "lastplace", title: "The Slowest Runner", genre: "sad", text: `Everybody at school laughed at the slowest boy in the race.
His name was Milo, and he came last every single year.
In the park, Milo ran every single morning.
He ran in the rain.
He ran in the snow.
On race day, the sun was shining over the park.
Milo ran as fast as he could, and he was still last.
Then Cass fell down on the track, and she cried.
Everybody ran past her.
Milo stopped.
He held her hand, and they walked together.
The whole crowd went quiet.
Then somebody cheered, and everybody cheered.
Nobody remembers who won that race.
But everybody remembers Milo.`,
  cast: { Milo: { hair: "short", extra: "glasses" }, Cass: { hair: "ponytail" }, Rook: { age: "teen", hair: "spiky", top: "#e8b71a" }, Ama: { hair: "bun", top: "#e86aa6" } },
  scenes: { 1: { who: ["Rook", "Cass", "Ama"], action: "laugh" }, 2: { action: "sad", mood: "sad" }, 3: { mood: "look" }, 4: { place: "park" }, 5: { place: "park" }, 7: { who: ["Milo"], behind: [], mood: "worried" }, 9: { who: ["Rook", "Ama"] }, 10: { mood: "worried", framing: "close" }, 11: { who: ["Milo", "Cass"] }, 12: { who: ["Rook", "Ama"], action: "stand", mood: "shock" }, 13: { who: ["Rook", "Ama"] }, 14: { who: [], action: "place" }, 15: { mood: "smile", time: "sunset", framing: "close" } } },
 { id: "homework", title: "My Dog Really Did Eat It", genre: "funny", text: `This is the story of how my dog got a better grade than me.
My name is Benny, and my puppy Waffles eats everything.
On Sunday night, I finished my homework in the kitchen.
I put it on the table, and I went to sleep.
In the morning, the homework was gone.
Waffles looked very proud.
At school, I told my teacher, "My dog ate it."
The whole class laughed.
So the next day, I took Waffles to school.
Waffles walked into the classroom, and he ate the test.
The teacher shouted, "That was the only copy!"
Everybody cheered for Waffles.
Now he is the most popular student in class.
And I still have to do my homework.`,
  cast: { Benny: { hair: "curly" } },
  scenes: { 1: { place: "home", mood: "grin", action: "talk" }, 2: { place: "home", mood: "smile" }, 3: { action: "hold", prop: "book" }, 5: { place: "kitchen", action: "scared", mood: "shock" }, 6: { place: "kitchen" }, 7: { pet: false }, 8: { who: ["Teacher"], mood: "laugh" }, 9: { action: "walk", mood: "grin", place: "town" }, 11: { mood: "shock", action: "angry" }, 13: { who: [], pet: true, action: "cheer", mood: "grin", place: "hallway" }, 14: { place: "bedroom", time: "night", action: "sad", mood: "sad" } } },
 { id: "phone", title: "A Call From Tomorrow", genre: "mystery", text: `My phone rang, and the voice on it was mine.
My name is Ivy, and I was in my bedroom when it happened.
The voice said, "Ivy, do not take the bus tomorrow."
I laughed, because I thought it was a joke.
In the morning, I stood on the street and the bus came.
I held my phone, and my hands were shaking.
I did not get on.
I walked to school in the fog.
At school, nobody had missed the bus but me.
Nothing had happened to it at all.
Then I saw a boy sitting alone in the hallway, crying.
His name was Jonah, and nobody had ever talked to him.
I sat with him all morning, and we became best friends.
That night, I picked up my phone and I called yesterday.
I said, "Ivy, do not take the bus tomorrow."`,
  cast: { Ivy: { hair: "bob" }, Jonah: { hair: "afro" } },
  scenes: { 1: { place: "bedroom", time: "night", who: ["Ivy"], action: "hold", prop: "phone", mood: "shock" }, 2: { time: "night", action: "talk", mood: "worried" }, 3: { place: "bedroom", time: "night", action: "hold", prop: "phone", mood: "shock", say: "none" }, 4: { place: "bedroom", time: "night" }, 5: { action: "stand" }, 6: { action: "hold", prop: "phone", mood: "worried" }, 8: { place: "town" }, 9: { mood: "worried" }, 10: { mood: "look", action: "stand" }, 11: { who: ["Jonah"] }, 12: { action: "sad", mood: "sad" }, 13: { mood: "smile" }, 14: { place: "bedroom", action: "hold", prop: "phone", mood: "look" }, 15: { place: "bedroom", action: "talk", mood: "smile", framing: "close" } } },
 { id: "lanterns", title: "The Smallest God", genre: "fantasy", text: `Every god in the temple was huge, except one.
Her name was Wren, and she was the god of small things.
The great god Orrin laughed at her. "Who prays for a lost button?"
So Wren left heaven, and she walked down to the town.
She found a lost key for an old man.
She fixed a photo for a girl who missed her mom.
Nobody knew her name.
Then one night, the sky turned red.
Orrin was angry, and he shouted, "Kneel, or lose everything!"
The whole town was scared.
Then a boy held up his key.
A girl held up her photo.
One by one, a thousand small lights glowed in the dark.
Wren looked up, and she was not small anymore.
Big gods are feared. Small ones are remembered.`,
  cast: { Wren: { age: "kid", hair: "ponytail", hairColour: "#f0c860", skin: "#8d5a3a", top: "#f07a5a", bottom: "#fff2e0", halo: true, wings: 2, eyes: "#d88a20" }, Orrin: { age: "giant", hair: "long", hairColour: "#fff0b8", skin: "#d9a03a", top: "#fff6e6", bottom: "#8a2430", extra: "sun", cruel: true, wings: 6, cape: "#3a1a5a", eyes: "#ff5a14" }, "Old man": { age: "adult", hair: "bald", extra: "moustache", top: "#35507a" }, Girl: { hair: "bob", top: "#e86aa6" }, Boy: { hair: "curly", top: "#2a9d5c" } },
  scenes: { 1: { crowd: "kneel" }, 2: { place: "heavens", framing: "medium" }, 3: { place: "heavens", framing: "medium" }, 4: { place: "heavens", mood: "laugh", framing: "low" }, 5: { place: "heavens", mood: "sad" }, 6: { place: "town", who: ["Wren", "Old man"], action: "give", prop: "key", mood: "smile" }, 7: { place: "home", who: ["Wren", "Girl"], action: "give", prop: "photo", mood: "smile" }, 8: { place: "town", who: ["Wren"], action: "walk", time: "sunset", mood: "sad" }, 9: { place: "town", fx: ["embers"] }, 10: { place: "temple", who: ["Orrin"], time: "red", framing: "low", fx: ["embers"] }, 11: { who: ["Girl", "Boy", "Old man"], time: "red", fx: ["embers"] }, 12: { who: ["Boy"], action: "hold", prop: "key", time: "red", mood: "look", glow: true }, 13: { who: ["Girl"], action: "hold", prop: "photo", time: "red", mood: "look", glow: true }, 14: { place: "temple", time: "night", crowd: "kneel", fx: ["souls"], view: 1 }, 15: { place: "temple", action: "cheer", mood: "smile", framing: "low", fx: ["few"], glow: true }, 16: { place: "temple", who: ["Orrin"], action: "scared", mood: "shock", fx: ["crack"] }, 17: { place: "town", who: ["Wren"], action: "wave", mood: "smile", time: "day" } } },
 { id: "tower", title: "The Bell Nobody Rang", genre: "adventure", text: `The bell in our town rings every night, and nobody is ever in the tower.
My name is Kofi, and I wanted to know why.
At midnight, Kofi and Lena walked to the bell tower.
There was fog all over the street.
Lena whispered, "We should go home."
Then the bell rang, and Lena screamed.
We ran up the stairs.
At the top of the bell tower, there was only an old photo.
In the photo, two kids stood in front of the tower.
It was us.
On the back, somebody had written one word: "Run."
We ran home, and we never told anybody.
But every night, the bell rings.
And last night, it rang two times.`,
  cast: { Kofi: { skin: "#5f3c28", hair: "short", top: "#1fa3a3" }, Lena: { hair: "bun", top: "#e8b71a" } },
  scenes: { 1: { time: "night" }, 2: { place: "town", time: "night", action: "talk" }, 5: { mood: "worried" }, 7: { place: "tower" }, 8: { place: "belfry", who: ["Kofi"], action: "hold", prop: "photo", mood: "worried" }, 9: { place: "belfry", who: ["Kofi", "Lena"], action: "stand", mood: "worried" }, 10: { place: "belfry", mood: "shock", action: "scared" }, 11: { place: "belfry", action: "scared", mood: "shock", say: "none" }, 12: { place: "town", action: "run", mood: "shock", who: ["Kofi", "Lena"] }, 13: { sound: "bell" }, 14: { place: "bedroom", who: ["Kofi"], action: "scared", mood: "shock", sound: "bell:2" } } },
];

/** The cast and the storyboard of a ready-made story. */
export function openStarter(st: Starter) {
 const found = findCast(st.text); const looks = st.cast || {};
 const cast = found.cast.map(c => ({ ...c, ...looks[c.name] }));
 for (const [name, look] of Object.entries(looks)) if (!cast.some(c => c.name === name)) cast.push(newCharacter(name, cast.length, look));
 const story = planStory(st.text, { cast, pet: found.pet });
 const lines = story.lines.map((l, i) => ({ ...l, ...st.scenes?.[i + 1] }));
 return { ...story, cast: cast.filter(c => lines.some(l => l.who.includes(c.name))), lines };
}

type Preset = StoryCharacter & { about: string };
const c = (about: string, name: string, age: StoryCharacter["age"], skin: string, hair: StoryCharacter["hair"], hairColour: string, top: string, bottom: string, more: Partial<StoryCharacter> = {}): Preset => ({ about, name, age, skin, hair, hairColour, top, bottom, extra: "none", ...more });
export const PRESETS: Preset[] = [
 c("The hero", "Theo", "kid", "#e3b088", "curly", "#4d2a14", "#e0492f", "#35507a"), c("The best friend", "Lena", "kid", "#8d5a3a", "bun", "#15101a", "#e8b71a", "#5b4a86", { extra: "bow" }),
 c("The new kid", "Jonah", "teen", "#5f3c28", "afro", "#15101a", "#1fa3a3", "#3a3d47", { extra: "headphones" }), c("The bully", "Rook", "teen", "#ffd9bd", "spiky", "#a33b1e", "#3a3d47", "#6b4a32"),
 c("The teacher", "Miss Vale", "adult", "#b97f56", "bob", "#241813", "#8e4fd0", "#3a3d47", { extra: "glasses" }), c("The officer", "Officer Dune", "adult", "#f7cfa8", "short", "#8a4a20", "#2f6fdb", "#35507a", { extra: "officer" }),
 c("A small angel", "Wren", "kid", "#8d5a3a", "ponytail", "#f0c860", "#f07a5a", "#fff2e0", { halo: true, wings: 2, eyes: "#d88a20" }), c("A guardian", "Captain Ash", "adult", "#c98a5e", "buzz", "#2a1c16", "#d9dde6", "#8a6a2c", { halo: true, wings: 5, eyes: "#c87a18" }),
 c("The cruel god", "Orrin", "giant", "#d9a03a", "long", "#fff0b8", "#fff6e6", "#8a2430", { extra: "sun", cruel: true, wings: 6, cape: "#3a1a5a", eyes: "#ff5a14" }), c("The hero god", "Sol", "teen", "#5f3c28", "short", "#f2ead8", "#3f8fe0", "#f3ead9", { halo: true, wings: 6, eyes: "#2f8fe8" }),
];

/** One short piece of advice list per step. */
export const TIPS = {
 idea: ["Open with 'In this town…' and one strange rule. Show it happening to two strangers before you say who you are.", "Hide three small clues in the normal part. At the twist, go back to each of them.", "Start with something that makes no sense yet, like a rule, a secret or a warning. People stay to find out why.", "Read your first line out loud. If you could stop there without wondering anything, change it.", "Take a normal day and break one thing in it: a bell that rings by itself, a phone call from yourself.", "End on a short line that changes how the start feels."],
 cast: ["Two or three characters are enough for a one-minute video.", "Give each one a colour nobody else wears, so they are easy to tell apart on a phone.", "Save the ones people like and bring them back: a series is easier to follow than one-off videos."],
 scenes: ["Change the place or the weather when the feeling changes.", "Use a shocked or crying face only when it matters, so it hits harder.", "Look at every preview picture and ask: does it show what the sentence says?"],
 post: ["Watch the first three seconds on your phone with the sound off. Would you keep watching?", "Do not give away the ending in the caption.", "Post on a steady rhythm and look at where people stop watching. That line is the one to fix next time."],
} as const;
