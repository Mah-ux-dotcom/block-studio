import test from "node:test";
import assert from "node:assert/strict";
import { isEpisodeScript, parseEpisodeScript } from "./script";
import { direct } from "./director";
import type { IntegrationId } from "../types";

const ALL: IntegrationId[] = ["blender", "ffmpeg", "piper", "krita", "clipStudioPaint", "robloxStudio"];
const SCRIPT = `EPISODE 1: The Release
CAST: Jake - a tall man with short black hair, black suit
CAST: Jay - a tall man with short black hair, white shirt

SCENE: street outside the prison, dawn
PANEL 1: Wide shot. The gate opens and Jake walks out.
PANEL 2: Close-up of Jake from below, smirking.
JAKE: Took you long enough.
JAY (coldly): "Get in the car."
CAPTION: Tokyo. Three years later.

INT. OFFICE - NIGHT
PANEL: Medium shot on Jay at the window.
SFX: CLICK
P4: Wide shot: both of them face each other.
JAKE (angrily): You framed me.
`;

test("recognises a script and leaves prose prompts alone", () => {
 assert.ok(isEpisodeScript(SCRIPT));
 assert.ok(!isEpisodeScript(`Mara and Kai meet in the hallway. Mara: "Hi." Kai says "Hello."`));
});

test("a script becomes scenes and panels with shots, angles, moods, lines, captions and SFX", () => {
 const s = parseEpisodeScript(SCRIPT);
 assert.equal(s.title, "The Release");
 assert.deepEqual(s.cast.map(c => c.name), ["Jake", "Jay"]);
 assert.equal(s.scenes.length, 2);
 const [a, b] = s.scenes;
 assert.equal(a.heading, "street outside the prison, dawn");
 assert.equal(a.panels.length, 3);                                   // wide, close + line, Jay's line on its own panel
 assert.equal(a.panels[0].shot, "wide");
 assert.deepEqual([a.panels[1].shot, a.panels[1].angle, a.panels[1].mood], ["close", "low", "smiling"]);
 assert.deepEqual(a.panels[1].line, { speaker: "Jake", text: "Took you long enough." });
 assert.equal(a.panels[2].line?.speaker, "Jay");
 assert.equal(a.panels[2].line?.text, "Get in the car.");             // quotes removed
 assert.equal(a.panels[2].mood, "serious");                          // "(coldly)"
 assert.equal(a.panels[2].shot, "close");                            // keeps the framing of the panel it follows
 assert.equal(a.panels[2].caption, "Tokyo. Three years later.");
 assert.equal(b.heading, "INT. OFFICE - NIGHT");
 assert.equal(b.panels[0].sfx, "CLICK");
 assert.equal(b.panels[1].shot, "wide");
 assert.ok(b.panels[1].together);
 assert.equal(b.panels[1].mood, "angry");
});

test("'Wide shot:' is a direction, not a speaker", () => {
 const s = parseEpisodeScript("SCENE: cafe\nPANEL: Wide shot: the room is empty.\nMARA: Hello?");
 assert.deepEqual(s.speakers, ["Mara"]);
 assert.equal(s.scenes[0].panels.length, 1);
});

test("the director plans a whole script: one shoot per scene, every panel, no establishing shot added", () => {
 const r = direct({ prompt: SCRIPT, mode: "manhwa", allowed: ALL, saved: [], built: new Set(), redraw: true });
 assert.deepEqual(r.scenes.map(s => [s.preset, s.timeOfDay]), [["prison_exterior", "day"], ["office", "night"]]);
 const shoots = r.steps.filter(s => s.action === "scene.render");
 assert.equal(shoots.length, 2);
 const shots = (shoots[0].params as { shots: { shot: string; caption?: string }[] }).shots;
 assert.deepEqual(shots.map(x => x.shot), ["wide", "close", "close"]);
 assert.equal(shots[2].caption, "Tokyo. Three years later.");
 assert.equal(r.newCharacters.find(c => c.name === "Jake")?.hair.color, "black");
 assert.ok(r.notes.some(n => /episode script: 2 scene\(s\), 5 panel\(s\)/.test(n)));
});

test("a long scene keeps every panel (no 16-shot cap)", () => {
 const rows = ["SCENE: office, night"];
 for (let i = 1; i <= 30; i++) rows.push(`PANEL ${i}: Close-up of Jake.`, `JAKE: Line ${i}.`);
 const r = direct({ prompt: rows.join("\n"), mode: "manhwa", allowed: ALL, saved: [], built: new Set() });
 const shots = (r.steps.find(s => s.action === "scene.render")!.params as { shots: unknown[] }).shots;
 assert.equal(shots.length, 30);
});

