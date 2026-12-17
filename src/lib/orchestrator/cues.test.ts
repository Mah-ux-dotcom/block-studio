import test from "node:test";
import assert from "node:assert/strict";
import { angleCue, moodCue, readCues, shotCue, targetCue } from "./cues";
import { direct } from "./director";
import { parseSource, polyhavenFiles, sketchfabPick } from "../sets/sources";
import { setIn } from "../sets/library";
import type { IntegrationId } from "../types";

test("cues: shots, angles, moods and who they are about",()=>{
 assert.equal(shotCue("Close-up of Kai"),"close");assert.equal(shotCue("extreme closeup"),"close");
 assert.equal(shotCue("a wide shot of the room"),"wide");assert.equal(shotCue("full body"),"wide");assert.equal(shotCue("medium shot on Mara"),"medium");
 assert.equal(shotCue("They talk."),null);
 assert.equal(angleCue("seen from above"),"high");assert.equal(angleCue("low angle"),"low");assert.equal(angleCue("eye level"),null);
 assert.equal(moodCue("Kai says angrily"),"angry");assert.equal(moodCue("she blushes"),"blushing");assert.equal(moodCue("Mara smiles"),"smiling");
 assert.equal(moodCue("in tears"),"crying");assert.equal(moodCue("They sit."),null);
 assert.equal(targetCue("Close-up on Kai while Mara waits",["Mara","Kai"]),"Kai");
 assert.equal(targetCue("Mara looks at the door",["Mara","Kai"]),"Mara");
 const c=readCues('Kai says nervously "I am not angry!"',["Kai"]);assert.equal(c.mood,"nervous"); // speech is not read
});

const ALL:IntegrationId[]=["blender","ffmpeg","krita"];
test("director: written directions become the shots, in order",()=>{
 const prompt=`Mara, a 17 year old girl with long red hair, and Kai, a tall boy with short black hair, meet in the cafe. Close-up of Mara smiling from above. Kai says angrily "You're late." Mara: "Sorry!" Wide shot of them both.`;
 const r=direct({prompt,mode:"manhwa",allowed:ALL,saved:[],built:new Set()});
 const shots=(r.steps.find(s=>s.action==="scene.render")!.params as {shots:{shot:string;target:number|null;angle?:string;mood?:string;line?:{text:string}}[]}).shots;
 assert.deepEqual(shots.map(s=>s.shot),["wide","close","close","medium","wide"]);
 assert.equal(shots[1].angle,"high");assert.equal(shots[1].mood,"smiling");assert.equal(shots[1].target,0);
 assert.equal(shots[2].mood,"angry");assert.equal(shots[2].target,1);assert.equal(shots[2].line?.text,"You're late.");
 assert.equal(shots[4].target,null);
 assert.ok(r.notes.some(n=>/close, high angle, on Mara, smiling/.test(n)));
});

test("director: an imported set named in the prompt is the location",()=>{
 const sets=[{id:"maras_apartment",name:"Mara's apartment",aliases:["apartment","flat"],interior:true}];
 assert.equal(setIn("They go back to the apartment.",sets),"maras_apartment");
 assert.equal(setIn("They go back home.",sets),null);
 const r=direct({prompt:`Mara, a girl with long red hair, waits in her flat at night. Mara: "Hello?"`,mode:"manhwa",allowed:ALL,saved:[],built:new Set(),sets});
 assert.equal(r.scenes[0].preset,"maras_apartment");assert.equal(r.scenes[0].imported,true);assert.equal(r.scenes[0].timeOfDay,"night");
 const rb=direct({prompt:`Mara, a girl with long red hair, waits in her flat. Mara: "Hello?"`,mode:"roblox",allowed:["blender","ffmpeg","piper"],saved:[],built:new Set(),sets});
 assert.equal((rb.steps.find(s=>s.action==="animation.render")!.params as {location:string}).location,"living_room");
});

test("set sources: Sketchfab, Poly Haven, links and files",()=>{
 assert.deepEqual(parseSource("https://sketchfab.com/3d-models/cozy-apartment-0123456789abcdef0123456789abcdef"),{kind:"sketchfab",uid:"0123456789abcdef0123456789abcdef"});
 assert.deepEqual(parseSource("https://polyhaven.com/a/modular_fort_01"),{kind:"polyhaven",id:"modular_fort_01"});
 assert.deepEqual(parseSource("https://example.com/x/room.zip"),{kind:"url",url:"https://example.com/x/room.zip"});
 assert.deepEqual(parseSource("C:\\Downloads\\room.blend"),{kind:"path",path:"C:\\Downloads\\room.blend"});
 assert.throws(()=>parseSource("https://sketchfab.com/feed"),/model id/);
 const ph=polyhavenFiles({gltf:{"2k":{gltf:{url:"https://dl.polyhaven.org/x/chair_2k.gltf",include:{"textures/a.jpg":{url:"https://dl/a.jpg"}}}}},blend:{"1k":{blend:{url:"https://dl.polyhaven.org/x/chair_1k.blend"}}}});
 assert.equal(ph.name,"chair_1k.blend");
 assert.equal(sketchfabPick({gltf:{url:"https://s/gltf.zip"},glb:{url:"https://s/m.glb"}}).name,"model.glb");
 assert.throws(()=>sketchfabPick({}),/no download/);
});
