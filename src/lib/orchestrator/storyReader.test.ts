import test from "node:test";
import assert from "node:assert/strict";
import { directShots, namedGenre, readStory, reviewWithModel, wantsHeavyLook, type Line, type ShotPlan } from "./storyReader";

const read=(prompt:string,lines:Line[]=[])=>readStory({prompt,lines});
const RIVALS:Line[]=[{speaker:"Narrator",text:"In this world, the color you wear decides your rank."},{speaker:"Mara",text:"Move, Grey. This alley is for Reds."},{speaker:"Kai",text:"I was here first."},{speaker:"Kai",text:"Yes. You were a Grey too."}];

test("a genre you name wins over everything in the story",()=>{
 assert.equal(namedGenre("Make it darker, like an action manhwa.")?.genre,"action");
 assert.equal(read("A romance manhwa. A detective finds a clue about a murder.").genre,"romance");
 assert.equal(readStory({prompt:"a horror comic",lines:[],genre:"comedy"}).genre,"comedy");
 assert.equal(namedGenre('Kai says "I read an action manga."'),null); // spoken, not asked for
});

test("different stories read as different genres",()=>{
 assert.equal(read("A rival gang attacks. Kai raises his fist for revenge.").genre,"action");
 assert.equal(read("Something was watching. A ghost screamed in the haunted house.").genre,"horror");
 assert.equal(read("The detective found a clue: the murder suspect lied.").genre,"mystery");
 assert.equal(read("She blushed. He wanted to confess his love.").genre,"romance");
 assert.equal(read("The wizard opened a portal to the dragon kingdom.").genre,"fantasy");
 assert.equal(read("They grab coffee after school and do homework.").genre,"slice_of_life");
 assert.equal(read("A cat sits.").chosenBy,"default");
});

test("tension builds to the reveal, and a quiet story stays quiet",()=>{
 const hot=readStory({prompt:"an action manhwa",lines:RIVALS}).beats;
 assert.equal(hot[1].emotion,"threat");assert.equal(hot[3].emotion,"reveal");
 assert.ok(hot[3].tension>hot[1].tension&&hot[1].tension>hot[0].tension);
 const calm=readStory({prompt:"slice of life",lines:[{speaker:"Mara",text:"Nice weather."},{speaker:"Kai",text:"Yes, it is."}]}).beats;
 assert.ok(calm.every(b=>b.tension<0.45));
});

test("the camera follows the feeling, without changing who is on screen",()=>{
 const shots:ShotPlan[]=[{shot:"wide",target:null,yaw:0,line:RIVALS[0]},{shot:"medium",target:0,yaw:15,line:RIVALS[1]},{shot:"medium",target:1,yaw:-15,line:RIVALS[3]}];
 const out=directShots(shots,RIVALS,readStory({prompt:"an action manhwa",lines:RIVALS}));
 assert.equal(out[1].angle,"low");assert.equal(out[2].shot,"close");assert.ok(Math.abs(out[2].tilt||0)>=6);
 assert.deepEqual(out.map(s=>[s.target,s.line]),shots.map(s=>[s.target,s.line]));
 const soft=directShots(shots,RIVALS.slice(0,1),readStory({prompt:"a romance manhwa",lines:RIVALS.slice(0,1)}));
 assert.ok(soft.every(s=>!s.tilt));
});

test("a local model can only choose from the lists, and never overrides you",async()=>{
 const base=read("A cat sits.",RIVALS);
 const ok=await reviewWithModel(base,{prompt:"x",lines:RIVALS},async()=>JSON.stringify({genre:"action",beats:RIVALS.map(()=>({emotion:"anger",tension:1}))}));
 assert.equal(ok.reading.genre,"action");assert.equal(ok.reading.beats[0].emotion,"anger");
 const odd=await reviewWithModel(base,{prompt:"x",lines:RIVALS},async()=>JSON.stringify({genre:"draw a picture",beats:[{emotion:"x",tension:9}]}));
 assert.deepEqual(odd.reading,base);
 const down=await reviewWithModel(base,{prompt:"x",lines:RIVALS},async()=>{throw new Error("offline");});
 assert.deepEqual(down.reading,base);assert.match(down.note,/not available/);
 const mine=await reviewWithModel(read("a horror comic",RIVALS),{prompt:"x",lines:RIVALS},async()=>JSON.stringify({genre:"comedy",beats:[]}));
 assert.equal(mine.reading.genre,"horror");
});

test("a dark, dramatic style reaches the quiet panels, and the opening shot shows the ground",()=>{
 assert.ok(wantsHeavyLook("Make it a dark, dramatic action manhwa."));assert.ok(wantsHeavyLook("a dark manhwa"));
 assert.ok(!wantsHeavyLook('Kai stands in a dark alley. Kai: "How dramatic."'));
 const calm:Line[]=[{speaker:"Kai",text:"Morning."}];const shots:ShotPlan[]=[{shot:"wide",target:0,line:calm[0]} as ShotPlan];
 const r=readStory({prompt:"an action manhwa",lines:calm});
 assert.ok(directShots(shots,calm,r,true)[0].look!.tension>=0.65);assert.ok(directShots(shots,calm,r)[0].look!.tension<0.65);
 assert.notEqual(directShots(shots,calm,r)[0].angle,"low");
});
