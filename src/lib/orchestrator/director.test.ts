import test from "node:test";
import assert from "node:assert/strict";
import { direct, findCharacterIntros, findDialogue } from "./director";
import { parseCharacterSpec } from "../characters/characterSpec";
import type { IntegrationId } from "../types";

const ALL:IntegrationId[]=["blender","ffmpeg","piper","krita","clipStudioPaint","robloxStudio"];
const PROMPT=`Mara, a 17 year old girl with long red hair, a white t-shirt and blue jeans, and Kai, a tall boy with short black hair and a black hoodie, meet in the school hallway after class. Mara: "Did you see the new kid?" Kai says "Yeah, he sits next to me." That evening they talk in the cafe. "Want to get coffee tomorrow?" asks Kai.`;

test("finds introduced characters with their descriptions",()=>{
 const intros=findCharacterIntros(PROMPT);
 assert.deepEqual(intros.map(i=>i.name),["Mara","Kai"]);
 assert.match(intros[0].description,/long red hair/);
 assert.equal(findCharacterIntros("a boy named Leo waits.")[0].name,"Leo");
});

test("finds dialogue in the three common forms",()=>{
 const lines=findDialogue(PROMPT,["Mara","Kai"]);
 assert.deepEqual(lines.map(l=>l.speaker),["Mara","Kai","Kai"]);
 assert.equal(lines[2].text,"Want to get coffee tomorrow?");
});

test("one prompt becomes characters, scenes, shots, voices and pages",()=>{
 const r=direct({prompt:PROMPT,mode:"custom",allowed:ALL,saved:[],built:new Set()});
 assert.equal(r.newCharacters.length,2);
 const mara=r.newCharacters.find(c=>c.name==="Mara")!;
 assert.equal(mara.hair.length,"long");assert.equal(mara.hair.color,"red");assert.equal(mara.gender,"female");
 assert.deepEqual(r.scenes.map(s=>[s.preset,s.timeOfDay]),[["hallway","day"],["cafe","night"]]);
 assert.equal(r.scenes[0].lines.length,2);assert.equal(r.scenes[1].lines.length,1);
 const actions=r.steps.map(s=>s.action);
 assert.deepEqual(actions,["character.build","character.build","scene.render","scene.render","tts.lines","audio.assemble"]);
 const shoot=r.steps[2].params as {characters:{name:string}[];shots:{shot:string;target:number|null}[]};
 assert.deepEqual(shoot.characters.map(c=>c.name),["Mara","Kai"]);
 assert.equal(shoot.shots[0].shot,"wide");
 assert.equal(shoot.shots[2].target,1); // Kai's line is framed on Kai
});

test("manga mode adds pages and the Clip Studio handoff; saved characters are reused",()=>{
 const rook=parseCharacterSpec("a tall man with short black hair");rook.name="Rook";
 const r=direct({prompt:"Rook walks down a street at night.",mode:"manga",allowed:["blender","ffmpeg","clipStudioPaint"],saved:[rook],built:new Set([rook.id])});
 assert.equal(r.newCharacters.length,0);
 assert.deepEqual(r.steps.map(s=>s.action),["scene.render","pages.compose","handoff.prepare"]);
 assert.equal(r.scenes[0].timeOfDay,"night");
});

test("a bare character request only builds the character",()=>{
 const r=direct({prompt:"Make a 30 year old man with short brown hair and a red jacket",mode:"custom",allowed:ALL,saved:[],built:new Set()});
 assert.deepEqual(r.steps.map(s=>s.action),["character.build"]);
 assert.equal(r.newCharacters[0].clothing.includes("red jacket"),true);
});

test("roblox mode plans voices, Blender animation per scene, the finished cut and Studio cutscenes",()=>{
 const r=direct({prompt:PROMPT,mode:"roblox",allowed:ALL,saved:[],built:new Set()});
 assert.deepEqual(r.steps.map(s=>s.action),["tts.lines","audio.assemble","animation.render","animation.render","video.assemble","krita.cover","roblox.buildCutscene","roblox.buildCutscene"]);
 const a=r.steps[2].params as {location:string;cues:number[];characters:{name:string}[]};
 assert.equal(a.location,"hallway");assert.deepEqual(a.cues,[1,2]);
 assert.deepEqual((r.steps[3].params as {cues:number[]}).cues,[3]);
 assert.deepEqual(a.characters.map(c=>c.name),["Mara","Kai"]);
});

