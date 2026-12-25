import test from "node:test";
import assert from "node:assert/strict";
import { direct, filmStyle, fightWinner, findCharacterIntros, findDialogue } from "./director";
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
 assert.deepEqual(r.steps.map(s=>s.action),["scene.render","pages.compose","handoff.prepare","publish.export"]);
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
 assert.deepEqual(r.steps.map(s=>s.action),["character.build","character.build","scene.render","scene.render","pages.compose","krita.compose","handoff.prepare","publish.export"]);
 const shots=(r.steps[2].params as {shots:{line?:{speaker:string}}[]}).shots;
 assert.equal(shots[1].line?.speaker,"Mara");
});

test("with AI redraw on, panels are redrawn in Krita before the pages, with each character's tags",()=>{
 const r=direct({prompt:PROMPT,mode:"manhwa",allowed:["blender","ffmpeg","krita","clipStudioPaint"],saved:[],built:new Set(),redraw:true});
 assert.deepEqual(r.steps.map(s=>s.action),["character.build","character.build","scene.render","scene.render","krita.faces","krita.redraw","pages.compose","krita.compose","handoff.prepare","publish.export"]);
 const chars=(r.steps[4].params as {characters:{name:string;tags:string}[]}).characters;
 assert.match(chars.find(c=>c.name==="Mara")!.tags,/1girl, red long hair/);
 assert.equal(direct({prompt:PROMPT,mode:"manhwa",allowed:["blender","ffmpeg","clipStudioPaint"],saved:[],built:new Set(),redraw:true}).steps.some(s=>s.action==="krita.redraw"),false);
});

test("script lines without quotation marks are dialogue too, but labels are not",()=>{
 const r=direct({prompt:"Mara is a girl with red hair. Kai is a boy with black hair. In the cafe at night they talk.\nMara: Did you see the new kid?\nKai: Yeah, he sits next to me!\nScene: a quiet cafe",mode:"roblox",allowed:ALL,saved:[],built:new Set()});
 assert.deepEqual(r.lines,[{speaker:"Mara",text:"Did you see the new kid?"},{speaker:"Kai",text:"Yeah, he sits next to me!"}]);
 assert.equal(r.steps[0].action,"tts.lines");
});

test("Procreate gets the composed pages in comic modes, and only with Blender",()=>{
 const plan=(mode:"manga"|"manhwa",allowed:IntegrationId[])=>direct({prompt:PROMPT,mode,allowed,saved:[],built:new Set()});
 for(const mode of ["manga","manhwa"] as const)assert.deepEqual(plan(mode,["blender","procreate"]).steps.slice(-2).map(s=>s.action),["pages.compose","procreate.export"]);
 const without=plan("manga",["ffmpeg","procreate"]);
 assert.ok(!without.steps.some(s=>s.action==="procreate.export"));assert.match(without.notes.join(" "),/Procreate needs/);
});

test("comics: Blender, Krita, Clip Studio, Procreate, then publishing that waits for the artist",()=>{
 const all:IntegrationId[]=["blender","krita","clipStudioPaint","procreate","ffmpeg"];
 const r=direct({prompt:PROMPT,mode:"manhwa",allowed:all,saved:[],built:new Set()});
 assert.deepEqual(r.steps.slice(-5).map(s=>s.action),["pages.compose","krita.compose","handoff.prepare","procreate.export","publish.export"]);
 assert.equal(r.steps.at(-1)!.requiresApproval,true);
 const auto=direct({prompt:PROMPT,mode:"manhwa",allowed:["blender","krita","ffmpeg"],saved:[],built:new Set()});
 assert.equal(auto.steps.at(-1)!.requiresApproval,false);assert.match(auto.notes.join(" "),/not used: Clip Studio Paint, Procreate/);
});
test("animation mode: characters, voices, the fight and the finished video",()=>{
 const make=(prompt:string)=>direct({prompt,mode:"animation",allowed:["blender","ffmpeg","piper"],saved:[],built:new Set()});
 const r=make('Kai is a man with black hair and a red jacket. Ren is a man with blonde hair and a blue shirt. Anime style. They run at each other in the street at night and fight for 12 seconds.\nKai: "This ends here."\nRen beats Kai.');
 assert.deepEqual(r.steps.map(s=>s.action),["character.build","character.build","tts.lines","audio.assemble","film.render","video.assemble"]);
 const p=r.steps[4].params as {style:string;entrance:string;timeOfDay:string;fight:{seconds:number;winner:string}};
 assert.deepEqual([p.style,p.entrance,p.timeOfDay,p.fight],["anime","run","night",{seconds:12,winner:"Ren"}]);
 const calm=make("Mara is a woman with red hair. She walks in the park. Realistic.");
 const q=calm.steps.find(s=>s.action==="film.render")!.params as {style:string;fight?:unknown};
 assert.deepEqual([q.style,q.fight],["realistic",undefined]);
 assert.equal(filmStyle("a semi-realistic duel"),"semi");
 assert.equal(fightWinner("Kai is knocked out",["Kai","Ren"]),"Ren");
});
test("the whole description reaches the character, not only its first words",()=>{
 const intros=findCharacterIntros('Jin is a tall man with a slim face, narrow golden eyes and slicked-back black hair, wearing a navy coat. Ada is a woman with a cold stare. She has a long blonde ponytail. She wears a school uniform. Jin looks at her. They meet in the street.\nJin: "Hi."');
 assert.equal(intros[0].description,"a tall man with a slim face, narrow golden eyes and slicked-back black hair, wearing a navy coat");
 assert.equal(intros[1].description,"a woman with a cold stare. She has a long blonde ponytail. She wears a school uniform");
 assert.equal(findCharacterIntros("Kai, a tall man faces Ren in the gym")[0].description,"a tall man");
 const r=direct({prompt:'Ada is a woman. She wears a school uniform. She waits in the street.',mode:"manhwa",allowed:["blender"],saved:[],built:new Set()});
 assert.deepEqual(r.scenes.map(s=>s.preset),["street"]);
});
