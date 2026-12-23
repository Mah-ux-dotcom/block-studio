import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { cutsceneLuau, robloxLook, shotOf, stageBeat, stageMarks } from "./robloxCutscene";
import { avatarParts, FACE_MARKS, shirtMarks } from "./robloxAvatar";
import { planStory } from "./storyPlan";

const cues=[
 {index:1,speaker:"Narrator",text:"Mara walks home with Kai.",start:0,end:2},
 {index:2,speaker:"Mara",text:"Did you see the new kid?",start:2.2,end:3.6},
 {index:3,speaker:"Narrator",text:"Kai sat down and cried.",start:3.8,end:5.2},
];
const plan=planStory(cues,["Mara","Kai"]);
const cast=[{name:"Mara",spec:{hair:{color:"red",length:"long"},gender:"female",age:30}},{name:"Kai",spec:{age:8}}];

test("Roblox look follows the character spec like the Blender avatar",()=>{
 const l=robloxLook({skinTone:"light",hair:{length:"long",color:"red"},clothing:["blue jeans","white t-shirt"]});
 assert.deepEqual(l.top,[0.93,0.93,0.92]);assert.deepEqual(l.bottom,[0.15,0.35,0.80]);
 assert.equal(l.shortSleeves,true);assert.equal(l.hairLength,"long");assert.equal(l.print,"badge");
 assert.deepEqual(robloxLook({}).skin,[0.98,0.80,0.16],"classic yellow when no skin tone was asked for");
 assert.deepEqual(robloxLook({description:"medium skin"}).skin,[0.80,0.60,0.44]);
 assert.ok(robloxLook({age:8}).scale<robloxLook({age:30}).scale);
});

test("an avatar stands on the ground, and every face the acting needs is drawn",()=>{
 const look=robloxLook(cast[1].spec),parts=avatarParts("Kai",look);
 const sole=parts.find(p=>p.name==="LeftSole")!;
 assert.ok(Math.abs(2*look.scale+sole.at[1]-sole.size[1]/2)<1e-6,"soles touch the ground");
 assert.ok(parts.some(p=>p.name==="Hair")&&!avatarParts("Kai",robloxLook({hair:{length:"bald"}})).some(p=>p.name.startsWith("Hair")));
 for(const k of ["eyes_dot","eyes_wide","eyes_joy","eyes_shut","mouth_smile","mouth_grin","mouth_laugh","mouth_talk","mouth_o","mouth_gasp","mouth_frown","mouth_wobble","mouth_wail","brows_up","brows_worried","brows_angry","tears","sweat"])assert.ok(FACE_MARKS[k]?.length,k);
 assert.equal(shirtMarks("Kai",robloxLook({clothing:["orange hoodie"]})).length,4);
});

test("walkers cross the picture with the camera beside them; others stay on their marks",()=>{
 const marks=stageMarks(2),scales=[1,0.7];
 const walk=plan.find(b=>b.shot==="track")!,setup=stageBeat(walk,marks,scales);
 assert.ok(Math.abs(setup.travel[0])>1);
 assert.equal(setup.places[0].facing,setup.travel[0]>0?-90:90);
 const shot=shotOf(walk,setup,scales);
 assert.ok(shot.from[2]<0,"camera is on the audience side");
 assert.ok(Math.abs((shot.to[0]-shot.from[0])-setup.travel[0])<1e-6,"and travels as far as they do");
 const line=plan.find(b=>b.speaker===0)!,still=stageBeat(line,marks,scales);
 assert.deepEqual(still.places[1].from,marks[1].mark);assert.deepEqual(still.travel.map(Math.abs),[0,0,0]);
});

test("cutscene Luau builds set, cast and scripts, and quotes names safely",()=>{
 const code=cutsceneLuau({sceneName:"Scene2]] os.exit()",location:"cafe",timeOfDay:"night",characters:cast,cues,voiceId:"rbxassetid://42"});
 assert.ok(code.includes("local NAME = [[BlockTales_Scene2 osexit]]"));
 assert.ok(code.includes("Lighting.ClockTime = 21"));
 assert.ok(code.includes("Vector3.new(600, 1, 0)"),"the second scene stands on its own spot");
 assert.ok(code.includes('avatar([[Mara]], 1')&&code.includes('avatar([[Kai]], '));
 assert.ok(code.includes('SetAttribute("VoiceId", [[42]])'));
 assert.ok(code.includes('action = "sit", emotion = "cry"'));
 assert.ok(!/CreateHumanoidModelFromDescription|LoadAnimation/.test(code),"needs nothing from outside the place");
 // a line cannot break out of its string
 assert.ok(cutsceneLuau({characters:cast,cues:[{...cues[1],text:"]] error('x') --[["}]}).includes("[=["));
});

test("every place builds and plays in the mock engine",{skip:!process.env.LUAU&&"set LUAU to a luau executable to run it"},()=>{
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),"cut-"));
 for(const location of ["bedroom","living_room","kitchen","classroom","office","cafe","shop","hallway","street","park","neighborhood"]){
  const f=path.join(dir,location+".luau");fs.writeFileSync(f,cutsceneLuau({sceneName:"Scene1_"+location,location,characters:cast,cues}));
  const r=spawnSync(process.execPath,["--import","tsx","scripts/roblox-mock/run.ts","-","0.25",f],{encoding:"utf8"});
  assert.equal(r.status,0,location+": "+r.stdout+r.stderr);assert.match(r.stdout,/the story has finished/);
 }
});
