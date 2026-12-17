import test from "node:test";
import assert from "node:assert/strict";
import { beatCameras, cutsceneLuau, planBeats, robloxLook, stageMarks } from "./robloxCutscene";

const cues=[
 {index:1,speaker:"Mara",text:"Did you see the new kid?",start:0,end:1.3},
 {index:2,speaker:"Kai",text:"Yeah, he sits next to me.",start:1.7,end:3.03},
 {index:3,speaker:"Kai",text:"Want to get coffee tomorrow?",start:3.43,end:4.87},
];

test("Roblox look follows the character spec like the Blender avatar",()=>{
 const l=robloxLook({skinTone:"light",hair:{length:"long",color:"red"},clothing:["blue jeans","white t-shirt"]});
 assert.deepEqual(l.top,[0.92,0.92,0.92]);assert.deepEqual(l.bottom,[0.15,0.35,0.80]);
 assert.equal(l.shortSleeves,true);assert.equal(l.hairLength,"long");
 assert.equal(robloxLook({}).hairLength,"short");
});

test("beats match the Blender shot plan (establishing, close-ups, every third a two-shot, closing wide)",()=>{
 const b=planBeats(cues,["Mara","Kai"]);
 assert.deepEqual(b.map(x=>x.shot),["establishing","close","close","two_shot","wide"]);
 assert.deepEqual(b.map(x=>x.subject),[null,0,1,1,null]);
 for(let i=1;i<b.length;i++)assert.equal(b[i].start,b[i-1].end);
 assert.ok(Math.abs(b[b.length-1].end-(3+4.87+0.4+2))<1e-9);
});

test("close-ups look at the speaker's head from in front",()=>{
 const marks=stageMarks(2).map(m=>m.mark);
 assert.deepEqual(marks,[[-3.5,0,0],[3.5,0,0]]);
 const cams=beatCameras(planBeats(cues,["Mara","Kai"]),marks);
 const close=cams[1];
 assert.equal(close.look[0],-3.5);
 assert.ok(close.from[2]<0,"camera is on the audience side");
 assert.ok(close.from[0]>-3.5,"and on the listener's side of the speaker");
});

test("cutscene Luau builds set, rigs and both scripts, and quotes names safely",()=>{
 const code=cutsceneLuau({sceneName:"Cafe]] os.exit()",location:"cafe",timeOfDay:"night",
  characters:[{name:"Mara",spec:{hair:{color:"red",length:"long"}}},{name:"Kai"}],cues});
 assert.ok(code.includes('local NAME = [[BlockTales_Cafe osexit]]'));
 assert.ok(code.includes("Lighting.ClockTime = 21"));
 assert.ok(code.includes('makeRig(d, [[Mara]]'));
 assert.ok(code.includes('hair(rig, Color3.new(0.65, 0.18, 0.08), 1)'));
 assert.ok(code.includes('script("Script", [[BlockTalesActors_Cafe osexit]], ServerScriptService'));
 assert.ok(code.includes('script("LocalScript", [[BlockTalesCamera_Cafe osexit]]'));
 assert.ok(code.includes("rbxassetid://507777826"));
 assert.ok(code.includes("Did you see the new kid?"));
 assert.ok(code.trim().endsWith('return table.concat(report, "; ")'));
});