test("manga mode: shots carry their lines, then Blender pages, Krita and Clip Studio",()=>{
 const r=direct({prompt:PROMPT,mode:"manga",allowed:["blender","ffmpeg","krita","clipStudioPaint"],saved:[],built:new Set()});
 assert.deepEqual(r.steps.map(s=>s.action),["character.build","character.build","scene.render","scene.render","pages.compose","krita.compose","handoff.prepare"]);
 const shots=(r.steps[2].params as {shots:{line?:{speaker:string}}[]}).shots;
 assert.equal(shots[1].line?.speaker,"Mara");
});

test("with AI redraw on, panels are redrawn in Krita before the pages, with each character's tags",()=>{
 const r=direct({prompt:PROMPT,mode:"manhwa",allowed:["blender","ffmpeg","krita","clipStudioPaint"],saved:[],built:new Set(),redraw:true});
 assert.deepEqual(r.steps.map(s=>s.action),["character.build","character.build","scene.render","scene.render","krita.redraw","pages.compose","krita.compose","handoff.prepare"]);
 const chars=(r.steps[4].params as {characters:{name:string;tags:string}[]}).characters;
 assert.match(chars.find(c=>c.name==="Mara")!.tags,/1girl, \(red hair:1\.25\), long hair/);
 assert.equal(direct({prompt:PROMPT,mode:"manhwa",allowed:["blender","ffmpeg","clipStudioPaint"],saved:[],built:new Set(),redraw:true}).steps.some(s=>s.action==="krita.redraw"),false);
});

test("comics: acting written in the story reaches the shots",()=>{
 const r=direct({prompt:'Ren, a tall man with black hair, and Mia, a woman with red hair, meet in the cafe. Ren crosses his arms and smirks. Ren says "You are late." Mia shouts "Stop it!" Then Ren turns away.',mode:"manhwa",allowed:["blender","krita"],saved:[],built:new Set()});
 const shots=(r.steps.find(s=>s.action==="scene.render")!.params as {shots:{shot:string;target:number|null;expression?:string;pose?:string;turn?:number;angle?:string;line?:{speaker:string}}[]}).shots;
 assert.equal(shots[0].shot,"wide");
 const ren=shots.find(s=>s.line?.speaker==="Ren")!,mia=shots.find(s=>s.line?.speaker==="Mia")!;
 assert.equal(ren.expression,"smirk");assert.equal(ren.pose,"arms_crossed");
 assert.equal(mia.expression,"anger");assert.equal(mia.angle,"low");assert.equal(mia.pose,undefined);
 assert.equal(shots.at(-1)!.turn,180);
});

test("roblox mode: a story without quotes is told by a narrator, scene by scene",()=>{
 const r=direct({prompt:"Leo is a 12 year old boy with short black hair. Leo walks home from school in the neighborhood. He finds a glowing box. That night, Leo opens the box in his bedroom. It was empty.",mode:"roblox",allowed:ALL,saved:[],built:new Set()});
 const lines=r.steps.find(s=>s.action==="tts.lines")!.params as {lines:{speaker:string;text:string}[]};
 assert.ok(lines.lines.every(l=>l.speaker==="Narrator"));
 assert.ok(!lines.lines.some(l=>/12 year old/.test(l.text)),"the character sheet is not read aloud");
 assert.equal(lines.lines.at(-1)!.text,"It was empty.");
 const clips=r.steps.filter(s=>s.action==="animation.render");
 assert.deepEqual(clips.map(c=>(c.params as {location:string}).location),["neighborhood","bedroom"]);
 assert.deepEqual(clips.flatMap(c=>(c.params as {cues:number[]}).cues),[1,2,3,4]);
});
