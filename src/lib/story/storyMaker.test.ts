import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { PUBLIC, SQUARES, around, ACTIONS, EFFECTS, EXTRAS, OUTFITS, MOODS, PLACES, PROPS, TIMES, VARIANTS, cleanStory, effectsFor, findCast, planStory } from "./storyPlan";
import { PRESETS, STARTERS, openStarter } from "./starters";
import { coverLine, postKit, postText } from "./storyPost";
import { describe, readWritten, withHook, writerPrompt } from "./storyWriter";
import { coverGraph, titleRows } from "../integrations/storyVideo";

test("the page offers exactly what the renderer knows",()=>{
 const py=fs.readFileSync("blender/story_logic.py","utf8");
 const list=(n:string)=>[...new RegExp("^"+n+" = \\((.*)\\)","m").exec(py)![1].matchAll(/"([\w]+)"/g)].map(m=>m[1]).sort();
 for(const [n,set] of [["PLACES",PLACES],["TIMES",TIMES],["ACTIONS",ACTIONS],["MOODS",MOODS],["PROPS",PROPS],["EFFECTS",EFFECTS]] as const)assert.deepEqual(Object.keys(set).sort(),list(n),n);
 assert.deepEqual([...VARIANTS].sort(),list("VARIANTS"));
 const worn=/^WORN = \{([\s\S]*?)\}/m.exec(fs.readFileSync("blender/story_hats.py","utf8"))![1];
 assert.deepEqual(Object.keys(EXTRAS).filter(k=>k!=="none").sort(),[...worn.matchAll(/"(\w+)":/g)].map(m=>m[1]).sort());
 assert.deepEqual(Object.keys(OUTFITS).sort(),[.../^OUTFITS = \((.*)\)/m.exec(fs.readFileSync("blender/story_crowd.py","utf8"))![1].matchAll(/"(\w+)"/g)].map(m=>m[1]).sort());
 // everything that can be held says how, except what stands on the floor
 const grip=/^GRIP = \{([\s\S]*?)^\}/m.exec(fs.readFileSync("blender/story_props.py","utf8"))![1];for(const k of Object.keys(PROPS))assert.ok(["chair","board"].includes(k)||grip.includes('"'+k+'"'),"no grip for "+k);
});
test("strangers differ from story to story, and stay the same in one",()=>{
 const look=(t:string)=>JSON.stringify(findCast(t).cast.filter(c=>c.name.startsWith("Townsperson")).map(({name:_,...c})=>c));
 const a="In this town, nobody sleeps.\nYou can't hide.\nI'm Milo.",b="In this town, every door is locked.\nYou can't hide.\nI'm Milo.";
 assert.equal(look(a),look(a));assert.notEqual(look(a),look(b));
 assert.equal(planStory("I'm Milo.\nI picked up the hammer.").lines[1].prop,"hammer");
});
test("a storyteller who says their name is one person, not two",()=>{
 const s=planStory('Our house has one rule.\nMy name is Theo, and I broke it.\nI ran to the door.\nMy sister Nora cried.\nI hugged her.');
 assert.deepEqual(s.cast.map(c=>c.name),["Theo","Nora"]);assert.equal(s.narrator,"Theo");
 assert.deepEqual(s.lines[2].who,["Theo"]);assert.deepEqual([...s.lines[4].who].sort(),["Nora","Theo"]);
 assert.ok(findCast('I ran. "My name is Rook," he said. Rook laughed.').cast.some(c=>c.name==="Me"),"a name inside a quote is somebody else's");
});
test("every ready-made story makes a valid storyboard with people in it",()=>{
 for(const st of STARTERS){const o=openStarter(st),s=cleanStory(JSON.parse(JSON.stringify(o)));
  assert.ok(Object.keys(st.scenes||{}).every(n=>Number(n)>=1&&Number(n)<=s.lines.length),st.id+" "+s.lines.length);assert.deepEqual(s.lines.map(l=>[l.who,l.fx]),o.lines.map(l=>[l.who,l.fx]),st.id+": nothing impossible in it");
  assert.ok(s.lines.length>=12&&s.cast.length>=1&&s.cast.filter(c=>!c.name.startsWith("Townsperson")).length<=7&&s.cast.length<=12,st.id+" "+s.cast.map(c=>c.name));assert.ok(!s.cast.some(c=>c.name==="Me"&&/my name is/i.test(st.text)),st.id);
  assert.ok(s.lines.filter(l=>l.who.length||l.pet).length>=s.lines.length*0.6,st.id);}
 assert.equal(cleanStory({cast:PRESETS,lines:[{text:"x"}]}).cast.length,PRESETS.length);
});
test("gods, effects and the storyteller survive the check; impossible effects do not",()=>{
 const base={cast:[{name:"Orrin",age:"giant",extra:"sun",cruel:true,wings:9,cape:"#112233",eyes:"red"},{name:"Wren",halo:true,wings:2}],narrator:"Wren"};
 const s=cleanStory({...base,lines:[{text:"a",who:["Orrin"],place:"temple",fx:["souls","crack","three","nope"],crowd:"kneel",say:"none"},{text:"b",place:"town",fx:["halos","embers"],host:"Wren"}]});
 assert.deepEqual([s.cast[0].age,s.cast[0].wings,s.cast[0].cruel,s.cast[0].cape,s.cast[0].eyes],["giant",6,true,"#112233",undefined]);
 assert.deepEqual(s.lines[0].fx,["souls","crack"]);assert.deepEqual(s.lines[1].fx,["embers"]);assert.equal(s.lines[1].host,"Wren");assert.equal(s.lines[0].crowd,"kneel");assert.equal(s.narrator,"Wren");
 assert.ok(!effectsFor({place:"town",who:[]}).includes("three"));
});
test("a story that opens with a town's rule shows the whole town, then strangers, then its storyteller",()=>{
 const text="In this town, nobody can whistle.\nYou just can't.\nEverybody has tried.\nA boy tried at school.\nI'm Milo, and I'm ten.\nMy sister Nora laughed.\nIn this town, people whistle now.";
 const s=cleanStory({...planStory(text),pace:"fast"});
 assert.deepEqual([s.lines[0].place,s.lines[0].action,s.lines[0].who],["skyview","place",[]]);assert.equal(s.lines[1].who.length,1);assert.equal(s.lines[2].who.length,3);assert.deepEqual(s.lines[3].who,["Boy"]);
 assert.equal(s.narrator,"Milo");assert.deepEqual(s.lines[4].who,["Milo"]);assert.equal(s.lines[6].place,"skyview");assert.equal(s.pace,"fast");
 assert.ok(!planStory("I'm Milo.\nI ran home.").cast.some(c=>/Townsperson/.test(c.name)));assert.equal(findCast("I'm Sorry, Mom.").cast.some(c=>c.name==="Sorry"),false);
 assert.match(writerPrompt("x","mystery","medium",[],"town"),/In this town,/);assert.doesNotMatch(writerPrompt("x","mystery","medium",[]),/In this town,/);
});
test("people around need a reason: a crowd only when the words say so, nobody where the story is lonely",()=>{
 assert.equal(around("One lie, and everybody knows.","town"),"notice");assert.equal(around("Everybody has tried.","town"),null);assert.equal(around("The whole town came to watch.","town"),"people");
 assert.equal(around("A crowd gathered.","hallway"),"notice");assert.equal(around("I was all alone.","park"),"none");assert.equal(around("The street was empty.","town"),"none");assert.equal(around("Everybody cheered.","kitchen"),null);
 assert.equal(planStory("I'm Milo.\nI walked down the street.").lines[1].crowd,undefined);assert.equal(planStory("I'm Milo.\nI walked down the street, alone.").lines[1].crowd,"none");
 assert.equal(cleanStory({cast:[],lines:[{text:"a",place:"town",crowd:"none"}]}).lines[0].crowd,"none");
 const py=fs.readFileSync("blender/story_logic.py","utf8"),list=(re:RegExp)=>[...re.exec(py)![1].matchAll(/"(\w+)"(?=[:,)])/g)].map(m=>m[1]).filter(x=>x!=="usual").sort();
 assert.deepEqual([...PUBLIC].sort(),list(/^PUBLIC = \{(.*)\}/m));assert.deepEqual([...SQUARES].sort(),list(/^SQUARES = (\(.*\))/m));
});
test("the AI's answer is cleaned, and a useless one is refused",()=>{
 const raw='Sure! {"title":"**The Bell**","hooks":["Nobody ever rang it.","1. It rang at night."],"lines":["1. The bell rang.","Kofi ran. Lena screamed.","The bell rang.",{"text":"They hid 😀 in the woods."},"It stopped."]} bye';
 const w=readWritten(raw,"short");
 assert.deepEqual(w,{title:"The Bell",hooks:["The bell rang.","Nobody ever rang it.","It rang at night."],lines:["The bell rang.","Kofi ran.","Lena screamed.","They hid in the woods.","It stopped."]});
 assert.throws(()=>readWritten("no json","short"),/could not be read/);assert.throws(()=>readWritten('{"lines":["Hi."]}',"short"),/too little/);
 assert.ok(writerPrompt("x","scary","long",[describe({name:"Azri",age:"kid",wings:6})]).includes("exactly these names: Azri, a good god"));
 const t=w.lines.join("\n");assert.equal(withHook(t,w.hooks[1],w.hooks).split("\n").length,5);assert.equal(withHook("My own start.\nB.",w.hooks[1],w.hooks),"Nobody ever rang it.\nMy own start.\nB.");
});
test("post kit: relevant tags, short caption, the ending stays secret; the cover shows a strong moment",()=>{
 const s=planStory(STARTERS[0].text),k=postKit(s,"The Third Knock");
 assert.equal(k.title,"The Third Knock");assert.ok(k.hashtags[0]==="roblox"&&k.hashtags.length<=9&&new Set(k.hashtags).size===k.hashtags.length);
 assert.ok(!postText(k).includes("window next")&&k.caption.length<170);
 assert.ok(s.lines[coverLine(s)].who.length>0&&coverLine(s)<s.lines.length*0.75);
 assert.deepEqual(titleRows("THE GOD OF SMALL THINGS"),["THE GOD OF","SMALL THINGS"]);assert.ok(coverGraph(false,true).endsWith("cover.ass")&&!coverGraph(true,false).includes("ass"));
});