test("wide shots of several people frame them all; 'both of them' brings the cast into a new scene", () => {
 const r = direct({ prompt: "SCENE: hallway\nPANEL: Wide shot of Mara and Kai.\nMARA: Hi.\nSCENE: cafe, night\nPANEL: Wide shot: both of them at a table.\nKAI: Bye.",
  mode: "manhwa", allowed: ALL, saved: [], built: new Set() });
 assert.deepEqual(r.scenes[1].characters.sort(), ["Kai", "Mara"]);
 const shoots = r.steps.filter(s => s.action === "scene.render").map(s => (s.params as { shots: { shot: string; target: number | null }[] }).shots);
 assert.equal(shoots[0][0].target, null);
 assert.equal(shoots[1][0].target, null);
});

const PRISON = `CAST: Jake - a man, 6 ft 7 in, short black hair
CAST: The Giant - a hulking bald man, 7 ft, dark skin, shirtless, grey pants
CROWD: Guard - a man in a navy uniform
CROWD: Inmate - a man in an orange jumpsuit

SCENE: prison exterior, day
PANEL 1: Wide shot, low angle. The prison dominates; 10 small guards stand at the gate.
CAPTION: Korea -- Maximum Security Division
SCENE: prison yard
PANEL 2: High angle wide shot. Packed inmates with hands raised, chanting.
INMATES (chanting): JAKE!
SCENE: prison yard
PANEL 3: Jake's POV, worm's-eye: the Giant's huge hands closing in. Speed lines.
PANEL 4: Overhead shot of the Giant with his hands clapped together.
SFX: CLAP
PANEL 5: Close-up of the Giant, confused.
THE GIANT (thinking): ...Nothing. I didn't even feel him land.`;

test("crowds, poses, POV, overhead and worm's-eye angles, chants and thoughts", () => {
 const s = parseEpisodeScript(PRISON);
 assert.deepEqual(s.crowd.map(g => g.name), ["Guard", "Inmate"]);
 const p = s.scenes.flatMap(x => x.panels);
 assert.deepEqual(p[0].crowd, [{ name: "Guard", count: 10 }]);
 assert.equal(p[0].caption, "Korea -- Maximum Security Division");
 assert.deepEqual(p[1].crowd, [{ name: "Inmate", pose: "cheer" }]);
 assert.equal(p[1].line?.kind, "chant");
 assert.equal(p[2].pov, "Jake");
 assert.equal(p[2].angle, "worm");
 assert.equal(p[2].pose, "reach");
 assert.ok(p[2].motion);
 assert.equal(p[3].angle, "overhead");
 assert.equal(p[3].pose, "clap");
 assert.ok(!p[3].together);
 assert.equal(p[4].mood, "surprised");
 assert.equal(p[4].line?.kind, "thought");
 assert.deepEqual(s.speakers, ["The Giant"]);
});

test("the director builds extras once, keeps them out of the cast and frames place panels on the location", () => {
 const r = direct({ prompt: PRISON, mode: "manhwa", allowed: ALL, saved: [], built: new Set() });
 assert.deepEqual(r.scenes.map(s => s.preset), ["prison_exterior", "prison_yard", "prison_yard"]);
 assert.ok(r.newCharacters.some(c => c.name === "Guard"));
 assert.deepEqual(r.scenes[0].characters, []);
 assert.ok(!r.scenes[1].characters.includes("Inmate"));
 const shoots = r.steps.filter(s => s.action === "scene.render").map(s => s.params as { crowd?: { name: string }[]; angles: number[];
  shots: { frame?: string; crowd?: { source: number; count?: number; pose?: string }[]; pov?: number; poses?: { target: number; pose: string }[]; target: number | null }[] });
 assert.deepEqual(shoots[0].crowd?.map(c => c.name), ["Guard"]);
 assert.deepEqual(shoots[0].angles, []);
 assert.equal(shoots[0].shots[0].frame, "location");
 assert.deepEqual(shoots[0].shots[0].crowd, [{ source: 0, count: 10 }]);
 assert.deepEqual(shoots[1].shots[0].crowd, [{ source: 0, pose: "cheer" }]);
 const fight = shoots[2].shots;
 const cast = (r.steps.filter(s => s.action === "scene.render")[2].params as { characters: { name: string }[] }).characters.map(c => c.name);
 assert.equal(fight[0].pov, cast.indexOf("Jake"));
 assert.equal(fight[0].target, cast.indexOf("The Giant"));
 assert.deepEqual(fight[1].poses, [{ target: cast.indexOf("The Giant"), pose: "clap" }]);
});
